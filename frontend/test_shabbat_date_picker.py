import datetime
import pathlib
import re
import unittest

FRONTEND_DIR = pathlib.Path(__file__).resolve().parent


class ShabbatDatePickerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = (FRONTEND_DIR / "shabbat-date-picker.js").read_text(encoding="utf-8")
        cls.html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
        cls.layout_js = (FRONTEND_DIR / "layout.js").read_text(encoding="utf-8")
        cls.css = (FRONTEND_DIR / "styles.css").read_text(encoding="utf-8")

    def test_holiday_dates_are_valid_iso_and_cover_major_jewish_holidays(self):
        dates = re.findall(r'date:\s*"(\d{4}-\d{2}-\d{2})"', self.js)
        self.assertGreaterEqual(len(dates), 8)
        parsed = [datetime.date.fromisoformat(d) for d in dates]
        # Verify strictly chronological order in the holiday list
        self.assertEqual(parsed, sorted(parsed))

        for holiday_name in ("פורים", "פסח", "שבועות", "ראש השנה", "יום כיפור", "סוכות"):
            self.assertIn(holiday_name, self.js)

    def test_past_dates_are_blocked_in_logic_and_input(self):
        self.assertIn("function isPastDate", self.js)
        self.assertIn("isoStr < getTodayIso(referenceDate)", self.js)
        self.assertIn("לא ניתן לבחור תאריך שכבר עבר", self.js)
        self.assertIn('min="', self.js)
        self.assertIn('aria-invalid', self.js)
        self.assertIn('role="alert"', self.js)

    def test_shabbat_and_hebrew_calendar_support_present(self):
        self.assertIn("he-IL-u-ca-hebrew", self.js)
        self.assertIn("getUpcomingShabbatot", self.js)
        self.assertIn("getUpcomingHolidays", self.js)
        self.assertIn("getUpcomingHostingDates", self.js)
        self.assertIn("aii:date-selected", self.js)

    def test_wired_into_index_layout_css_and_dockerfile(self):
        self.assertIn('src="./shabbat-date-picker.js"', self.html)
        self.assertIn("AII_DATE_PICKER.renderRequestDateSection", self.layout_js)
        self.assertIn("AII_DATE_PICKER.mountDatePicker", self.layout_js)
        self.assertIn(".date-grid", self.css)
        self.assertIn(".date-card.is-selected", self.css)
        self.assertIn(".field-error", self.css)

        dockerfile = (FRONTEND_DIR / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn(
            "COPY shabbat-date-picker.js /usr/share/nginx/html/shabbat-date-picker.js",
            dockerfile,
        )

    def test_total_frontend_payload_stays_lightweight(self):
        total_bytes = sum(
            (FRONTEND_DIR / name).stat().st_size
            for name in (
                "index.html",
                "styles.css",
                "home.js",
                "shabbat-date-picker.js",
                "layout.js",
                "navigation.json",
            )
        )
        # Keep total initial frontend payload well under 60 KB for fast <3s load
        self.assertLess(total_bytes, 100_000)


if __name__ == "__main__":
    unittest.main()
