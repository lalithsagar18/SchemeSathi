"""The website's security header, and that the pages keep to it."""

import json
import re
import unittest
from pathlib import Path

from tests.test_web import call

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
PAGES = {page.name: page.read_text(encoding="utf-8") for page in FRONTEND.glob("*.html")}
HTML = PAGES["index.html"]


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

    def test_pages_have_nothing_inline(self):
        for name, html in PAGES.items():
            with self.subTest(page=name):
                self.assertNotRegex(html, r"<script(?![^>]*\ssrc=)")
                self.assertNotRegex(html, r"<style[\s>]")
                self.assertNotRegex(html, r"\sstyle\s*=")
                self.assertNotRegex(html, r"\son\w+\s*=")  # onclick="..." and the like

    def test_scripts_do_not_write_style_attributes(self):
        for script in (FRONTEND / "js").glob("*.js"):
            with self.subTest(script=script.name):
                code = script.read_text(encoding="utf-8")
                self.assertNotRegex(code, r"setAttribute\(\s*'style'|\bstyle:\s*[`'\"]|<style[\s>]|\sstyle=")

    def test_the_privacy_page_is_linked_and_served(self):
        # Google's sign-in settings point at this address.
        self.assertIn('href="privacy.html"', HTML)
        self.assertEqual(call("GET", "/privacy.html")[0], 200)

    def test_everything_the_page_loads_is_in_the_site(self):
        loaded = re.findall(r'<(?:script|link|img)\b(?![^>]*rel="canonical")[^>]*?(?:src|href)="([^"]+)"',
                            "".join(PAGES.values()))
        for css in (FRONTEND / "css").glob("*.css"):
            loaded += [f"css/{url}" for url in re.findall(r'url\("?([^")]+)"?\)', css.read_text(encoding="utf-8"))
                       if not url.startswith("#")]
        self.assertGreater(len(loaded), 8)
        for name in loaded:
            with self.subTest(name=name):
                self.assertNotRegex(name, r"^(https?:)?//")
                self.assertTrue((FRONTEND / name.lstrip("/")).resolve().is_file())

    def test_the_offline_copy_has_every_file_the_page_needs(self):
        code = (FRONTEND / "sw.js").read_text(encoding="utf-8")
        files = re.findall(r"'([^']+)'", re.search(r"const FILES = \[(.*?)\];", code, re.S).group(1))
        for name in files:
            with self.subTest(name=name):
                self.assertEqual(call("GET", "/" + name.removeprefix("./"))[0], 200)
        for name in re.findall(r'<(?:script|link)\b[^>]*?(?:src|href)="([^"]+\.(?:js|css))"', HTML):
            self.assertIn(name, files)

    def test_an_unknown_address_gets_the_site_s_own_page(self):
        status, headers, data = call("GET", "/schemes/old-link")
        self.assertEqual((status, headers["Content-Type"]), (404, "text/html; charset=utf-8"))
        self.assertIn(b"Go to home", data)

    def test_sharing_and_install_files(self):
        for path, kind in [("/manifest.webmanifest", "application/manifest+json"), ("/sitemap.xml", "application/xml"),
                           ("/robots.txt", "text/plain"), ("/preview.png", "image/png")]:
            with self.subTest(path=path):
                status, headers, _ = call("GET", path)
                self.assertEqual(status, 200)
                self.assertTrue(headers["Content-Type"].startswith(kind))
        manifest = json.loads((FRONTEND / "manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual((manifest["name"], manifest["theme_color"], manifest["display"]),
                         ("SchemeSathi", "#11163f", "standalone"))
        for icon in manifest["icons"]:
            self.assertTrue((FRONTEND / icon["src"].lstrip("/")).is_file(), icon["src"])


if __name__ == "__main__":
    unittest.main()
