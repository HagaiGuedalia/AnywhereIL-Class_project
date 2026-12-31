import json
import pathlib
import unittest

FRONTEND_DIR = pathlib.Path(__file__).resolve().parent


class LayoutNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
        cls.css = (FRONTEND_DIR / "styles.css").read_text(encoding="utf-8")
        cls.js = (FRONTEND_DIR / "layout.js").read_text(encoding="utf-8")
        cls.config = json.loads(
            (FRONTEND_DIR / "navigation.json").read_text(encoding="utf-8")
        )

    def test_html_is_rtl_hebrew_with_semantic_landmarks(self):
        self.assertIn('lang="he"', self.html)
        self.assertIn('dir="rtl"', self.html)
        for tag in ("<header", "<nav", "<main", "<footer"):
            self.assertIn(tag, self.html)
        self.assertIn('class="skip-link"', self.html)

    def test_mobile_menu_toggle_attributes_present(self):
        self.assertIn('id="mobile-menu-toggle"', self.html)
        self.assertIn('aria-expanded="false"', self.html)
        self.assertIn('aria-controls="mobile-nav"', self.html)
        self.assertIn("@media (max-width: 860px)", self.css)
        self.assertIn("overflow-x: clip", self.css)

    def test_roles_defined_and_scoped_appropriately(self):
        roles = self.config["roles"]
        self.assertEqual(set(roles.keys()), {"visitor", "applicant", "guest", "host", "admin"})

        applicant_routes = {item["route"] for item in roles["applicant"]["nav"]}
        visitor_routes = {item["route"] for item in roles["visitor"]["nav"]}
        guest_routes = {item["route"] for item in roles["guest"]["nav"]}
        host_routes = {item["route"] for item in roles["host"]["nav"]}
        admin_routes = {item["route"] for item in roles["admin"]["nav"]}

        for non_admin in (visitor_routes, applicant_routes, guest_routes, host_routes):
            self.assertFalse(any(r.startswith("admin-") for r in non_admin))

        self.assertIn("host-apply", applicant_routes)
        self.assertNotIn("request", applicant_routes)
        self.assertIn("request", guest_routes)
        self.assertIn("my-requests", guest_routes)
        self.assertIn("host-matches", host_routes)
        self.assertIn("host-schedule", host_routes)
        self.assertIn("admin-requests", admin_routes)
        self.assertIn("admin-hosts", admin_routes)

    def test_role_switcher_offers_every_role_with_its_identity(self):
        for role in self.config["roles"]:
            self.assertIn(f'<option value="{role}">', self.html)
            if role != "visitor":
                self.assertIn(f'{role}: "dev_{role}"', self.js)

    def test_all_nav_items_valid_and_reachable_within_three_clicks(self):
        routes = self.config["routes"]
        for role_name, role_data in self.config["roles"].items():
            for item in role_data["nav"]:
                route_key = item["route"]
                self.assertIn(route_key, routes, f"Unknown route {route_key}")
                self.assertIn(
                    role_name,
                    routes[route_key]["roles"],
                    f"Route {route_key} listed for {role_name} without permission",
                )
                self.assertLessEqual(item["clicksDesktop"], 3)
                self.assertLessEqual(item["clicksMobile"], 3)

    def test_every_main_route_reachable_from_some_role_within_three_clicks(self):
        reachable = set()
        for role_data in self.config["roles"].values():
            for item in role_data["nav"]:
                if item["clicksDesktop"] <= 3 and item["clicksMobile"] <= 3:
                    reachable.add(item["route"])
        self.assertEqual(set(self.config["routes"].keys()), reachable)

    def test_skip_link_scroll_top_auth_setter_and_count_button_preserved(self):
        # Skip link does not trigger route navigation to home
        self.assertIn('next === "main-content"', self.js)
        self.assertIn("focusMainContent", self.js)
        # Scroll resets to top on route transitions
        self.assertIn("window.scrollTo({ top: 0", self.js)
        # Role switcher updates window.AII_AUTH per SPRINT_PLAN.md
        self.assertIn("window.AII_AUTH = buildAuthState(role)", self.js)
        self.assertIn("X-Dev-Role", self.js)
        # AB#256 count button preserved
        self.assertIn('id="countButton"', self.js)
        self.assertIn('id="countResult"', self.js)
        self.assertIn("/checks/count", self.js)

    def test_google_auth_uses_public_runtime_config_and_is_loaded_before_layout(self):
        auth_script = self.html.index('src="./auth.js"')
        layout_script = self.html.index('src="./layout.js"')
        self.assertLess(auth_script, layout_script)
        self.assertIn('id="auth-action"', self.html)
        self.assertIn('id="auth-user"', self.html)
        self.assertIn('id="auth-status"', self.html)

        compose = (FRONTEND_DIR.parent / "docker-compose.yml").read_text(encoding="utf-8")
        frontend_config = compose.split("  frontend:", 1)[1]
        self.assertIn("SUPABASE_ANON_KEY: ${SUPABASE_ANON_KEY:-}", frontend_config)
        self.assertNotIn("SUPABASE_KEY:", frontend_config)

        dockerfile = (FRONTEND_DIR / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("COPY auth.js /usr/share/nginx/html/auth.js", dockerfile)
        self.assertIn("COPY 20-supabase-config.sh /docker-entrypoint.d/", dockerfile)
        self.assertIn("RUN chmod +x /docker-entrypoint.d/20-supabase-config.sh", dockerfile)
        self.assertIn(
            "dist/umd/supabase.js /usr/share/nginx/html/supabase-client.js",
            dockerfile,
        )

    def test_dockerfile_does_not_copy_itself(self):
        dockerfile = (FRONTEND_DIR / "Dockerfile").read_text(encoding="utf-8")
        self.assertNotIn("COPY . ", dockerfile)
        for asset in ("index.html", "styles.css", "layout.js", "navigation.json"):
            self.assertIn(asset, dockerfile)


if __name__ == "__main__":
    unittest.main()
