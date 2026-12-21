"""A2/A3 adapter + safety tests using a loopback mock. Run: python -m unittest test_adapters."""
import os
import unittest

import yuejian_eval as y
from adapters import MockAdapter, OpenAICompatibleAdapter
from mock_server import start
from safety import Budget, BudgetExceeded, NetworkPolicy, PolicyError, scrub


def sample():
    return {"question": "几点开始？", "answer": "三点开始。",
            "evidence": [{"id": "E1", "text": "五点开始。"}], "lang": "zh"}


class AdapterTests(unittest.TestCase):
    def _start(self, mode="valid"):
        server, thread, base = start(mode)
        # LIFO cleanup order: shutdown -> join -> server_close (fast + no unclosed socket)
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        return server, base

    def _adapter(self, mode, **kw):
        server, base = self._start(mode)
        policy = kw.pop("policy", NetworkPolicy(allow_http_loopback_mock=True))
        budget = kw.pop("budget", Budget())
        return server, OpenAICompatibleAdapter(base, "test-model", policy=policy, budget=budget, **kw)

    def test_valid_roundtrip(self):
        server, adapter = self._adapter("valid")
        out = adapter.predict(sample())
        self.assertEqual(out["status"], "completed")
        self.assertEqual(out["relation"], "refutes")
        self.assertEqual(out["spans"][0]["text"], "三点")
        raw = y.json.dumps(server.requests[-1], ensure_ascii=False)
        for forbidden in ("reference", "split"):
            self.assertNotIn(forbidden, raw)
        self.assertIn("question", raw)

    def test_invalid_400(self):
        _, adapter = self._adapter("invalid_400")
        out = adapter.predict(sample())
        self.assertEqual(out["status"], "failed")
        self.assertEqual(out["reason"], "http_400")

    def test_bad_json_envelope(self):
        _, adapter = self._adapter("bad_json")
        out = adapter.predict(sample())
        self.assertEqual(out["status"], "failed")
        self.assertEqual(out["reason"], "invalid_json")

    def test_no_localization(self):
        _, adapter = self._adapter("no_localization")
        out = adapter.predict(sample())
        self.assertEqual(out["status"], "completed")
        self.assertEqual(out["relation"], "supports")
        self.assertEqual(out["spans"], [])

    def test_default_policy_blocks_remote_http(self):
        adapter = OpenAICompatibleAdapter("http://example.com", "m", policy=NetworkPolicy())
        with self.assertRaises(PolicyError):
            adapter.predict(sample())

    def test_https_requires_allowlist(self):
        with self.assertRaises(PolicyError):
            NetworkPolicy().check_url("https://unknown.example.com/v1/chat/completions")

    def test_budget_exceeded(self):
        _, base = self._start("valid")
        adapter = OpenAICompatibleAdapter(base, "m",
                                          policy=NetworkPolicy(allow_http_loopback_mock=True),
                                          budget=Budget(max_requests=1))
        adapter.predict(sample())
        with self.assertRaises(BudgetExceeded):
            adapter.predict(sample())

    def test_cost_budget_without_pricing_refuses(self):
        with self.assertRaises(BudgetExceeded):
            Budget(max_cost=1.0).reserve(10, 10)

    def test_key_scrub(self):
        os.environ["YJ_TEST_KEY"] = "sk-secret-123"
        try:
            _, base = self._start("valid")
            adapter = OpenAICompatibleAdapter(base, "m", api_key_env="YJ_TEST_KEY",
                                              policy=NetworkPolicy(allow_http_loopback_mock=True))
            adapter.predict(sample())
            self.assertEqual(adapter._secret, "sk-secret-123")
            self.assertNotIn("sk-secret-123", scrub("bad key sk-secret-123 here", [adapter._secret]))
        finally:
            del os.environ["YJ_TEST_KEY"]

    def test_mock_adapter_via_infer(self):
        samples = {"s1": {"id": "s1", **sample(), "group_id": "g",
                          "reference": {"relation": "refutes", "evidence_ids": ["E1"],
                                        "spans": [{"start": 0, "end": 2, "text": "三点"}]}}}
        backend = MockAdapter(responses={"几点开始？": {"status": "completed", "relation": "refutes",
                                                       "evidence_ids": ["E1"],
                                                       "spans": [{"start": 0, "end": 2, "text": "三点"}]}})
        outputs = list(y.infer(samples, backend))
        self.assertEqual(outputs[0]["status"], "completed")
        self.assertEqual(outputs[0]["id"], "s1")


if __name__ == "__main__":
    unittest.main()
