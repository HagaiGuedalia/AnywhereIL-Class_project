import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError
from supabase_auth.errors import AuthApiError
from supabase import ClientOptions, create_client

import main


ADMIN = "00000000-0000-4000-8000-000000000003"
HOST = "00000000-0000-4000-8000-000000000004"
TOKEN = {"Authorization": "Bearer verified-token"}
BODY = {
    "email": "family@example.invalid", "full_name": "Family", "phone": "0500000001",
    "city": "חיפה", "capacity": 4, "allowed_meals": ["friday_dinner"],
    "sleeping": False, "kashrut_level": "kosher",
}


class HostAdminTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"HOST_ADMIN_API_ENABLED": "true"}, clear=True))
        self.db = MagicMock()
        self.db.auth.get_user.return_value = SimpleNamespace(user=SimpleNamespace(id=ADMIN))
        self.db.table.return_value.select.return_value.eq.return_value.execute.return_value.data = [
            {"role": "admin"}
        ]
        self.db.auth.admin.create_user.return_value = SimpleNamespace(
            user=SimpleNamespace(id=HOST, email=BODY["email"], email_confirmed_at=None))
        self.db.auth.admin.invite_user_by_email.return_value = SimpleNamespace(
            user=SimpleNamespace(id=HOST))
        self.db.rpc.return_value.execute.return_value.data = HOST
        main.app.dependency_overrides[main.get_supabase] = lambda: self.db
        self.client = TestClient(main.app)

    def tearDown(self):
        main.app.dependency_overrides.clear()

    def test_feature_disabled_and_preview_blocked(self):
        for env in ({}, {"HOST_ADMIN_API_ENABLED": "true", "DEV_AUTH_MODE": "true"}):
            with patch.dict(os.environ, env, clear=True):
                self.assertEqual(self.client.post("/admin/hosts", json=BODY, headers=TOKEN).status_code, 404)
        self.db.auth.admin.create_user.assert_not_called()

    def test_authentication_and_server_side_role_required(self):
        for headers in ({}, {"Authorization": "Basic wrong"},
                        {"Authorization": "Bearer x", "X-Dev-Role": "admin"},
                        [("Authorization", "Bearer one"), ("Authorization", "Bearer two")]):
            self.assertEqual(self.client.post("/admin/hosts", json=BODY, headers=headers).status_code, 401)
        self.db.auth.get_user.side_effect = AuthApiError("secret", 401, None)
        response = self.client.post("/admin/hosts", json=BODY, headers=TOKEN)
        self.assertEqual(response.status_code, 401)
        self.assertNotIn("secret", response.text)
        self.db.auth.get_user.side_effect = None
        self.db.table.return_value.select.return_value.eq.return_value.execute.return_value.data = [
            {"role": "guest"}
        ]
        self.assertEqual(self.client.post("/admin/hosts", json=BODY, headers=TOKEN).status_code, 403)
        self.db.auth.admin.create_user.assert_not_called()

    def test_create_profile_before_inviting_new_identity(self):
        calls = []
        self.db.auth.admin.create_user.side_effect = lambda _: (
            calls.append("create") or SimpleNamespace(
                user=SimpleNamespace(id=HOST, email=BODY["email"], email_confirmed_at=None)))
        self.db.rpc.return_value.execute.side_effect = lambda: (
            calls.append("profile") or SimpleNamespace(data=HOST))
        self.db.auth.admin.invite_user_by_email.side_effect = lambda _: (
            calls.append("invite") or SimpleNamespace(user=SimpleNamespace(id=HOST)))
        response = self.client.post("/admin/hosts", json=BODY, headers=TOKEN)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {"user_id": HOST, "application_status": "pending"})
        self.assertEqual(calls, ["create", "profile", "invite"])
        self.db.auth.get_user.assert_called_once_with("verified-token")
        self.db.auth.admin.create_user.assert_called_once_with(
            {"email": BODY["email"], "email_confirm": False})
        name, params = self.db.rpc.call_args.args
        self.assertEqual(name, "create_invited_host")
        self.assertEqual((params["p_admin"], params["p_user"]), (ADMIN, HOST))
        self.assertEqual((params["p_meals"], params["p_kashrut"]), (["friday_dinner"], "kosher"))

    def test_auth_and_role_service_fail_closed(self):
        self.db.auth.get_user.side_effect = AuthApiError("secret", 500, None)
        response = self.client.post("/admin/hosts", json=BODY, headers=TOKEN)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret", response.text)
        self.db.auth.get_user.side_effect = None
        self.db.table.return_value.select.return_value.eq.return_value.execute.side_effect = APIError(
            {"code": "42P01", "message": "secret"})
        response = self.client.post("/admin/hosts", json=BODY, headers=TOKEN)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret", response.text)
        self.db.auth.admin.create_user.assert_not_called()

    def test_duplicate_identity_and_partial_failures_do_not_invite_or_delete(self):
        self.db.auth.admin.create_user.side_effect = AuthApiError("secret", 422, None)
        response = self.client.post("/admin/hosts", json=BODY, headers=TOKEN)
        self.assertEqual(response.status_code, 409)
        self.assertNotIn("secret", response.text)
        self.db.auth.admin.invite_user_by_email.assert_not_called()
        self.db.rpc.assert_not_called()
        self.db.auth.admin.create_user.side_effect = None
        self.db.rpc.return_value.execute.side_effect = httpx.ConnectError("secret")
        response = self.client.post("/admin/hosts", json=BODY, headers=TOKEN)
        self.assertEqual(response.status_code, 503)
        self.assertIn("reconcile before retry", response.text)
        self.assertNotIn("secret", response.text)
        self.db.auth.admin.invite_user_by_email.assert_not_called()
        self.db.auth.admin.delete_user.assert_not_called()

    def test_ambiguous_provider_or_profile_response_is_not_success(self):
        self.db.auth.admin.create_user.return_value.user.email_confirmed_at = "already-confirmed"
        self.assertEqual(self.client.post("/admin/hosts", json=BODY, headers=TOKEN).status_code, 502)
        self.db.rpc.assert_not_called()
        self.db.auth.admin.create_user.return_value.user.email_confirmed_at = None
        self.db.rpc.return_value.execute.return_value.data = None
        self.assertEqual(self.client.post("/admin/hosts", json=BODY, headers=TOKEN).status_code, 502)
        self.db.auth.admin.invite_user_by_email.assert_not_called()
        self.db.rpc.return_value.execute.return_value.data = HOST
        self.db.auth.admin.invite_user_by_email.return_value.user.id = ADMIN
        self.assertEqual(self.client.post("/admin/hosts", json=BODY, headers=TOKEN).status_code, 502)

    def test_network_failures_require_reconciliation_without_cleanup(self):
        self.db.auth.admin.create_user.side_effect = httpx.ConnectError("secret")
        response = self.client.post("/admin/hosts", json=BODY, headers=TOKEN)
        self.assertEqual(response.status_code, 503)
        self.assertIn("reconcile before retry", response.text)
        self.db.rpc.assert_not_called()
        self.db.auth.admin.create_user.side_effect = None
        self.db.auth.admin.invite_user_by_email.side_effect = httpx.ConnectError("secret")
        response = self.client.post("/admin/hosts", json=BODY, headers=TOKEN)
        self.assertEqual(response.status_code, 503)
        self.assertIn("reconcile before retry", response.text)
        self.assertNotIn("secret", response.text)
        self.db.auth.admin.delete_user.assert_not_called()

    def test_transitions_use_verified_admin_and_explicit_policy(self):
        for operation, payload, expected in (
            ("approve", {}, "approve_host"),
            ("restore", {}, "restore_host"),
            ("suspend", {"reopen_future": True}, "suspend_host"),
        ):
            status = "suspended" if operation == "suspend" else "approved"
            self.db.rpc.return_value.execute.return_value.data = {
                "user_id": HOST, "application_status": status}
            result = self.client.post(f"/admin/hosts/{HOST}/{operation}", json=payload, headers=TOKEN)
            self.assertEqual(result.status_code, 200)
            name, params = self.db.rpc.call_args.args
            self.assertEqual(name, expected)
            self.assertEqual((params["p_admin"], params["p_host"]), (ADMIN, HOST))
            if operation == "suspend":
                self.assertIs(params["p_reopen_future"], True)
        self.db.rpc.return_value.execute.return_value.data = None
        self.assertEqual(self.client.post(f"/admin/hosts/{HOST}/approve",
                                          headers=TOKEN).status_code, 502)
        self.db.rpc.return_value.execute.side_effect = APIError({"code": "23514", "message": "secret"})
        response = self.client.post(f"/admin/hosts/{HOST}/suspend", json={}, headers=TOKEN)
        self.assertEqual(response.status_code, 409)
        self.assertNotIn("secret", response.text)

    def test_invalid_input_never_creates_identity(self):
        # The same rules and messages as the application form.
        for change, message in (
            ({"email": "bad"}, "יש להזין כתובת אימייל תקינה"),
            ({"allowed_meals": []}, "יש לבחור לפחות סעודה אחת, אלא אם יש מקום לינה"),
            ({"capacity": True}, "יש להזין מספר שלם בין 1 ל-20"),
            ({"capacity": 21}, "יש להזין מספר שלם בין 1 ל-20"),
            ({"city": "Haifa"}, "יש לבחור עיר או יישוב מהרשימה"),
            ({"p_admin": ADMIN}, "שדה לא מוכר"),
        ):
            with self.subTest(change=change):
                response = self.client.post("/admin/hosts", json={**BODY, **change}, headers=TOKEN)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["errors"], {next(iter(change)): message})
        self.db.auth.admin.create_user.assert_not_called()

    def test_installed_sdk_contract_without_network(self):
        requests = []

        def user(user_id, email):
            return {"id": user_id, "email": email, "aud": "authenticated",
                    "app_metadata": {}, "user_metadata": {},
                    "created_at": "2026-01-01T00:00:00Z"}

        def respond(request):
            requests.append(request)
            path = request.url.path
            if path == "/auth/v1/user":
                return httpx.Response(200, json=user(ADMIN, "admin@example.invalid"))
            if path == "/rest/v1/user_roles":
                return httpx.Response(200, json=[{"role": "admin"}])
            if path == "/auth/v1/admin/users":
                return httpx.Response(200, json=user(HOST, BODY["email"]))
            if path == "/rest/v1/rpc/create_invited_host":
                return httpx.Response(200, json=HOST)
            if path == "/auth/v1/invite":
                return httpx.Response(200, json=user(HOST, BODY["email"]))
            return httpx.Response(404, json={"message": "unexpected request"})

        transport = httpx.Client(transport=httpx.MockTransport(respond))
        self.addCleanup(transport.close)
        db = create_client("https://example.invalid", "test-service-key", options=ClientOptions(
            httpx_client=transport, auto_refresh_token=False, persist_session=False,
            postgrest_client_retry=False))
        main.app.dependency_overrides[main.get_supabase] = lambda: db
        response = self.client.post("/admin/hosts", json=BODY, headers=TOKEN)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual([r.url.path for r in requests], [
            "/auth/v1/user", "/rest/v1/user_roles", "/auth/v1/admin/users",
            "/rest/v1/rpc/create_invited_host", "/auth/v1/invite"])
        self.assertEqual(requests[0].headers["authorization"], "Bearer verified-token")
        for request in requests[1:]:
            self.assertEqual(request.headers["authorization"], "Bearer test-service-key")
        self.assertEqual(json.loads(requests[2].content), {
            "email": BODY["email"], "email_confirm": False})
        self.assertEqual(json.loads(requests[3].content)["p_admin"], ADMIN)


if __name__ == "__main__":
    unittest.main()
