import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError
from supabase import ClientOptions, create_client
from supabase_auth.errors import AuthApiError

from auth import get_current_user, require_role

USER_ID = "00000000-0000-4000-8000-000000000123"
TOKEN = {"Authorization": "Bearer verified-token"}


class SupabaseIdentityTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "SUPABASE_URL": "https://example.invalid", "SUPABASE_KEY": "server-key",
            "VERIFIED_AUTH_ENABLED": "true",
        }, clear=True))
        self.connect = self.enterContext(patch("auth.create_client"))
        self.db = self.connect.return_value
        self.db.auth.get_user.return_value = SimpleNamespace(user=SimpleNamespace(id=USER_ID))
        self.role_query = self.db.table.return_value.select.return_value.eq.return_value.execute
        self.role_query.return_value.data = [{"role": "guest"}]
        app = FastAPI()
        app.get("/me")(get_current_user)
        app.get("/guest")(lambda user=Depends(require_role("guest")): {"id": str(user.id)})
        app.get("/admin")(lambda user=Depends(require_role("admin")): {"id": str(user.id)})
        self.client = TestClient(app)

    def test_verified_identity_and_database_role(self):
        response = self.client.get("/me", headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"id": USER_ID, "role": "guest"})
        self.db.auth.get_user.assert_called_once_with("verified-token")
        self.db.table.assert_called_once_with("user_roles")
        self.db.table.return_value.select.return_value.eq.assert_called_once_with("user_id", USER_ID)
        self.assertEqual(self.client.get("/guest", headers=TOKEN).status_code, 200)
        self.assertEqual(self.client.get("/admin", headers=TOKEN).status_code, 403)
        self.role_query.return_value.data = []
        self.assertEqual(self.client.get("/me", headers=TOKEN).json(), {"id": USER_ID, "role": None})
        self.assertEqual(self.client.get("/guest", headers=TOKEN).status_code, 403)

    def test_rejects_bad_headers_without_provider_calls(self):
        for headers in ({}, {"Authorization": "Basic token"}, {"Authorization": "Bearer"},
                        {"Authorization": "Bearer one two"},
                        [("Authorization", "Bearer one"), ("Authorization", "Bearer two")],
                        {**TOKEN, "X-Dev-Role": "admin"}, {**TOKEN, "X-Dev-User-Id": "dev_admin"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.client.get("/me", headers=headers).status_code, 401)
        self.connect.assert_not_called()

    def test_rejected_token_and_invalid_provider_identity(self):
        for status in (400, 401, 403, 422):
            self.db.auth.get_user.side_effect = AuthApiError("secret", status, None)
            response = self.client.get("/me", headers=TOKEN)
            self.assertEqual(response.status_code, 401)
            self.assertNotIn("secret", response.text)
        self.db.auth.get_user.side_effect = None
        for user in (None, SimpleNamespace(id="not-a-uuid")):
            self.db.auth.get_user.return_value = SimpleNamespace(user=user)
            self.assertEqual(self.client.get("/me", headers=TOKEN).status_code, 401)
        self.role_query.assert_not_called()

    def test_provider_and_role_errors_fail_closed(self):
        self.db.auth.get_user.side_effect = AuthApiError("secret", 500, None)
        response = self.client.get("/me", headers=TOKEN)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret", response.text)
        self.db.auth.get_user.side_effect = httpx.ConnectError("secret")
        self.assertEqual(self.client.get("/me", headers=TOKEN).status_code, 503)
        self.db.auth.get_user.side_effect = None
        self.role_query.side_effect = APIError({"code": "42P01", "message": "secret"})
        response = self.client.get("/me", headers=TOKEN)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret", response.text)
        self.role_query.side_effect = None
        for data in (None, {}, [{"role": "unknown"}], [{"role": "guest"}, {"role": "admin"}]):
            self.role_query.return_value.data = data
            self.assertEqual(self.client.get("/me", headers=TOKEN).status_code, 503)

    def test_missing_configuration_and_development_mode_never_use_provider(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(self.client.get("/me", headers=TOKEN).status_code, 503)
        with patch.dict(os.environ, {"VERIFIED_AUTH_ENABLED": "false"}):
            self.assertEqual(self.client.get("/me", headers=TOKEN).status_code, 503)
        with patch.dict(os.environ, {"DEV_AUTH_MODE": "true"}, clear=True):
            self.assertEqual(self.client.get("/me", headers=TOKEN).status_code, 401)
        self.connect.assert_not_called()

    def test_installed_sdk_uses_user_token_only_for_auth(self):
        requests = []

        def respond(request):
            requests.append(request)
            if request.url.path == "/auth/v1/user":
                return httpx.Response(200, json={
                    "id": USER_ID, "aud": "authenticated", "app_metadata": {},
                    "user_metadata": {}, "created_at": "2026-01-01T00:00:00Z",
                })
            if request.url.path == "/rest/v1/user_roles":
                return httpx.Response(200, json=[{"role": "guest"}])
            return httpx.Response(404)

        transport = httpx.Client(transport=httpx.MockTransport(respond))
        self.addCleanup(transport.close)
        self.connect.return_value = create_client(
            "https://example.invalid", "server-key", options=ClientOptions(
                httpx_client=transport, auto_refresh_token=False, persist_session=False,
                postgrest_client_retry=False))
        response = self.client.get("/me", headers=TOKEN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([r.url.path for r in requests], ["/auth/v1/user", "/rest/v1/user_roles"])
        self.assertEqual(requests[0].headers["authorization"], "Bearer verified-token")
        self.assertEqual(requests[1].headers["authorization"], "Bearer server-key")
        self.assertEqual(requests[1].url.params["user_id"], "eq." + USER_ID)
