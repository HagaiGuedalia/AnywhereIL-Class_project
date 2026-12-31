import datetime
import hashlib
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from postgrest.exceptions import APIError

import main

ADMIN = "00000000-0000-4000-8000-000000000003"
APPLICANT = "00000000-0000-4000-8000-000000000005"
NOW = datetime.datetime.now(datetime.timezone.utc)
FAMILY = {
    "full_name": "משפחת לוי", "phone": "0501234567", "city": "חיפה", "neighborhood": None, "address": None,
    "capacity": 3, "allowed_meals": ["friday_dinner"], "kashrut_level": "kosher", "sleeping": True,
    "about_family": None,
}


def digest(token):
    return "\\x" + hashlib.sha256(token.encode()).hexdigest()


def invitation(token, days=1, used_by=None):
    return {
        "id": "id-" + token, "token_hash": digest(token), "created_by": ADMIN, "used_by": used_by,
        "created_at": (NOW - datetime.timedelta(days=9)).isoformat(),
        "expires_at": (NOW + datetime.timedelta(days=days)).isoformat(),
        "used_at": NOW.isoformat() if used_by else None,
    }


class FakeInvitations:
    """The two tables, and redeem_host_invitation as in database/008_redeem_invitation.sql."""

    def __init__(self, *invitations, families=(), error=None):
        self.tables = {"host_invitations": list(invitations), "host_profiles": list(families)}
        self.error = error
        self.calls = []

    def table(self, name):
        return _Query(self, self.tables[name])

    def rpc(self, name, params):
        assert name == "redeem_host_invitation"
        self.calls.append(params)
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=self.redeem(params)))

    def redeem(self, params):
        if self.error:
            raise self.error
        found = next((row for row in self.tables["host_invitations"] if row["token_hash"] == params["p_token_hash"]), None)
        if found is None:
            return "unknown"
        if found["used_by"]:
            return "used"
        if datetime.datetime.fromisoformat(found["expires_at"]) <= NOW:
            return "expired"
        if any(row["user_id"] == params["p_user"] for row in self.tables["host_profiles"]):
            raise APIError({"code": "23505", "message": "secret-detail"})
        found["used_by"] = params["p_user"]
        return "saved"


class _Query:
    def __init__(self, database, rows):
        self.database, self.rows = database, rows

    def select(self, columns):
        self.columns = columns.split(",")
        return self

    def insert(self, record):
        self.rows.append({"id": "new", "created_at": NOW.isoformat(), "used_by": None, "used_at": None, **record})
        self.rows, self.columns = self.rows[-1:], list(self.rows[-1])
        return self

    def eq(self, column, value):
        return self.in_(column, [value])

    def in_(self, column, values):
        self.rows = [row for row in self.rows if row[column] in values]
        return self

    def order(self, column, desc=False):
        self.rows = sorted(self.rows, key=lambda row: row[column], reverse=desc)
        return self

    def execute(self):
        if self.database.error:
            raise self.database.error
        return SimpleNamespace(data=[{name: row[name] for name in self.columns} for row in self.rows])


class HostInvitationApiTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"APP_ENV": "local", "DEV_AUTH_MODE": "true"}, clear=True))
        self.addCleanup(main.app.dependency_overrides.clear)
        self.use_database(FakeInvitations(
            invitation("valid"), invitation("expired", days=-1), invitation("used", used_by="family"),
            families=[{"user_id": "family", "full_name": "משפחת כהן"}],
        ))
        self.client = TestClient(main.app, base_url="http://localhost:8000", client=("127.0.0.1", 1234))

    def use_database(self, database):
        self.database = database
        main.app.dependency_overrides[main.get_supabase] = lambda: database

    def call(self, method, path="", role="admin", **options):
        headers = {"X-Dev-Role": role, "X-Dev-User-Id": f"dev_{role}"} if role else {}
        return self.client.request(method, "/host-invitations" + path, headers=headers, **options)

    def redeem(self, token, role="applicant", **changes):
        return self.call("POST", "/redeem", role, json={"token": token, "application": {**FAMILY, **changes}})

    def test_created_invitation_stores_only_the_digest_of_a_random_token(self):
        first, second = self.call("POST"), self.call("POST")
        self.assertEqual(first.status_code, 201)
        token = first.json()["token"]
        self.assertGreaterEqual(len(token), 43)
        self.assertNotEqual(token, second.json()["token"])
        saved = self.database.tables["host_invitations"][-2]
        self.assertEqual((saved["token_hash"], saved["created_by"]), (digest(token), ADMIN))
        self.assertNotIn(token, str(saved))
        lifetime = datetime.datetime.fromisoformat(first.json()["expires_at"]) - datetime.datetime.now(datetime.timezone.utc)
        self.assertAlmostEqual(lifetime.total_seconds(), 14 * 86400, delta=60)
        self.assertEqual(self.redeem(token).status_code, 201)

    def test_admin_sees_which_invitations_were_used_and_by_whom(self):
        response = self.call("GET")
        self.assertEqual(response.status_code, 200)
        rows = {row["id"]: row for row in response.json()["invitations"]}
        self.assertEqual({key: (row["status"], row["used_by"]) for key, row in rows.items()}, {
            "id-valid": ("valid", None), "id-expired": ("expired", None), "id-used": ("used", "משפחת כהן")})
        self.assertEqual(set(rows["id-used"]), {"id", "status", "created_at", "expires_at", "used_at", "used_by"})
        self.assertNotIn("token", response.text)

    def test_link_can_be_checked_before_filling_the_form(self):
        for token in ("valid", "expired", "used", "unknown"):
            with self.subTest(token=token):
                response = self.call("POST", "/check", None, json={"token": token})
                self.assertEqual((response.status_code, response.json()), (200, {"status": token}))

    def test_valid_link_saves_a_pending_application_for_the_signed_in_family(self):
        response = self.redeem("valid", phone="050-123 4567")
        self.assertEqual((response.status_code, response.json()), (201, {"application_status": "pending"}))
        self.assertEqual(self.database.calls, [{
            "p_token_hash": digest("valid"), "p_user": APPLICANT, "p_full_name": "משפחת לוי", "p_phone": "0501234567",
            "p_city": "חיפה", "p_capacity": 3, "p_meals": ["friday_dinner"], "p_sleeping": True, "p_kashrut": "kosher",
            "p_address": None, "p_neighborhood": None, "p_about_family": None,
        }])

    def test_link_works_once_and_other_links_are_refused(self):
        self.assertEqual(self.redeem("valid").status_code, 201)
        for token, code, detail in (
            ("valid", 410, "Invitation used"), ("used", 410, "Invitation used"),
            ("expired", 410, "Invitation expired"), ("unknown", 404, "Invitation unknown"),
        ):
            with self.subTest(token=token):
                response = self.redeem(token)
                self.assertEqual((response.status_code, response.json()), (code, {"detail": detail}))

    def test_family_that_already_applied_keeps_the_link_unused(self):
        self.database.tables["host_profiles"].append({"user_id": APPLICANT, "full_name": "x"})
        response = self.redeem("valid")
        self.assertEqual((response.status_code, response.json()), (409, {"detail": "Application already exists"}))
        self.assertIsNone(self.database.tables["host_invitations"][0]["used_by"])

    def test_invalid_details_return_hebrew_messages_and_keep_the_link(self):
        response = self.redeem("valid", city="Haifa", application_status="approved")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["errors"], {
            "city": "יש לבחור עיר או יישוב מהרשימה", "application_status": "שדה לא מוכר"})
        for body in ({}, {"token": "valid"}, {"token": "", "application": FAMILY}, {"token": "x" * 201, "application": FAMILY}):
            self.assertEqual(self.call("POST", "/redeem", "applicant", json=body).status_code, 422)
        self.assertEqual(self.database.calls, [])

    def test_permissions(self):
        for role, expected in ((None, 401), ("applicant", 403), ("guest", 403), ("host", 403)):
            with self.subTest(role=role):
                self.assertEqual(self.call("GET", role=role).status_code, expected)
                self.assertEqual(self.call("POST", role=role).status_code, expected)
        for role, expected in ((None, 401), ("guest", 403), ("host", 403), ("admin", 403)):
            with self.subTest(role=role):
                self.assertEqual(self.redeem("valid", role).status_code, expected)
        self.assertEqual(self.database.calls, [])

    def test_database_errors_do_not_leak_details(self):
        self.use_database(FakeInvitations(error=RuntimeError("secret-connection")))
        for response in (self.call("GET"), self.call("POST"), self.redeem("valid"),
                         self.call("POST", "/check", None, json={"token": "valid"})):
            self.assertEqual(response.status_code, 500)
            self.assertNotIn("secret", response.text)


if __name__ == "__main__":
    unittest.main()
