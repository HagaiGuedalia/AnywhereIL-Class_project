import json
import pathlib
import re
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

    def test_home_explains_service_and_has_role_aware_ctas(self):
        self.assertIn("ללא מטרות רווח", self.home_js)
        self.assertIn("איך השירות עובד?", self.home_js)
        self.assertIn("למי הפלטפורמה מיועדת?", self.home_js)

        # Visitor sees guest & host CTAs
        self.assertIn("אני מחפש/ת אירוח", self.home_js)
        self.assertIn("אנחנו רוצים לארח", self.home_js)

        # Verify every role CTA block only links to routes permitted for that role
        routes = self.config["routes"]
        for role in ("visitor", "applicant", "guest", "host", "admin"):
            match = re.search(rf"{role}:\s*\[(.*?)\]", self.home_js, re.S)
            self.assertIsNotNone(match, f"Missing CTA config for role {role}")
            cta_routes = re.findall(r'route:\s*"([^"]+)"', match.group(1))
            self.assertGreaterEqual(len(cta_routes), 2)
            for route_key in cta_routes:
                self.assertIn(
                    role,
                    routes[route_key]["roles"],
                    f"Role {role} CTA points to unauthorized route {route_key}",
                )

    def test_ab256_count_button_preserved_in_home(self):
        self.assertIn('id="countButton"', self.home_js)
        self.assertIn('id="countResult"', self.home_js)

    def test_terms_of_use_page_is_available_and_linked(self):
        self.assertIn("terms", self.config["routes"])
        self.assertIn('href="#terms"', self.home_js)
        self.assertIn('href="#terms"', self.html)
        self.assertIn("renderTermsPage", self.home_js)
        self.assertIn("תנאי שימוש ומדיניות פרטיות", self.home_js)
        self.assertIn("שמירה על פרטיות ומידע אישי", self.home_js)
        self.assertIn("AII_HOME.renderTermsPage", self.layout_js)

    def test_lightweight_assets_support_fast_under_3s_load(self):
        self.assertNotIn("https://", self.html)
        self.assertNotIn("http://", self.html)

        total_bytes = sum(
            (FRONTEND_DIR / name).stat().st_size
            for name in ("index.html", "styles.css", "layout.js", "home.js", "navigation.json")
        )
        self.assertLess(total_bytes, 100_000)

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
