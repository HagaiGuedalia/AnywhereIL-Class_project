import os
import unittest
from unittest.mock import patch
from uuid import UUID

from fastapi import HTTPException
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError

import main
from auth import CurrentUser, get_current_user

APPLICANT = UUID("00000000-0000-4000-8000-000000000005")
VALID = {
    "full_name": "משפחת לוי",
    "phone": "050-123 4567",
    "city": "בית שמש",
    "neighborhood": "",
    "address": "רחוב הדוגמה 5",
    "capacity": 3,
    "allowed_meals": ["friday_dinner", "saturday_lunch"],
    "kashrut_level": "kosher",
    "sleeping": True,
    "about_family": None,
}


class FakeDatabase:
    """Like the table, it accepts one row for each user."""

    def __init__(self, error=None):
        self.rows = []
        self.error = error

    def table(self, name):
        assert name == "host_profiles"
        return self

    def insert(self, record):
        self.record = record
        return self

    def execute(self):
        if self.error:
            raise self.error
        if any(row["user_id"] == self.record["user_id"] for row in self.rows):
            raise APIError({"code": "23505", "message": "duplicate key", "details": "secret-row"})
        self.rows.append(self.record)


class HostApplicationApiTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"APP_ENV": "local", "DEV_AUTH_MODE": "true"}, clear=True))
        self.addCleanup(main.app.dependency_overrides.clear)
        self.use_database(FakeDatabase())
        self.sign_in(None)
        self.client = TestClient(main.app, base_url="http://localhost:8000", client=("127.0.0.1", 1234))

    def use_database(self, database):
        self.database = database
        main.app.dependency_overrides[main.get_supabase] = lambda: database

    def sign_in(self, role):
        main.app.dependency_overrides[get_current_user] = lambda: CurrentUser(APPLICANT, role)

    def submit(self, **changes):
        return self.client.post("/host-applications", json={**VALID, **changes})

    def test_application_is_saved_as_pending_for_the_signed_in_user(self):
        response = self.submit()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {"application_status": "pending"})
        self.assertEqual(self.database.rows, [{
            **VALID,
            "user_id": str(APPLICANT),
            "phone": "0501234567",
            "neighborhood": None,
            "application_status": "pending",
        }])

    def test_applicant_cannot_choose_the_owner_status_or_reviewer(self):
        for field, value in (
            ("user_id", "00000000-0000-4000-8000-000000000001"),
            ("application_status", "approved"),
            ("approved_by", "00000000-0000-4000-8000-000000000003"),
        ):
            with self.subTest(field=field):
                response = self.submit(**{field: value})
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["errors"], {field: "שדה לא מוכר"})
        self.assertEqual(self.database.rows, [])

    def test_invalid_fields_return_hebrew_messages_without_the_values(self):
        response = self.submit(phone="secret-phone", city="Haifa", capacity=0)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json(), {
            "detail": "Invalid request",
            "errors": {
                "phone": "יש להזין מספר טלפון תקין",
                "city": "יש לבחור עיר או יישוב מהרשימה",
                "capacity": "יש להזין מספר שלם בין 1 ל-20",
            },
        })
        self.assertEqual(self.database.rows, [])

    def test_body_that_is_not_an_object_is_rejected(self):
        for body in ([], "text", None):
            with self.subTest(body=body):
                self.assertEqual(self.client.post("/host-applications", json=body).status_code, 422)

    def test_second_application_is_refused_and_the_first_is_kept(self):
        self.submit()
        response = self.submit(full_name="משפחה אחרת")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json(), {"detail": "Application already exists"})
        self.assertEqual([row["full_name"] for row in self.database.rows], ["משפחת לוי"])

    def test_missing_identity_is_unauthorized(self):
        del main.app.dependency_overrides[get_current_user]
        self.assertEqual(self.submit().status_code, 401)
        self.assertEqual(self.database.rows, [])

    def test_users_who_already_have_a_role_are_forbidden(self):
        for role in ("guest", "host", "admin"):
            with self.subTest(role=role):
                self.sign_in(role)
                self.assertEqual(self.submit().status_code, 403)
        self.assertEqual(self.database.rows, [])

    def test_database_errors_do_not_leak_details(self):
        for error in (
            RuntimeError("secret-connection-string"),
            APIError({"code": "23503", "message": "secret-table"}),
        ):
            with self.subTest(error=type(error).__name__):
                self.use_database(FakeDatabase(error))
                response = self.submit()
                self.assertEqual(response.status_code, 500)
                self.assertEqual(response.json(), {"detail": "Database write failed"})

    def test_missing_database_is_reported_as_unavailable(self):
        del main.app.dependency_overrides[main.get_supabase]
        response = self.submit()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Database unavailable"})


if __name__ == "__main__":
    unittest.main()
