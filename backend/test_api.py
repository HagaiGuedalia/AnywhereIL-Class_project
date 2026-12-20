"""HTTP contracts for existing infrastructure endpoints; no cloud access."""
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from main import app, get_supabase as ORIGINAL_GET_SUPABASE


class InfrastructureApiTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(app))
        self.get_db = self.enterContext(patch("main.get_supabase"))
        self.db = self.get_db.return_value

    def test_health_does_not_need_database(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.get_db.assert_not_called()

    def test_list_returns_latest_twenty(self):
        query = self.db.table.return_value.select.return_value
        query.order.return_value.limit.return_value.execute.return_value.data = [
            {"id": 25, "member_name": "test", "note": "fixture"}
        ]
        response = self.client.get("/checks")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["rows"][0]["id"], 25)
        self.db.table.assert_called_once_with("infra_checks")
        self.db.table.return_value.select.assert_called_once_with("*")
        query.order.assert_called_once_with("id", desc=True)
        query.order.return_value.limit.assert_called_once_with(20)

    def test_empty_list_is_success(self):
        self.db.table.return_value.select.return_value.order.return_value.limit.return_value.execute.return_value.data = []
        response = self.client.get("/checks")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"rows": []})

    def test_write_preserves_payload(self):
        payload = {"member_name": "test", "note": "fixture"}
        self.db.table.return_value.insert.return_value.execute.return_value.data = [
            {"id": 1, **payload}
        ]
        response = self.client.post("/checks", json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["inserted"], [{"id": 1, **payload}])
        self.db.table.assert_called_once_with("infra_checks")
        self.db.table.return_value.insert.assert_called_once_with(payload)

    def test_write_uses_default_note(self):
        self.db.table.return_value.insert.return_value.execute.return_value.data = []
        response = self.client.post("/checks", json={"member_name": "test"})
        self.assertEqual(response.status_code, 200)
        self.db.table.return_value.insert.assert_called_once_with(
            {"member_name": "test", "note": "Stage C1 check"}
        )

    def test_invalid_input_never_reaches_database(self):
        for payload in ({}, {"member_name": None}, {"member_name": ["test"]}):
            with self.subTest(payload=payload):
                response = self.client.post("/checks", json=payload)
                self.assertEqual(response.status_code, 422)
        self.get_db.assert_not_called()

    def test_read_error_is_sanitized(self):
        query = self.db.table.return_value.select.return_value
        query.order.return_value.limit.return_value.execute.side_effect = RuntimeError(
            "private database diagnostic"
        )
        response = self.client.get("/checks")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"detail": "Database read failed"})

    def test_write_error_is_sanitized(self):
        self.db.table.return_value.insert.return_value.execute.side_effect = RuntimeError(
            "private database diagnostic"
        )
        response = self.client.post("/checks", json={"member_name": "test"})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"detail": "Database write failed"})

    def test_missing_settings_fail_without_constructing_client(self):
        # Exercise the real configuration guard instead of the database mock.
        self.get_db.side_effect = ORIGINAL_GET_SUPABASE
        with patch("main.SUPABASE_URL", None), patch("main.SUPABASE_KEY", None), patch(
            "main.create_client"
        ) as create_client:
            for route in ("/checks", "/checks/count"):
                with self.subTest(route=route):
                    self.assertEqual(self.client.get(route).status_code, 500)
            self.assertEqual(
                self.client.post("/checks", json={"member_name": "test"}).status_code,
                500,
            )
            create_client.assert_not_called()

    def test_cors_allows_local_frontend(self):
        response = self.client.options(
            "/checks/count",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["access-control-allow-origin"], "http://localhost:3000"
        )
        self.get_db.assert_not_called()

    def test_cors_rejects_unapproved_origin(self):
        response = self.client.options(
            "/checks/count",
            headers={
                "Origin": "https://unapproved.example",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("access-control-allow-origin", response.headers)
        self.get_db.assert_not_called()
