import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from fake_hosts import FakeHosts

ADMIN = "00000000-0000-4000-8000-000000000003"
FIRST = "00000000-0000-4000-8000-000000000021"
SECOND = "00000000-0000-4000-8000-000000000022"
DECIDED = "00000000-0000-4000-8000-000000000023"
DETAILS = {
    "full_name": "משפחת לוי", "phone": "0501234567", "city": "חיפה", "neighborhood": None, "address": None,
    "capacity": 3, "allowed_meals": ["friday_dinner"], "kashrut_level": "kosher", "sleeping": True,
    "about_family": None,
}


def row(user_id, status="pending", created_at="2026-12-30", **changes):
    return {**DETAILS, "user_id": user_id, "application_status": status, "created_at": created_at,
            "approved_by": None, **changes}


class HostReviewApiTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"APP_ENV": "local", "DEV_AUTH_MODE": "true"}, clear=True))
        self.addCleanup(main.app.dependency_overrides.clear)
        self.use_database(FakeHosts(
            row(SECOND, created_at="2026-12-31"), row(FIRST), row(DECIDED, "approved"),
        ))
        self.client = TestClient(main.app, base_url="http://localhost:8000", client=("127.0.0.1", 1234))

    def use_database(self, database):
        self.database = database
        main.app.dependency_overrides[main.get_supabase] = lambda: database

    def call(self, method, path="", role="admin"):
        headers = {"X-Dev-Role": role, "X-Dev-User-Id": f"dev_{role}"} if role else {}
        return self.client.request(method, "/host-applications" + path, headers=headers)

    def status_of(self, user_id):
        return self.database.find(user_id)["application_status"]

    def test_admin_sees_only_pending_applications_oldest_first(self):
        response = self.call("GET")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.json()["applications"]], [FIRST, SECOND])
        self.assertEqual(response.json()["applications"][0], {**DETAILS, "id": FIRST, "application_status": "pending"})

    def test_admin_is_told_how_many_applications_wait_without_their_details(self):
        response = self.call("GET", "/pending-count")
        self.assertEqual((response.status_code, response.json()), (200, {"count": 2}))
        self.call("POST", f"/{FIRST}/approve")
        self.call("POST", f"/{SECOND}/reject")
        self.assertEqual(self.call("GET", "/pending-count").json(), {"count": 0})

    def test_approval_uses_the_database_function_that_makes_the_family_a_host(self):
        response = self.call("POST", f"/{FIRST}/approve")
        self.assertEqual((response.status_code, response.json()), (200, {"id": FIRST, "application_status": "approved"}))
        self.assertEqual(self.database.calls, [("approve_host", {"p_admin": ADMIN, "p_host": FIRST})])
        self.assertEqual(self.status_of(SECOND), "pending")

    def test_rejection_changes_only_the_chosen_application(self):
        response = self.call("POST", f"/{FIRST}/reject")
        self.assertEqual((response.status_code, response.json()), (200, {"id": FIRST, "application_status": "rejected"}))
        self.assertEqual([self.status_of(item) for item in (FIRST, SECOND, DECIDED)], ["rejected", "pending", "approved"])
        self.assertEqual(self.database.calls, [])

    def test_a_decided_or_unknown_application_cannot_be_decided(self):
        self.call("POST", f"/{FIRST}/reject")
        for user_id in (FIRST, DECIDED, "00000000-0000-4000-8000-000000000099"):
            for decision in ("approve", "reject"):
                with self.subTest(user_id=user_id, decision=decision):
                    response = self.call("POST", f"/{user_id}/{decision}")
                    self.assertEqual(response.status_code, 409)
                    self.assertNotIn("secret", response.text)
        self.assertEqual([self.status_of(item) for item in (FIRST, DECIDED)], ["rejected", "approved"])

    def test_only_an_admin_can_review(self):
        for role, expected in ((None, 401), ("applicant", 403), ("guest", 403), ("host", 403)):
            for method, path in (("GET", ""), ("GET", "/pending-count"), ("POST", f"/{FIRST}/approve"), ("POST", f"/{FIRST}/reject")):
                with self.subTest(role=role, path=path):
                    self.assertEqual(self.call(method, path, role).status_code, expected)
        self.assertEqual(self.status_of(FIRST), "pending")

    def test_database_errors_do_not_leak_details(self):
        self.use_database(FakeHosts(row(FIRST), error=RuntimeError("secret-connection")))
        for method, path in (("GET", ""), ("GET", "/pending-count"), ("POST", f"/{FIRST}/approve"), ("POST", f"/{FIRST}/reject")):
            with self.subTest(path=path):
                response = self.call(method, path)
                self.assertEqual(response.status_code, 500)
                self.assertNotIn("secret", response.text)


if __name__ == "__main__":
    unittest.main()
