from datetime import date
import unittest
from calendar_service import upcoming_dates, is_hosting_date


class CalendarTests(unittest.TestCase):
    def test_future_dates_include_israel_shavuot(self):
        # 6 Sivan 5787: Israel has one Shavuot festival day.
        rows = upcoming_dates(date(2027,6,1),30)
        holidays = [row for row in rows if row["type"]=="holiday"]
        self.assertTrue(any("שבועות" in row["label"] for row in holidays))
        self.assertTrue(all(row["date"] >= "2027-06-01" for row in rows))
        self.assertTrue(all(is_hosting_date(date.fromisoformat(row["date"])) for row in rows))

    def test_weekdays_are_not_implicitly_hosting_dates(self):
        self.assertTrue(is_hosting_date(date(2026,12,25)))
        self.assertTrue(is_hosting_date(date(2026,12,26)))
        self.assertFalse(is_hosting_date(date(2026,12,21)))
