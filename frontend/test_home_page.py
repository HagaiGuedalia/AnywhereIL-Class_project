import json
import pathlib
import unittest

FRONTEND_DIR = pathlib.Path(__file__).resolve().parent


class HomePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
        cls.css = (FRONTEND_DIR / "styles.css").read_text(encoding="utf-8")
        cls.home_js = (FRONTEND_DIR / "home.js").read_text(encoding="utf-8")
        cls.layout_js = (FRONTEND_DIR / "layout.js").read_text(encoding="utf-8")
        cls.config = json.loads(
            (FRONTEND_DIR / "navigation.json").read_text(encoding="utf-8")
        )

    def test_home_explains_service_and_has_guest_and_host_ctas(self):
        # Explains the service (non-profit Shabbat/holiday hosting for students/Olim/lone soldiers)
        self.assertIn("ללא מטרות רווח", self.home_js)
        self.assertIn("איך השירות עובד?", self.home_js)
        self.assertIn("למי הפלטפורמה מיועדת?", self.home_js)

        # Leads to requesting or offering hosting
        self.assertIn('href="#request"', self.home_js)
        self.assertIn("אני מחפש/ת אירוח", self.home_js)
        self.assertIn('href="#host-apply"', self.home_js)
        self.assertIn("אנחנו רוצים לארח", self.home_js)

    def test_terms_of_use_page_is_available_and_linked(self):
        self.assertIn("terms", self.config["routes"])
        self.assertIn('href="#terms"', self.home_js)
        self.assertIn('href="#terms"', self.html)
        self.assertIn("renderTermsPage", self.home_js)
        self.assertIn("תנאי שימוש ומדיניות פרטיות", self.home_js)
        self.assertIn("שמירה על פרטיות ומידע אישי", self.home_js)
        self.assertIn("AII_HOME.renderTermsPage", self.layout_js)

    def test_lightweight_assets_support_fast_under_3s_load(self):
        # No blocking external CDN scripts or stylesheets
        self.assertNotIn("https://", self.html)
        self.assertNotIn("http://", self.html)

        total_bytes = sum(
            (FRONTEND_DIR / name).stat().st_size
            for name in ("index.html", "styles.css", "layout.js", "home.js", "navigation.json")
        )
        # Keep total initial frontend payload well under 50 KB for <3s load on 4G
        self.assertLess(total_bytes, 50_000)

    def test_responsive_mobile_and_desktop_styles_present(self):
        self.assertIn(".steps-grid", self.css)
        self.assertIn(".trust-banner", self.css)
        self.assertIn("@media (max-width: 860px)", self.css)
        self.assertIn("@media (max-width: 480px)", self.css)

    def test_dockerfile_serves_home_js(self):
        dockerfile = (FRONTEND_DIR / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("COPY home.js /usr/share/nginx/html/home.js", dockerfile)


if __name__ == "__main__":
    unittest.main()
