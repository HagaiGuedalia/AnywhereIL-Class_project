import datetime
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main


class FakeResponse:
    def __init__(self, data):
        self.data = data


class FakeTable:
    def __init__(self, storage, fail_on=None):
        self.storage = storage
        self.fail_on = fail_on
        self._city_filter = None

    def insert(self, record):
        self._pending_insert = dict(record)
        return self

    def select(self, _cols):
        self._pending_insert = None
        return self

    def order(self, _col, desc=False):
        return self

    def limit(self, _n):
        return self

    def eq(self, col, val):
        if col == "city":
            self._city_filter = val
        return self

    def execute(self):
        if self.fail_on == "insert" and getattr(self, "_pending_insert", None) is not None:
            raise RuntimeError("secret-db-connection-string-should-never-leak")
        if self.fail_on == "select" and getattr(self, "_pending_insert", None) is None:
            raise RuntimeError("secret-db-read-error-should-never-leak")

        if getattr(self, "_pending_insert", None) is not None:
            row = dict(self._pending_insert)
            row["id"] = len(self.storage) + 1
            self.storage.append(row)
            return FakeResponse([row])

        rows = list(self.storage)
        if self._city_filter:
            rows = [r for r in rows if r.get("city") == self._city_filter]
        return FakeResponse(rows)


class FakeSupabase:
    def __init__(self, storage=None, fail_on=None):
        self.storage = storage if storage is not None else []
        self.fail_on = fail_on

    def table(self, name):
        assert name == "hosting_requests"
        return FakeTable(self.storage, fail_on=self.fail_on)


class HostingRequestApiTests(unittest.TestCase):
    def setUp(self):
        self.storage = []
        self.fake_db = FakeSupabase(self.storage)
        main.app.dependency_overrides[main.get_supabase] = lambda: self.fake_db
        self.client = TestClient(main.app)
        self.future_date = (datetime.date.today() + datetime.timedelta(days=7)).isoformat()

    def tearDown(self):
        main.app.dependency_overrides.clear()

    def test_submit_valid_request_with_meals_and_sleeping_returns_confirmation_and_host_card(self):
        payload = {
            "guest_name": "נועה כהן",
            "guest_type": "student",
            "city": "ירושלים",
            "hosting_date": self.future_date,
            "guests_count": 2,
            "meals": ["friday_dinner", "shabbat_lunch"],
            "needs_sleeping": True,
            "kashrut_level": "mehadrin",
            "allergies_notes": "ללא אגוזים",
            "bio_notes": "סטודנטית למדעי המחשב, אשמח להכיר!",
        }
        res = self.client.post("/requests", json=payload)
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(body["status"], "confirmed")
        self.assertEqual(body["confirmation_code"], "AII-1")
        self.assertEqual(body["request"]["city"], "ירושלים")
        self.assertEqual(body["request"]["meals"], ["friday_dinner", "shabbat_lunch"])
        self.assertTrue(body["request"]["needs_sleeping"])

        host_card = body["host_card"]
        self.assertEqual(host_card["sleeping_label"], "נדרש מקום לינה")
        self.assertIn("סעודת ליל שבת", host_card["meals_labels"])
        self.assertIn("סעודת שבת בצהריים", host_card["meals_labels"])

        # Saved details are also shown in GET /requests for hosts
        list_res = self.client.get("/requests")
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(list_res.json()["count"], 1)
        self.assertEqual(list_res.json()["requests"][0]["sleeping_label"], "נדרש מקום לינה")

    def test_past_date_is_rejected_with_422(self):
        past_date = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        res = self.client.post(
            "/requests",
            json={
                "guest_name": "דני לוי",
                "city": "תל אביב",
                "hosting_date": past_date,
                "meals": ["friday_dinner"],
                "needs_sleeping": False,
            },
        )
        self.assertEqual(res.status_code, 422)

    def test_empty_meals_and_no_sleeping_is_rejected_with_422(self):
        res = self.client.post(
            "/requests",
            json={
                "guest_name": "דני לוי",
                "city": "חיפה",
                "hosting_date": self.future_date,
                "meals": [],
                "needs_sleeping": False,
            },
        )
        self.assertEqual(res.status_code, 422)

    def test_database_write_error_does_not_leak_internal_details(self):
        main.app.dependency_overrides[main.get_supabase] = lambda: FakeSupabase(
            fail_on="insert"
        )
        res = self.client.post(
            "/requests",
            json={
                "guest_name": "דני לוי",
                "city": "באר שבע",
                "hosting_date": self.future_date,
                "meals": ["shabbat_lunch"],
                "needs_sleeping": False,
            },
        )
        self.assertEqual(res.status_code, 500)
        self.assertEqual(res.json()["detail"], "Database write failed")
        self.assertNotIn("secret-db", res.text)

    def test_ai_draft_bio_fallback_returns_hebrew_draft_without_api_key(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            res = self.client.post(
                "/ai/draft-bio",
                json={
                    "guest_name": "יוסי",
                    "guest_type": "lone_soldier",
                    "city": "ירושלים",
                    "meals": ["friday_dinner", "shabbat_lunch"],
                    "needs_sleeping": True,
                    "allergies_notes": "צמחוני",
                },
            )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["source"], "fallback")
        self.assertIn("יוסי", body["draft"])
        self.assertIn("ירושלים", body["draft"])
        self.assertIn("מקום לינה", body["draft"])


if __name__ == "__main__":
    unittest.main()
