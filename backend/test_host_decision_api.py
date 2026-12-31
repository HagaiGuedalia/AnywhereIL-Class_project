import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from fake_hosts import FakeHosts

HOST = "00000000-0000-4000-8000-000000000002"
APPLICANT = "00000000-0000-4000-8000-000000000005"
OTHER = "00000000-0000-4000-8000-000000000022"


def row(user_id, status):
    return {"user_id": user_id, "application_status": status}


class HostDecisionApiTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"APP_ENV": "local", "DEV_AUTH_MODE": "true"}, clear=True))
        self.addCleanup(main.app.dependency_overrides.clear)
        self.client = TestClient(main.app, base_url="http://localhost:8000", client=("127.0.0.1", 1234))

    def ask(self, database, role="applicant"):
        main.app.dependency_overrides[main.get_supabase] = lambda: database
        headers = {"X-Dev-Role": role, "X-Dev-User-Id": f"dev_{role}"} if role else {}
        return self.client.get("/host-applications/mine", headers=headers)

    def test_family_sees_the_status_of_its_own_application(self):
        for role, user_id in (("applicant", APPLICANT), ("host", HOST)):
            for status in ("pending", "approved", "rejected", "suspended"):
                with self.subTest(role=role, status=status):
                    response = self.ask(FakeHosts(row(OTHER, "none of your business"), row(user_id, status)), role)
                    self.assertEqual((response.status_code, response.json()), (200, {"application_status": status}))

    def test_user_who_did_not_apply_gets_no_status(self):
        response = self.ask(FakeHosts(row(OTHER, "approved")))
        self.assertEqual((response.status_code, response.json()), (200, {"application_status": None}))

    def test_only_a_family_can_ask(self):
        for role, code in (("guest", 403), ("admin", 403), (None, 401)):
            with self.subTest(role=role):
                self.assertEqual(self.ask(FakeHosts(), role).status_code, code)

    def test_database_error_does_not_leak_details(self):
        response = self.ask(FakeHosts(error=RuntimeError("secret-detail")))
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("secret-detail", response.text)


if __name__ == "__main__":
    unittest.main()
