"""The optional Claude step, with a stand-in for the Anthropic client. No network, no key."""

import json
import logging
import os
import unittest
from types import SimpleNamespace
from unittest import mock

from backend import ai, catalog
from tests.test_web import call

STATES = catalog.load()["states"]


def reply(answer, stop_reason="end_turn"):
    return SimpleNamespace(stop_reason=stop_reason, content=[
        SimpleNamespace(type="thinking", thinking=""),
        SimpleNamespace(type="text", text=json.dumps(answer)),
    ])


EMPTY = dict.fromkeys(["occupation", "state", "land_acres", "age", "pays_tax", "bpl"])


class FakeClient:
    def __init__(self, result):
        self.requests = []
        self.result = result
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.requests.append(request)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key-not-real"})
class Claude(unittest.TestCase):
    def setUp(self):
        ai._recent.clear()
        logging.disable(logging.WARNING)
        self.addCleanup(logging.disable, logging.NOTSET)

    def use(self, result):
        client = FakeClient(result)
        patcher = mock.patch.object(ai, "_client", client)
        patcher.start()
        self.addCleanup(patcher.stop)
        return client

    def test_answer_is_checked_and_translated(self):
        client = self.use(reply({**EMPTY, "occupation": "artisan", "state": "Telangana", "age": 200}))
        self.assertEqual(ai.understand("I make pots near Karimnagar", STATES), {"occupation": "artisan", "state": "TS"})
        request = client.requests[0]
        self.assertEqual(request["model"], "claude-opus-5-6")
        self.assertEqual(request["fallbacks"], "default")
        self.assertEqual(request["output_config"]["format"]["type"], "json_schema")

    def test_long_numbers_never_leave_the_server(self):
        client = self.use(reply(EMPTY))
        ai.understand("my aadhaar is 1234 5678 9012 and phone 9876543210, age 45", STATES)
        sent = client.requests[0]["messages"][0]["content"]
        for part in ["1234", "9012", "9876543210"]:
            self.assertNotIn(part, sent)
        self.assertIn("45", sent)

    def test_failures_fall_back_to_patterns(self):
        for result in [reply(EMPTY, "refusal"), reply(EMPTY, "max_tokens"), TimeoutError()]:
            with self.subTest(result=result):
                self.use(result)
                self.assertIsNone(ai.understand("I am a farmer", STATES))
                status, _, data = call("POST", "/api/ask", {"text": "I am a farmer"})
                self.assertEqual((status, data["understood_by"], data["profile"]), (200, "rules", {"occupation": "farmer"}))

    def test_app_still_answers_when_the_claude_call_raises(self):
        """Whatever the Claude call throws, the person gets the same answer as with no key."""
        said = {"text": "I am a 35 year old farmer in Telangana with 2 acres"}
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}):
            _, _, without_claude = call("POST", "/api/ask", said)
        # A rejected setting, an SDK that does not know a parameter, a network fault.
        for error in [RuntimeError("400 from the API"), TypeError("unexpected keyword argument"), ConnectionError()]:
            with self.subTest(error=type(error).__name__):
                client = self.use(error)
                status, _, data = call("POST", "/api/ask", said)
                self.assertEqual(len(client.requests), 1)  # it was asked, and it failed
                self.assertEqual((status, data), (200, without_claude))
        self.assertEqual(data["profile"], {"occupation": "farmer", "state": "TS", "land_acres": 2, "age": 35})
        status = {result["id"]: result["status"] for result in data["results"]}
        self.assertEqual((status["rythu-bharosa"], data["question"]), ("check", "land_owned"))

    def test_api_uses_the_answer(self):
        self.use(reply({**EMPTY, "occupation": "farmer", "land_acres": 4}))
        _, _, data = call("POST", "/api/ask", {"text": "we grow paddy on four acres of our own"})
        self.assertEqual(data["understood_by"], "claude")
        self.assertEqual(data["profile"], {"occupation": "farmer", "land_acres": 4})

    def test_short_answers_already_understood_are_not_sent(self):
        client = self.use(reply(EMPTY))
        _, _, data = call("POST", "/api/ask", {"text": "no", "pending": "pays_tax"})
        self.assertEqual((data["understood_by"], client.requests), ("rules", []))

    def test_calls_are_limited(self):
        client = self.use(reply(EMPTY))
        for _ in range(ai.CALLS_PER_MINUTE + 5):
            ai.understand("hello", STATES)
        self.assertEqual(len(client.requests), ai.CALLS_PER_MINUTE)


if __name__ == "__main__":
    unittest.main()
