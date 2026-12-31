import os
import unittest
from unittest.mock import patch

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from auth import USERS, get_current_user, require_role
from main import app

LOCAL = {"APP_ENV": "local", "DEV_AUTH_MODE": "true"}


def headers(role):
    return {"X-Dev-Role": role, "X-Dev-User-Id": "dev_" + role}


def client(application=app, peer="127.0.0.1"):
    return TestClient(application, base_url="http://localhost:8000", client=(peer, 1234))


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, LOCAL, clear=True))
        self.api = client()

    def test_identities_and_role_guards(self):
        routes = FastAPI()
        for i, role in enumerate(("guest", "host", "admin"), 1):
            response = self.api.get("/auth/me", headers=headers(role))
            self.assertEqual(response.json(), {
                "id": f"00000000-0000-4000-8000-{i:012}", "role": role})
            routes.get("/" + role, dependencies=[Depends(require_role(role))])(lambda: True)
        guarded = client(routes)
        for role in ("guest", "host", "admin"):
            self.assertEqual(guarded.get("/" + role).status_code, 401)
            for selected in ("guest", "host", "admin"):
                response = guarded.get("/" + role, headers=headers(selected))
                self.assertEqual(response.status_code, 200 if selected == role else 403)

    def test_roleless_applicant_identity(self):
        response = self.api.get("/auth/me", headers=headers("applicant"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "id": "00000000-0000-4000-8000-000000000005", "role": None})

    def test_authentication_requires_one_matching_pair(self):
        for values in ({}, {"X-Dev-Role": "host"}, headers("visitor"),
                       {"X-Dev-User-Id": "dev_admin"},
                       dict(headers("guest"), **{"X-Dev-User-Id": "dev_admin"}),
                       dict(headers("admin"), Authorization="Bearer invalid"),
                       dict(headers("admin"), Forwarded="for=127.0.0.1"),
                       list(headers("guest").items()) + [("X-Dev-Role", "guest")]):
            self.assertEqual(self.api.get("/auth/me", headers=values).status_code, 401)

    def test_deny_outside_isolated_mode(self):
        for env in ({}, {"DEV_AUTH_MODE": "true"}, {"APP_ENV": "local"},
                    {**LOCAL, "DEV_AUTH_MODE": "false"}, {**LOCAL, "APP_ENV": "production"},
                    {**LOCAL, "SUPABASE_KEY": "dummy"}, {**LOCAL, "SUPABASE_URL": "dummy"}):
            with patch.dict(os.environ, env, clear=True):
                self.assertEqual(self.api.get("/auth/me", headers=headers("admin")).status_code, 401)
        self.assertEqual(client(peer="8.8.8.8").get("/auth/me", headers=headers("admin")).status_code, 401)
        self.assertEqual(self.api.get("https://example.org/auth/me", headers=headers("host")).status_code, 401)

    def test_isolation_in_both_directions(self):
        with patch("main.create_client") as connect:
            for extra in ({}, {"SUPABASE_KEY": "dummy", "SUPABASE_URL": "https://example.org"}):
                with patch.dict(os.environ, extra):
                    response = self.api.post("/checks", headers=headers("admin"), json={"member_name": "Test"})
                    self.assertEqual(response.status_code, 403)
                    self.assertEqual(self.api.get("/checks/count").status_code, 401)
            connect.assert_not_called()

    def test_preview_headers_cannot_access_configured_checks(self):
        env = {"SUPABASE_URL": "https://example.org", "SUPABASE_KEY": "dummy"}
        with patch.dict(os.environ, env, clear=True), patch("main.create_client") as connect:
            for path in ("/checks", "/checks/count"):
                self.assertEqual(self.api.get(path, headers=headers("admin")).status_code, 403)
            connect.assert_not_called()

    def test_layout_cors(self):
        response = self.api.options("/auth/me", headers={
            "Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-Dev-User-Id,X-Dev-Role"})
        self.assertEqual(response.headers["access-control-allow-origin"], "http://localhost:3000")


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.api = client()
        app.dependency_overrides[get_current_user] = lambda: USERS["dev_admin"]
        self.addCleanup(app.dependency_overrides.clear)

    def test_checks_require_admin_before_accessing_database(self):
        app.dependency_overrides.clear()
        with patch("main.get_supabase") as db:
            for path, method in (("/checks", self.api.get), ("/checks/count", self.api.get),
                                 ("/checks", self.api.post)):
                kwargs = {"json": {"member_name": "Test"}} if method == self.api.post else {}
                self.assertEqual(method(path, **kwargs).status_code, 401)
                app.dependency_overrides[get_current_user] = lambda: USERS["dev_guest"]
                self.assertEqual(method(path, **kwargs).status_code, 403)
                app.dependency_overrides.clear()
            db.assert_not_called()

    def test_health_and_database_routes(self):
        self.assertEqual(self.api.get("/health").json()["status"], "ok")
        with patch("main.get_supabase") as get:
            table = get.return_value.table.return_value
            rows = [{"member_name": "Sample", "note": "Stage C1 check"}]
            table.insert.return_value.execute.return_value.data = rows
            table.select.return_value.order.return_value.limit.return_value.execute.return_value.data = rows
            self.assertEqual(self.api.post("/checks", json={"member_name": " Sample "}).json(),
                             {"inserted": rows})
            table.insert.assert_called_once_with(rows[0])
            self.assertEqual(self.api.get("/checks").json(), {"rows": rows})

    def test_invalid_input_never_reaches_database(self):
        with patch("main.get_supabase") as db:
            for item in ({}, {"member_name": " "}, {"member_name": 123},
                         {"member_name": "x" * 121}, {"member_name": "ok", "note": "x" * 1001},
                         {"member_name": "ok", "extra": True}):
                self.assertEqual(self.api.post("/checks", json=item).status_code, 422)
            self.assertEqual(self.api.post("/checks", content="{").status_code, 422)
            db.assert_not_called()

    def test_log_metadata_only_and_recovery(self):
        marker = "secret-marker"
        with self.assertLogs("uvicorn.error.api", "INFO") as logs:
            invalid = self.api.post("/checks?token=" + marker, json={"password": marker},
                                    headers={"Authorization": "Bearer " + marker})
            missing = self.api.get("/" + marker)
            with patch("main.get_supabase", side_effect=RuntimeError(marker)):
                failure = self.api.get("/checks/count")
            ok = self.api.get("/health")
        for response, status in zip((invalid, missing, failure, ok), (422, 404, 500, 200)):
            self.assertEqual(response.status_code, status)
            self.assertNotIn(marker, response.text)
        self.assertEqual(len(logs.output), 4)
        for line, status in zip(logs.output, (422, 404, 500, 200)):
            self.assertNotIn(marker, line)
            self.assertRegex(line, rf"\d{{4}}-\d{{2}}-\d{{2}}T.*status={status}$")
