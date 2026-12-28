import datetime
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from requests_router import DEV_USER_UUIDS


class FakeResponse:
    def __init__(self, data):
        self.data = data


class FakeTable:
    def __init__(self, storage, fail_on=None):
        self.storage = storage
        self.fail_on = fail_on
        self._city_filter = None
        self._pending_insert = None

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

    def contains(self, col, vals):
        if col == "cities" and vals:
            self._city_filter = vals[0]
        return self

    def execute(self):
        if self.fail_on == "insert" and self._pending_insert is not None:
            raise RuntimeError("secret-db-connection-string-should-never-leak")
        if self.fail_on == "select" and self._pending_insert is None:
            raise RuntimeError("secret-db-read-error-should-never-leak")

        if self._pending_insert is not None:
            row = dict(self._pending_insert)
            idx = len(self.storage) + 1
            row["id"] = f"11111111-1111-4000-8000-00000000000{idx}"
            row.setdefault("request_group_id", f"22222222-2222-4000-8000-00000000000{idx}")
            self.storage.append(row)
            return FakeResponse([row])

        rows = list(self.storage)
        if self._city_filter:
            rows = [r for r in rows if self._city_filter in (r.get("cities") or [])]
        return FakeResponse(rows)


class FakeSupabase:
    def __init__(self, storage=None, fail_on=None):
        self.storage = storage if storage is not None else []
        self.fail_on = fail_on

    def table(self, name):
        # Must match database/003_requests.sql table name (AB#179)
        assert name == "requests"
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

    def test_submit_valid_request_aligned_with_179_schema_returns_host_card(self):
        payload = {
            "cities": ["ירושלים"],
            "hosting_date": self.future_date,
            "guests_count": 2,
            "meals": ["friday_dinner", "saturday_lunch"],
            "sleeping": True,
            "kashrut_level": "mehadrin",
            "notes": "סטודנטית למדעי המחשב, ללא אגוזים.",
        }
        res = self.client.post(
            "/requests",
            json=payload,
            headers={"X-Dev-User-Id": "dev_guest", "X-Dev-Role": "guest"},
        )
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(body["status"], "confirmed")
        self.assertEqual(body["confirmation_code"], "AII-11111111")
        self.assertEqual(body["request"]["guest_id"], DEV_USER_UUIDS["dev_guest"])
        self.assertEqual(body["request"]["cities"], ["ירושלים"])
        self.assertEqual(body["request"]["meals"], ["friday_dinner", "saturday_lunch"])
        self.assertTrue(body["request"]["sleeping"])

        host_card = body["host_card"]
        self.assertEqual(host_card["sleeping_label"], "נדרש מקום לינה")
        self.assertIn("סעודת ליל שבת", host_card["meals_labels"])
        self.assertIn("סעודת שבת בצהריים", host_card["meals_labels"])

        # Saved details are visible in GET /requests filtered by city
        list_res = self.client.get("/requests?city=ירושלים")
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(list_res.json()["count"], 1)
        self.assertEqual(list_res.json()["requests"][0]["sleeping_label"], "נדרש מקום לינה")

    def test_past_date_is_rejected_with_422(self):
        past_date = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        res = self.client.post(
            "/requests",
            json={
                "cities": ["תל אביב-יפו"],
                "hosting_date": past_date,
                "meals": ["friday_dinner"],
                "sleeping": False,
            },
        )
        self.assertEqual(res.status_code, 422)

    def test_empty_meals_and_invalid_kashrut_rejected_with_422(self):
        res_empty = self.client.post(
            "/requests",
            json={
                "cities": ["חיפה"],
                "hosting_date": self.future_date,
                "meals": [],
                "sleeping": True,
            },
        )
        self.assertEqual(res_empty.status_code, 422)

        res_kashrut = self.client.post(
            "/requests",
            json={
                "cities": ["חיפה"],
                "hosting_date": self.future_date,
                "meals": ["seuda_shlishit"],
                "kashrut_level": "invalid_level",
            },
        )
        self.assertEqual(res_kashrut.status_code, 422)

    def test_database_write_error_does_not_leak_internal_details(self):
        main.app.dependency_overrides[main.get_supabase] = lambda: FakeSupabase(
            fail_on="insert"
        )
        res = self.client.post(
            "/requests",
            json={
                "cities": ["באר שבע"],
                "hosting_date": self.future_date,
                "meals": ["saturday_lunch"],
                "sleeping": False,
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
                    "cities": ["ירושלים"],
                    "meals": ["friday_dinner", "saturday_lunch"],
                    "sleeping": True,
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
