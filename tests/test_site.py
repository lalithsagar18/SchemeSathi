"""The website's security header, and that the pages keep to it."""

import json
import re
import unittest
from pathlib import Path

from tests.test_web import call

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
HTML = (FRONTEND / "index.html").read_text(encoding="utf-8")


def policy():
    rules = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))["headers"]
    headers = {h["key"]: h["value"] for rule in rules if rule["source"] == "/(.*)" for h in rule["headers"]}
    return headers["Content-Security-Policy"]


class SecurityHeader(unittest.TestCase):
    def test_policy_allows_only_this_site(self):
        directives = dict(part.strip().split(" ", 1) for part in policy().split(";") if part.strip())
        self.assertEqual(directives["default-src"], "'self'")
        self.assertNotIn("unsafe", policy())
        self.assertNotRegex(policy(), r"https?:")

    def test_a_local_run_sends_the_same_header_as_the_live_site(self):
        for path in ("/", "/js/app.js", "/api/health", "/api/nothing"):
            with self.subTest(path=path):
                self.assertEqual(call("GET", path)[1]["Content-Security-Policy"], policy())

    def test_page_has_nothing_inline(self):
        self.assertNotRegex(HTML, r"<script(?![^>]*\ssrc=)")
        self.assertNotRegex(HTML, r"<style[\s>]")
        self.assertNotRegex(HTML, r"\sstyle\s*=")
        self.assertNotRegex(HTML, r"\son\w+\s*=")  # onclick="..." and the like

    def test_scripts_do_not_write_style_attributes(self):
        for script in (FRONTEND / "js").glob("*.js"):
            with self.subTest(script=script.name):
                code = script.read_text(encoding="utf-8")
                self.assertNotRegex(code, r"setAttribute\(\s*'style'|\bstyle:\s*[`'\"]|<style[\s>]|\sstyle=")

    def test_everything_the_page_loads_is_in_the_site(self):
        loaded = re.findall(r'<(?:script|link|img)\b[^>]*?(?:src|href)="([^"]+)"', HTML)
        for css in (FRONTEND / "css").glob("*.css"):
            loaded += [f"css/{url}" for url in re.findall(r'url\("?([^")]+)"?\)', css.read_text(encoding="utf-8"))
                       if not url.startswith("#")]
        self.assertGreater(len(loaded), 8)
        for name in loaded:
            with self.subTest(name=name):
                self.assertNotRegex(name, r"^(https?:)?//")
                self.assertTrue((FRONTEND / name).resolve().is_file())


if __name__ == "__main__":
    unittest.main()
