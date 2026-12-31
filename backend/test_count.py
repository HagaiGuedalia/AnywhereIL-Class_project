import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from auth import USERS, get_current_user
from main import app


class CountTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        app.dependency_overrides[get_current_user] = lambda: USERS["dev_admin"]
        self.addCleanup(app.dependency_overrides.clear)
        self.db = self.enterContext(patch("main.get_supabase")).return_value
        self.query = self.db.table.return_value.select.return_value

    def test_total_including_empty_and_above_page_size(self):
        for total in (0, 1, 25):
            with self.subTest(total=total):
                self.query.execute.return_value.count = total
                response = self.client.get("/checks/count")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {"count": total})
                self.db.table.assert_called_with("infra_checks")
                self.db.table.return_value.select.assert_called_with("id", count="exact", head=True)

    def test_missing_count_is_not_zero(self):
        self.query.execute.return_value.count = None
        self.assertEqual(self.client.get("/checks/count").status_code, 500)

    def test_error_does_not_expose_database_details(self):
        self.query.execute.side_effect = RuntimeError("private details")
        response = self.client.get("/checks/count")
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private details", response.text)
