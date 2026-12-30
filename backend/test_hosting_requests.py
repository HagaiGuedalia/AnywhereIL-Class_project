import datetime
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from localities import LOCALITIES

LOCAL_PREVIEW = {"APP_ENV": "local", "DEV_AUTH_MODE": "true"}


def dev_headers(role: str):
    return {"X-Dev-Role": role, "X-Dev-User-Id": f"dev_{role}"}


class FakeResponse:
    def __init__(self, data):
        self.data = data


class FakeTable:
    def __init__(self, storage, fail_on=None):
        self.storage = storage
        self.fail_on = fail_on
        self._city_filter = None
        self._eq_filters = {}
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

    def eq(self, col, val):
        self._eq_filters[col] = val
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
        for col, val in self._eq_filters.items():
            rows = [r for r in rows if r.get(col) == val]
        if self._city_filter:
            rows = [r for r in rows if self._city_filter in (r.get("cities") or [])]
        return FakeResponse(rows)


class FakeSupabase:
    def __init__(self, storage=None, fail_on=None):
        self.storage = storage if storage is not None else []
        self.fail_on = fail_on

    def table(self, name):
        assert name == "requests"
        return FakeTable(self.storage, fail_on=self.fail_on)


class HostingRequestApiTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, LOCAL_PREVIEW, clear=True))
        self.storage = []
        self.fake_db = FakeSupabase(self.storage)
        main.app.dependency_overrides[main.get_supabase] = lambda: self.fake_db
        self.client = TestClient(
            main.app, base_url="http://localhost:8000", client=("127.0.0.1", 1234)
        )
        self.future_date = (datetime.date.today() + datetime.timedelta(days=7)).isoformat()

    def tearDown(self):
        main.app.dependency_overrides.clear()

    def test_auth_required_and_role_enforced_on_requests(self):
        payload = {
            "cities": ["ירושלים"],
            "hosting_date": self.future_date,
            "meals": ["friday_dinner"],
            "sleeping": False,
        }
        # Missing headers -> 401
        self.assertEqual(self.client.post("/requests", json=payload).status_code, 401)
        self.assertEqual(self.client.get("/requests").status_code, 401)

        # Wrong roles -> 403
        self.assertEqual(
            self.client.post("/requests", json=payload, headers=dev_headers("host")).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/requests", json=payload, headers=dev_headers("admin")).status_code,
            403,
        )

    def test_roleless_applicant_cannot_read_guest_requests(self):
        response = self.client.get("/requests", headers=dev_headers("applicant"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.storage, [])

    def test_submit_valid_request_and_sleeping_only_aligned_with_179(self):
        payload = {
            "cities": ["ירושלים"],
            "hosting_date": self.future_date,
            "guests_count": 2,
            "meals": ["friday_dinner", "saturday_lunch"],
            "sleeping": True,
            "kashrut_level": "mehadrin",
            "notes": "סטודנטית למדעי המחשב, ללא אגוזים.",
        }
        res = self.client.post("/requests", json=payload, headers=dev_headers("guest"))
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(body["status"], "confirmed")
        self.assertEqual(body["request"]["guest_id"], "00000000-0000-4000-8000-000000000001")
        self.assertEqual(body["request"]["cities"], ["ירושלים"])
        self.assertEqual(body["request"]["meals"], ["friday_dinner", "saturday_lunch"])
        self.assertTrue(body["request"]["sleeping"])
        self.assertEqual(body["host_card"]["sleeping_label"], "נדרש מקום לינה")
        self.assertIn("סעודת שבת בצהריים", body["host_card"]["meals_labels"])

        # Sleeping-only (empty meals + sleeping=true) matches public.valid_meals in 002_hosts.sql
        sleep_only = self.client.post(
            "/requests",
            json={
                "cities": ["חיפה"],
                "hosting_date": self.future_date,
                "meals": [],
                "sleeping": True,
            },
            headers=dev_headers("guest"),
        )
        self.assertEqual(sleep_only.status_code, 201)
        self.assertEqual(sleep_only.json()["request"]["meals"], [])
        self.assertTrue(sleep_only.json()["request"]["sleeping"])

        # Host can read open requests with meals & sleeping details
        list_res = self.client.get("/requests?city=ירושלים", headers=dev_headers("host"))
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(list_res.json()["count"], 1)
        self.assertEqual(list_res.json()["requests"][0]["sleeping_label"], "נדרש מקום לינה")

    def test_local_preview_fixture_uses_official_city_and_request_is_matchable(self):
        repository = Path(__file__).resolve().parents[1]
        seed = (repository / "database" / "local" / "seed.sql").read_text(encoding="utf-8")
        verify = (repository / "database" / "local" / "verify.py").read_text(encoding="utf-8")
        self.assertIn("חיפה", LOCALITIES)
        self.assertIn("'חיפה'", seed)
        self.assertIn('"cities": ["חיפה"]', verify)
        response = self.client.post(
            "/requests",
            json={"cities": ["חיפה"], "hosting_date": self.future_date,
                  "meals": ["friday_dinner"]},
            headers=dev_headers("guest"),
        )
        self.assertEqual(response.status_code, 201)
        matched = self.client.get("/requests?city=חיפה", headers=dev_headers("host"))
        self.assertEqual(matched.status_code, 200)
        self.assertEqual(matched.json()["count"], 1)

    def test_validation_rejects_past_date_empty_needs_invalid_kashrut_and_extra_fields(self):
        past_date = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        bad_payloads = [
            {"cities": ["תל אביב - יפו"], "hosting_date": past_date, "meals": ["friday_dinner"], "sleeping": False},
            {"cities": ["חיפה"], "hosting_date": self.future_date, "meals": [], "sleeping": False},
            {"cities": ["חיפה"], "hosting_date": self.future_date, "meals": ["seuda_shlishit"], "kashrut_level": "bad"},
            {"cities": ["חיפה"], "hosting_date": self.future_date, "meals": ["friday_dinner"], "extra_field": 1},
        ]
        for bad in bad_payloads:
            res = self.client.post("/requests", json=bad, headers=dev_headers("guest"))
            self.assertEqual(res.status_code, 422)

    def test_only_official_locality_names_are_accepted(self):
        def submit(*cities):
            payload = {"cities": list(cities), "hosting_date": self.future_date, "meals": ["friday_dinner"]}
            return self.client.post("/requests", json=payload, headers=dev_headers("guest"))

        res = submit(" תל אביב - יפו ", "בית שמש")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["request"]["cities"], ["תל אביב - יפו", "בית שמש"])
        for cities in (["תל אביב"], ["עיר שלא קיימת"], ["חיפה", "Haifa"]):
            with self.subTest(cities=cities):
                self.assertEqual(submit(*cities).status_code, 422)

    def test_preview_mode_isolation_blocks_unmocked_supabase_access(self):
        main.app.dependency_overrides.clear()
        with patch("main.create_client") as connect:
            res = self.client.post(
                "/requests",
                json={
                    "cities": ["ירושלים"],
                    "hosting_date": self.future_date,
                    "meals": ["friday_dinner"],
                    "sleeping": False,
                },
                headers=dev_headers("guest"),
            )
            self.assertEqual(res.status_code, 503)
            connect.assert_not_called()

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
            headers=dev_headers("guest"),
        )
        self.assertEqual(res.status_code, 500)
        self.assertEqual(res.json()["detail"], "Database write failed")
        self.assertNotIn("secret-db", res.text)

    def test_ai_draft_bio_fallback_returns_hebrew_draft_without_api_key(self):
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
