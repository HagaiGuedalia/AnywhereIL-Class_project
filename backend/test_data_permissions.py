import os
import unittest
from unittest.mock import MagicMock, patch
from uuid import UUID

from fastapi.testclient import TestClient

import main
from auth import CurrentUser, get_current_user
from fake_hosts import FakeHosts
from test_host_admin import BODY as ADMIN_HOST_BODY
from test_hosting_requests import FakeSupabase


FIRST = UUID("00000000-0000-4000-8000-000000000021")
SECOND = UUID("00000000-0000-4000-8000-000000000022")
HOST_DETAILS = {
    "full_name": "Family", "phone": "0501234567", "city": "חיפה",
    "neighborhood": None, "address": None, "capacity": 3,
    "allowed_meals": ["friday_dinner"], "kashrut_level": "kosher",
    "sleeping": False, "about_family": None,
}


class OwnDataTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"APP_ENV": "local", "DEV_AUTH_MODE": "true"}, clear=True))
        self.addCleanup(main.app.dependency_overrides.clear)
        self.client = TestClient(main.app, base_url="http://localhost:8000", client=("127.0.0.1", 1234))

    def sign_in(self, user_id, role):
        main.app.dependency_overrides[get_current_user] = lambda: CurrentUser(user_id, role)

    def test_two_guests_cannot_read_each_others_requests_even_with_owner_query(self):
        db = FakeSupabase(storage=[
            {"id": "first", "guest_id": str(FIRST), "cities": ["חיפה"], "notes": "first-private"},
            {"id": "second", "guest_id": str(SECOND), "cities": ["חיפה"], "notes": "second-private"},
        ])
        main.app.dependency_overrides[main.get_supabase] = lambda: db
        for owner, other, expected, private in (
            (FIRST, SECOND, "first", "second-private"),
            (SECOND, FIRST, "second", "first-private"),
        ):
            with self.subTest(owner=owner):
                self.sign_in(owner, "guest")
                response = self.client.get("/requests", params={"guest_id": str(other), "city": "חיפה"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual([row["id"] for row in response.json()["requests"]], [expected])
                self.assertNotIn(private, response.text)

    def test_host_profile_and_application_status_follow_signed_in_identity(self):
        db = FakeHosts(
            {**HOST_DETAILS, "user_id": str(FIRST), "full_name": "first-private",
             "application_status": "approved"},
            {**HOST_DETAILS, "user_id": str(SECOND), "full_name": "second-private",
             "application_status": "approved"},
        )
        main.app.dependency_overrides[main.get_supabase] = lambda: db
        for owner, other, expected in ((FIRST, SECOND, "first-private"), (SECOND, FIRST, "second-private")):
            with self.subTest(owner=owner):
                self.sign_in(owner, "host")
                response = self.client.get("/host-profile", params={"user_id": str(other)})
                self.assertEqual(response.status_code, 200)
                self.assertEqual((response.json()["id"], response.json()["full_name"]), (str(owner), expected))
                self.assertNotIn(str(other), response.text)

        self.sign_in(FIRST, "host")
        response = self.client.put(
            "/host-profile", params={"user_id": str(SECOND)},
            json={**HOST_DETAILS, "full_name": "updated-first"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(db.find(FIRST)["full_name"], "updated-first")
        self.assertEqual(db.find(SECOND)["full_name"], "second-private")

        db.find(SECOND)["application_status"] = "rejected"
        for owner, other, expected in ((FIRST, SECOND, "approved"), (SECOND, FIRST, "rejected")):
            with self.subTest(owner=owner):
                self.sign_in(owner, None)
                response = self.client.get("/host-applications/mine", params={"user_id": str(other)})
                self.assertEqual((response.status_code, response.json()), (200, {"application_status": expected}))


class AdminAccessTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"APP_ENV": "local", "DEV_AUTH_MODE": "true"}, clear=True))
        self.addCleanup(main.app.dependency_overrides.clear)
        self.client = TestClient(main.app, base_url="http://localhost:8000", client=("127.0.0.1", 1234))

    def test_non_admins_cannot_reach_admin_data_or_mutations(self):
        db = MagicMock()
        main.app.dependency_overrides[main.get_supabase] = lambda: db
        routes = (
            ("GET", "/hosts", None),
            ("PUT", f"/hosts/{FIRST}", HOST_DETAILS),
            ("GET", "/host-applications", None),
            ("GET", "/host-applications/pending-count", None),
            ("POST", f"/host-applications/{FIRST}/approve", None),
            ("POST", f"/host-applications/{FIRST}/reject", None),
            ("GET", "/host-invitations", None),
            ("POST", "/host-invitations", None),
        )
        for role in (None, "guest", "host", "applicant"):
            headers = {} if role is None else {"X-Dev-User-Id": f"dev_{role}", "X-Dev-Role": role}
            for method, path, body in routes:
                with self.subTest(role=role, method=method, path=path):
                    response = self.client.request(method, path, headers=headers, json=body)
                    self.assertEqual(response.status_code, 401 if role is None else 403)
        db.table.assert_not_called()
        db.rpc.assert_not_called()

    def test_verified_host_admin_actions_reject_every_non_admin_role(self):
        with patch.dict(os.environ, {"HOST_ADMIN_API_ENABLED": "true"}, clear=True):
            db = MagicMock()
            db.auth.get_user.return_value.user.id = str(FIRST)
            main.app.dependency_overrides[main.get_supabase] = lambda: db
            routes = (
                ("/admin/hosts", ADMIN_HOST_BODY),
                (f"/admin/hosts/{SECOND}/approve", None),
                (f"/admin/hosts/{SECOND}/suspend", {"reopen_future": True}),
                (f"/admin/hosts/{SECOND}/restore", None),
            )
            for roles in ([], [{"role": "guest"}], [{"role": "host"}]):
                db.table.return_value.select.return_value.eq.return_value.execute.return_value.data = roles
                for path, body in routes:
                    with self.subTest(roles=roles, path=path):
                        response = self.client.post(path, headers={"Authorization": "Bearer test"}, json=body)
                        self.assertEqual(response.status_code, 403)
            db.table.return_value.select.return_value.eq.assert_called_with("user_id", str(FIRST))
            db.rpc.assert_not_called()
            db.auth.admin.create_user.assert_not_called()
            db.auth.admin.invite_user_by_email.assert_not_called()


if __name__ == "__main__":
    unittest.main()
