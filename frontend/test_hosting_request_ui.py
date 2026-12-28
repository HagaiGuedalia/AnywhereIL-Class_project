import pathlib
import unittest

FRONTEND_DIR = pathlib.Path(__file__).resolve().parent


class HostingRequestUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = (FRONTEND_DIR / "hosting-request.js").read_text(encoding="utf-8")
        cls.html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
        cls.layout_js = (FRONTEND_DIR / "layout.js").read_text(encoding="utf-8")
        cls.css = (FRONTEND_DIR / "styles.css").read_text(encoding="utf-8")

    def test_form_includes_city_date_meals_sleeping_and_ai_helper(self):
        # #194 Submit hosting request + AI writing helper
        self.assertIn('id="hosting-request-form"', self.js)
        self.assertIn('id="req-city"', self.js)
        self.assertIn('getElementById("selected-hosting-date")', self.js)
        self.assertIn('id="btn-ai-draft-bio"', self.js)
        self.assertIn("/ai/draft-bio", self.js)
        self.assertIn("/requests", self.js)

        # #195 Meals and sleeping needs + host preview card
        for meal in ("friday_dinner", "shabbat_lunch", "seudah_shlishit"):
            self.assertIn(meal, self.js)
        self.assertIn('id="req-needs-sleeping"', self.js)
        self.assertIn("renderHostPreviewCard", self.js)
        self.assertIn("כך הבקשה תיראה למשפחה המארחת", self.js)

    def test_wired_into_index_layout_css_and_dockerfile(self):
        self.assertIn('src="./hosting-request.js"', self.html)
        self.assertIn("AII_HOSTING_REQUEST.renderHostingRequestPage", self.layout_js)
        self.assertIn("AII_HOSTING_REQUEST.mountHostingRequestPage", self.layout_js)
        self.assertIn(".choice-chip", self.css)
        self.assertIn(".host-preview-card", self.css)

        dockerfile = (FRONTEND_DIR / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn(
            "COPY hosting-request.js /usr/share/nginx/html/hosting-request.js",
            dockerfile,
        )


if __name__ == "__main__":
    unittest.main()
