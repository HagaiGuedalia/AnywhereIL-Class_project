import os
import unittest
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError
from supabase_auth.errors import AuthApiError
from guests import create_guest_router

USER = "00000000-0000-0000-0000-000000000001"
INSTITUTION = "10000000-0000-0000-0000-000000000001"
PAYLOAD = {"full_name": "Fixture User", "phone": "+972 (50) 123-4567", "institution_id": INSTITUTION}


class GuestApiTests(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        self.db.auth.get_user.return_value.user.id = USER
        self.institutions = MagicMock()
        self.profiles = MagicMock()
        self.db.table.side_effect = lambda table: {"institutions": self.institutions, "guest_profiles": self.profiles}[table]
        self.institutions.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value.data = [{"id": INSTITUTION}]
        self.app = FastAPI()
        self.app.include_router(create_guest_router(lambda: self.db))
        self.client = self.enterContext(TestClient(self.app))
        self.headers = {"Authorization": "Bearer synthetic-test-token"}

    def test_auth_required_for_all_private_routes(self):
        for path in ("/institutions", "/guests/profile"):
            self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(self.client.post("/guests/profile", json=PAYLOAD).status_code, 401)
        self.db.table.assert_not_called()

    def test_remote_auth_denial_never_reaches_database(self):
        self.db.auth.get_user.side_effect = AuthApiError("private diagnostic", 401, None)
        response = self.client.post("/guests/profile", json=PAYLOAD, headers=self.headers)
        self.assertEqual(response.status_code, 401)
        self.assertNotIn("private", response.text)
        self.db.table.assert_not_called()

    def test_auth_outage_is_retryable(self):
        self.db.auth.get_user.side_effect = RuntimeError("private diagnostic")
        self.assertEqual(self.client.get("/institutions", headers=self.headers).status_code, 503)
        self.db.table.assert_not_called()

    def test_missing_verified_user_is_denied(self):
        self.db.auth.get_user.return_value.user = None
        self.assertEqual(self.client.get("/institutions", headers=self.headers).status_code, 401)

    def test_registration_uses_verified_identity_and_normalizes_phone(self):
        response = self.client.post("/guests/profile", json=PAYLOAD, headers=self.headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {"registered": True})
        saved = self.profiles.insert.call_args.args[0]
        self.assertEqual(saved["user_id"], USER)
        self.assertEqual(saved["phone"], "+972501234567")
        self.db.auth.get_user.assert_called_once_with("synthetic-test-token")

    def test_invalid_fields_and_submitted_identity_are_rejected(self):
        for changes in ({"full_name": " "}, {"phone": "invalid"}, {"institution_id": "invalid"}, {"user_id": USER}, {"about_me": "x" * 2001}):
            with self.subTest(changes=changes):
                self.assertEqual(self.client.post("/guests/profile", json={**PAYLOAD, **changes}, headers=self.headers).status_code, 422)
        self.profiles.insert.assert_not_called()

    def test_required_fields_are_required(self):
        for field in PAYLOAD:
            payload = {k: v for k, v in PAYLOAD.items() if k != field}
            self.assertEqual(self.client.post("/guests/profile", json=payload, headers=self.headers).status_code, 422)
        self.profiles.insert.assert_not_called()

    def test_inactive_or_missing_institution_prevents_write(self):
        self.institutions.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value.data = []
        response = self.client.post("/guests/profile", json=PAYLOAD, headers=self.headers)
        self.assertEqual(response.status_code, 422)
        self.profiles.insert.assert_not_called()

    def test_duplicate_race_and_database_errors_are_sanitized(self):
        for code, expected in (("23505", 409), ("23514", 422), ("23503", 422), ("42501", 503)):
            with self.subTest(code=code):
                self.profiles.insert.return_value.execute.side_effect = APIError({"code": code, "message": "private diagnostic", "details": "private", "hint": "private"})
                response = self.client.post("/guests/profile", json=PAYLOAD, headers=self.headers)
                self.assertEqual(response.status_code, expected)
                self.assertNotIn("private", response.text)

    def test_profile_status_is_scoped_to_current_user(self):
        self.profiles.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [{"user_id": USER}]
        response = self.client.get("/guests/profile", headers=self.headers)
        self.assertEqual(response.json(), {"registered": True})
        self.profiles.select.return_value.eq.assert_called_once_with("user_id", USER)

    def test_institutions_use_active_filter_and_pagination(self):
        query = self.institutions.select.return_value.eq.return_value.order.return_value.order.return_value
        query.range.return_value.execute.return_value.data = [{"id": INSTITUTION, "name": "Fixture"}]
        response = self.client.get("/institutions?offset=10&limit=1", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["has_more"])
        self.institutions.select.return_value.eq.assert_called_once_with("active", True)
        query.range.assert_called_once_with(10, 10)

    def test_pagination_bounds(self):
        self.assertEqual(self.client.get("/institutions?limit=101", headers=self.headers).status_code, 422)

    def test_config_never_exposes_server_secret(self):
        with patch.dict(os.environ, {"SUPABASE_URL": "https://fixture.supabase.co", "SUPABASE_KEY": "private-server-secret", "SUPABASE_PUBLISHABLE_KEY": "private-server-secret"}):
            self.assertEqual(self.client.get("/auth/config").json(), {"enabled": False})
        with patch.dict(os.environ, {"SUPABASE_URL": "https://fixture.supabase.co", "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_fixture"}):
            response = self.client.get("/auth/config")
            self.assertTrue(response.json()["enabled"])
            self.assertNotIn("private-server-secret", response.text)


class IntegratedValidationTests(unittest.TestCase):
    def test_invalid_profile_does_not_echo_sensitive_input(self):
        from main import app
        with patch("main.SUPABASE_URL", "https://fixture.supabase.co"), patch("main.SUPABASE_KEY", "fixture"), patch("main.create_client") as create:
            create.return_value.auth.get_user.return_value.user.id = USER
            with TestClient(app) as client:
                response = client.post("/guests/profile", json={"phone": "private"}, headers={"Authorization": "Bearer fixture"})
            self.assertEqual(response.status_code, 422)
            self.assertNotIn("private", response.text)
            self.assertIn("full_name", response.json()["fields"])
            create.return_value.table.assert_not_called()
