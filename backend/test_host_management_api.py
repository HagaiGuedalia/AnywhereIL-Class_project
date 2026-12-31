import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import host_management_router
import main
from fake_hosts import FakeHosts

ACTIVE = "00000000-0000-4000-8000-000000000021"
SUSPENDED = "00000000-0000-4000-8000-000000000022"
PENDING = "00000000-0000-4000-8000-000000000023"
REJECTED = "00000000-0000-4000-8000-000000000024"
DETAILS = {
    "full_name": "משפחת לוי", "phone": "0501234567", "city": "חיפה", "neighborhood": None, "address": None,
    "capacity": 3, "allowed_meals": ["friday_dinner"], "kashrut_level": "kosher", "sleeping": True,
    "about_family": None,
}


def row(user_id, status, **changes):
    return {**DETAILS, "user_id": user_id, "application_status": status, "approved_by": "admin", **changes}


class HostManagementApiTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"APP_ENV": "local", "DEV_AUTH_MODE": "true"}, clear=True))
        self.addCleanup(main.app.dependency_overrides.clear)
        self.use_database(FakeHosts(
            row(SUSPENDED, "suspended", full_name="Cohen כהן-מור", city="אילת", phone="+972539998877"),
            row(ACTIVE, "approved"), row(PENDING, "pending"), row(REJECTED, "rejected"),
        ))
        self.client = TestClient(main.app, base_url="http://localhost:8000", client=("127.0.0.1", 1234))

    def use_database(self, database):
        self.database = database
        main.app.dependency_overrides[main.get_supabase] = lambda: database

    def call(self, method, path="", role="admin", **options):
        headers = {"X-Dev-Role": role, "X-Dev-User-Id": f"dev_{role}"} if role else {}
        return self.client.request(method, "/hosts" + path, headers=headers, **options)

    def found(self, search=""):
        response = self.call("GET", params={"search": search})
        self.assertEqual(response.status_code, 200)
        return [host["id"] for host in response.json()["hosts"]]

    def test_list_has_active_and_suspended_hosts_only(self):
        self.assertEqual(self.found(), [SUSPENDED, ACTIVE])
        host = self.call("GET").json()["hosts"][1]
        self.assertEqual(host, {**DETAILS, "id": ACTIVE, "application_status": "approved"})

    def test_search_by_part_of_the_name_city_or_phone(self):
        for search, expected in (
            ("לוי", [ACTIVE]), ("cohen", [SUSPENDED]), ("  אילת ", [SUSPENDED]), ("050-123 45", [ACTIVE]),
            ("99988", [SUSPENDED]), ("אין כזה", []), ("-", [SUSPENDED]), ("%", []), ("*", []), ("),(", []),
        ):
            with self.subTest(search=search):
                self.assertEqual(self.found(search), expected)

    def test_search_covers_hosts_beyond_the_first_page(self):
        with patch.object(host_management_router, "PAGE_SIZE", 1):
            self.assertEqual(self.found(), [SUSPENDED, ACTIVE])
            self.assertEqual(self.found("לוי"), [ACTIVE])

    def test_admin_edits_details_without_changing_the_status(self):
        changes = {**DETAILS, "full_name": "משפחה אחרת", "capacity": 9}
        response = self.call("PUT", f"/{SUSPENDED}", json=changes)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {**changes, "id": SUSPENDED, "application_status": "suspended"})
        self.assertEqual(self.database.find(ACTIVE), row(ACTIVE, "approved"))

    def test_edit_uses_the_form_rules_and_refuses_other_fields(self):
        for changes, errors in (
            ({"city": "Haifa"}, {"city": "יש לבחור עיר או יישוב מהרשימה"}),
            ({"application_status": "approved"}, {"application_status": "שדה לא מוכר"}),
        ):
            response = self.call("PUT", f"/{ACTIVE}", json={**DETAILS, **changes})
            self.assertEqual((response.status_code, response.json()["errors"]), (422, errors))
        self.assertEqual(self.database.find(ACTIVE), row(ACTIVE, "approved"))

    def test_only_a_host_can_be_edited_here(self):
        for user_id in (PENDING, REJECTED, "00000000-0000-4000-8000-000000000099"):
            with self.subTest(user_id=user_id):
                response = self.call("PUT", f"/{user_id}", json={**DETAILS, "capacity": 9})
                self.assertEqual(response.status_code, 404)
        self.assertEqual(self.database.find(PENDING), row(PENDING, "pending"))

    def test_only_an_admin_can_manage_hosts(self):
        for role, expected in ((None, 401), ("applicant", 403), ("guest", 403), ("host", 403)):
            with self.subTest(role=role):
                self.assertEqual(self.call("GET", role=role).status_code, expected)
                self.assertEqual(self.call("PUT", f"/{ACTIVE}", role, json=DETAILS).status_code, expected)

    def test_database_errors_do_not_leak_details(self):
        self.use_database(FakeHosts(error=RuntimeError("secret-connection")))
        for response in (self.call("GET"), self.call("PUT", f"/{ACTIVE}", json=DETAILS)):
            self.assertEqual(response.status_code, 500)
            self.assertNotIn("secret", response.text)


if __name__ == "__main__":
    unittest.main()
