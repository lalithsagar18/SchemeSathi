"""The API and the file serving, called the way a web server calls them."""

import io
import json
import os
import unittest
from unittest import mock
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

from backend.web import MAX_BODY, app


def call(method, path, body=None):
    raw = body if isinstance(body, bytes) else b"" if body is None else json.dumps(body).encode("utf-8")
    environ = {}
    setup_testing_defaults(environ)
    environ.update({
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": "",
        "CONTENT_LENGTH": str(len(raw)),
        "CONTENT_TYPE": "application/json",
        "wsgi.input": io.BytesIO(raw),
    })
    seen = {}

    def start_response(status, headers, exc_info=None):
        seen.update(status=int(status.split()[0]), headers=dict(headers))

    result = validator(app)(environ, start_response)
    data = b"".join(result)
    result.close()
    if seen["headers"]["Content-Type"] == "application/json" and data:
        data = json.loads(data)
    return seen["status"], seen["headers"], data


@mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""})
class Api(unittest.TestCase):
    def test_health(self):
        status, _, data = call("GET", "/api/health")
        self.assertEqual((status, data["ok"], data["understanding"]), (200, True, "rules"))

    def test_schemes(self):
        status, headers, data = call("GET", "/api/schemes")
        self.assertEqual(status, 200)
        self.assertEqual(len(data["schemes"]), 43)
        self.assertEqual(set(data), {"checked_on", "documents", "states", "schemes"})
        self.assertFalse([state["id"] for state in data["states"] if "cities" in state])
        self.assertEqual(headers["Cache-Control"], "public, max-age=300")

    def test_ask_then_match(self):
        status, _, first = call("POST", "/api/ask", {"text": "I am a farmer", "profile": {}, "pending": None, "skipped": []})
        self.assertEqual(status, 200)
        self.assertEqual(first["profile"], {"occupation": "farmer"})
        self.assertEqual((first["question"], first["understood_by"]), ("state", "rules"))

        _, _, second = call("POST", "/api/ask", {"text": "Telangana", "profile": first["profile"], "pending": "state"})
        self.assertEqual(second["profile"], {"occupation": "farmer", "state": "TS"})

        # Acres alone do not say whose land it is, so that is asked next.
        _, headers, third = call("POST", "/api/match", {"profile": {**second["profile"], "land_acres": 2}, "skipped": []})
        self.assertEqual(third["question"], "land_owned")
        owned = {**second["profile"], "land_acres": 2, "land_owned": True}
        self.assertEqual(call("POST", "/api/match", {"profile": owned, "skipped": []})[2]["question"], "age")
        self.assertEqual(headers["Cache-Control"], "no-store")

    def test_an_answer_to_a_new_question(self):
        status, _, data = call("POST", "/api/ask", {"text": "woman", "profile": {"state": "TS"}, "pending": "gender"})
        self.assertEqual((status, data["profile"]), (200, {"state": "TS", "gender": "woman"}))
        self.assertEqual({r["id"]: r["status"] for r in data["results"]}["ts-free-bus"], "eligible")

    def test_requests_that_are_refused(self):
        refused = [
            ("POST", "/api/ask", b"not json", 400),
            ("POST", "/api/ask", b"[1]", 400),
            ("POST", "/api/ask", b"[" * 5000, 400),
            ("POST", "/api/ask", {"text": ""}, 400),
            ("POST", "/api/ask", {"text": "x" * 1001}, 400),
            ("POST", "/api/ask", {"text": "hi", "pending": "salary"}, 400),
            ("POST", "/api/match", {"profile": {"age": "old"}}, 400),
            ("POST", "/api/match", {"profile": [1]}, 400),
            ("POST", "/api/match", {"profile": {"gender": "queen"}}, 400),
            ("POST", "/api/match", {"profile": {}, "skipped": "age"}, 400),
            ("POST", "/api/match", b" " * (MAX_BODY + 1), 413),
            ("GET", "/api/ask", None, 405),
            ("POST", "/api/health", {}, 405),
            ("GET", "/api/nothing", None, 404),
        ]
        for method, path, body, expected in refused:
            with self.subTest(method=method, path=path, body=str(body)[:40]):
                status, _, data = call(method, path, body)
                self.assertEqual(status, expected)
                self.assertIn("error", data)


class Files(unittest.TestCase):
    def test_frontend_is_served(self):
        for path, kind in [("/", "text/html"), ("/css/styles.css", "text/css"), ("/js/app.js", "text/javascript")]:
            with self.subTest(path=path):
                status, headers, data = call("GET", path)
                self.assertEqual(status, 200)
                self.assertTrue(headers["Content-Type"].startswith(kind))
                self.assertTrue(data)

    def test_head_has_no_body(self):
        status, headers, data = call("HEAD", "/")
        self.assertEqual((status, data), (200, b""))
        self.assertGreater(int(headers["Content-Length"]), 0)

    def test_nothing_outside_the_frontend(self):
        for path in ["/../run.py", "/..\\run.py", "/js/../../backend/web.py", "/backend/catalog.json",
                     "/C:/Windows/win.ini", "/css", "/missing.html", "/\x00"]:
            with self.subTest(path=path):
                self.assertEqual(call("GET", path)[0], 404)


if __name__ == "__main__":
    unittest.main()
