import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from fake_hosts import FakeHosts

HOST = "00000000-0000-4000-8000-000000000002"
OTHER = "00000000-0000-4000-8000-000000000022"
DETAILS = {
    "full_name": "משפחת לוי", "phone": "0501234567", "city": "חיפה", "neighborhood": None, "address": None,
    "capacity": 3, "allowed_meals": ["friday_dinner"], "kashrut_level": "kosher", "sleeping": True,
    "about_family": None,
}
CHANGED = {**DETAILS, "city": "אילת", "address": "רחוב הדוגמה 9", "capacity": 7, "allowed_meals": [],
           "kashrut_level": "any"}


def row(user_id, status="approved"):
    return {**DETAILS, "user_id": user_id, "application_status": status, "approved_by": "admin"}


class HostProfileApiTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"APP_ENV": "local", "DEV_AUTH_MODE": "true"}, clear=True))
        self.addCleanup(main.app.dependency_overrides.clear)
        self.use_database(FakeHosts(row(OTHER), row(HOST)))
        self.client = TestClient(main.app, base_url="http://localhost:8000", client=("127.0.0.1", 1234))

    def use_database(self, database):
        self.database = database
        main.app.dependency_overrides[main.get_supabase] = lambda: database

    def call(self, method, role="host", **options):
        headers = {"X-Dev-Role": role, "X-Dev-User-Id": f"dev_{role}"} if role else {}
        return self.client.request(method, "/host-profile", headers=headers, **options)

    def test_host_reads_only_their_own_profile(self):
        response = self.call("GET")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {**DETAILS, "id": HOST, "application_status": "approved"})

    def test_host_updates_their_own_details_capacity_and_preferences(self):
        response = self.call("PUT", json=CHANGED)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {**CHANGED, "id": HOST, "application_status": "approved"})
        self.assertEqual(self.database.find(HOST), {**row(HOST), **CHANGED})
        self.assertEqual(self.database.find(OTHER), row(OTHER))

    def test_host_cannot_choose_the_family_status_or_reviewer(self):
        for field, value in (("user_id", OTHER), ("id", OTHER), ("application_status", "suspended"), ("approved_by", OTHER)):
            with self.subTest(field=field):
                response = self.call("PUT", json={**CHANGED, field: value})
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["errors"], {field: "שדה לא מוכר"})
        self.assertEqual(self.database.rows, [row(OTHER), row(HOST)])

    def test_invalid_fields_return_hebrew_messages(self):
        response = self.call("PUT", json={**CHANGED, "capacity": 0, "city": "Haifa"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["errors"], {
            "city": "יש לבחור עיר או יישוב מהרשימה", "capacity": "יש להזין מספר שלם בין 1 ל-20"})
        self.assertEqual(self.database.find(HOST), row(HOST))

    def test_there_is_no_profile_before_approval(self):
        for rows in ([], [row(HOST, "pending")], [row(HOST, "rejected")], [row(HOST, "suspended")]):
            with self.subTest(rows=len(rows)):
                self.use_database(FakeHosts(*rows))
                self.assertEqual(self.call("GET").status_code, 404)
                self.assertEqual(self.call("PUT", json=CHANGED).status_code, 404)
                self.assertEqual(self.database.rows, rows)

    def test_only_a_host_has_a_profile(self):
        for role, expected in ((None, 401), ("applicant", 403), ("guest", 403), ("admin", 403)):
            with self.subTest(role=role):
                self.assertEqual(self.call("GET", role).status_code, expected)
                self.assertEqual(self.call("PUT", role, json=CHANGED).status_code, expected)

    def test_database_errors_do_not_leak_details(self):
        self.use_database(FakeHosts(error=RuntimeError("secret-connection")))
        for response in (self.call("GET"), self.call("PUT", json=CHANGED)):
            self.assertEqual(response.status_code, 500)
            self.assertNotIn("secret", response.text)


if __name__ == "__main__":
    unittest.main()
