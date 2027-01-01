import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path

from testbench.models import CallFailed, ChatAPI, Reply, Stop, hide_ids
from testbench.runner import run
from testbench.suite import Question

QS = [Question(f"q{i}", f"What is {i}+1?", str(i + 1), "number") for i in range(5)]


class Fake:
    def __init__(self, cost=0.0, fail=None): self.calls, self.cost, self.fail = [], cost, fail
    def ask(self, model, system, prompt):
        self.calls.append((model, prompt))
        if self.fail: raise self.fail
        return Reply("Answer: 1", 0.1, 10, 5, self.cost)


class Running(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        self.out = Path(self.dir.name) / "a" / "r.jsonl"

    def go(self, api, **k): return run(api, ["a", "b"], QS, self.out, workers=1, say=lambda s: None, **k)

    def test_every_model_gets_every_question_once(self):
        api = Fake()
        rows = self.go(api)
        self.assertEqual(len(rows), 10)
        self.assertEqual(sum(r["right"] for r in rows), 2)
        self.go(api)
        self.assertEqual(len(api.calls), 10)

    def test_budget_stops_everything(self):
        self.assertEqual(len(self.go(Fake(cost=0.25), budget=1.0)), 4)

    def test_failures_are_recorded_and_tried_again(self):
        self.assertTrue(all("error" in r for r in self.go(Fake(fail=CallFailed("x")))))
        api = Fake(); self.go(api)
        self.assertEqual(len(api.calls), 10)

    def test_stop_ends_one_model(self):
        api = Fake(fail=Stop("no credit"))
        self.assertEqual(self.go(api), [])
        self.assertEqual(len(api.calls), 2)


class API(unittest.TestCase):
    def api(self, *answers):
        left, self.waits = list(answers), []
        def opener(req, timeout):
            self.req = req; a = left.pop(0)
            if isinstance(a, int): raise urllib.error.HTTPError("u", a, "x", {}, io.BytesIO(b'{"user_id":"user_abcDEF123456"}'))
            return io.BytesIO(json.dumps(a).encode())
        return ChatAPI("k", sleep=self.waits.append, opener=opener)

    GOOD = {"choices": [{"message": {"content": "hi"}}], "usage": {"prompt_tokens": 3, "completion_tokens": 2, "cost": 0.01}}

    def test_retries_then_works(self):
        r = self.api(429, 502, self.GOOD).ask("m", "", "p")
        self.assertEqual((r.text, r.tokens_in, r.cost, self.waits), ("hi", 3, 0.01, [5, 10]))

    def test_bad_key_stops_at_once(self):
        with self.assertRaises(Stop): self.api(401).ask("m", "", "p")
        with self.assertRaises(CallFailed): self.api(404).ask("m", "", "p")

    def test_secrets_are_hidden(self):
        self.assertNotIn("abc", hide_ids("sk-or-v1-abcabcabc user_abcDEF123456"))
