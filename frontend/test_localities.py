import json
import pathlib
import re
import unittest

FRONTEND_DIR = pathlib.Path(__file__).resolve().parent
BACKEND_LIST = FRONTEND_DIR.parent / "backend" / "localities.py"


def names_in(path):
    text = path.read_text(encoding="utf-8")
    return [json.loads(line) for line in re.findall(r'^    (".*"),?$', text, re.MULTILINE)]


class LocalityListTests(unittest.TestCase):
    def test_the_list_is_complete_and_has_no_repeats(self):
        names = names_in(FRONTEND_DIR / "localities.js")
        self.assertGreater(len(names), 1000)
        self.assertEqual(len(names), len(set(names)))
        for name in ("ירושלים", "תל אביב - יפו", "בית שמש", "אלון שבות"):
            self.assertIn(name, names)

    def test_the_site_and_the_server_have_the_same_list(self):
        self.assertEqual(names_in(FRONTEND_DIR / "localities.js"), names_in(BACKEND_LIST))

    def test_the_request_form_uses_the_shared_list(self):
        html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
        dockerfile = (FRONTEND_DIR / "Dockerfile").read_text(encoding="utf-8")
        order = [html.index(f'src="./{name}"') for name in ("localities.js", "locality-picker.js", "hosting-request.js")]
        self.assertEqual(order, sorted(order))
        for name in ("localities.js", "locality-picker.js"):
            self.assertIn(f"COPY {name} /usr/share/nginx/html/{name}", dockerfile)
        self.assertNotIn("ISRAEL_CITIES", (FRONTEND_DIR / "hosting-request.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
