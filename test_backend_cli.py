"""CLI --backend-config tests: drive the registry backends end-to-end through the real CLI.

Covers (1) the mock backend (no network), (2) the openai backend against the loopback mock server
(real HTTP, offline), and (3) argument exclusivity. No torch/transformers, no external network.
"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import yuejian_eval  # noqa: E402
import mock_server  # noqa: E402

SAMPLES = os.path.join(HERE, "examples", "v6_canto", "samples.jsonl")


def _run_cli(argv):
    with mock.patch.object(sys, "argv", ["yuejian"] + argv):
        yuejian_eval.main()


class BackendCLITest(unittest.TestCase):
    def test_mock_backend_end_to_end(self):
        td = tempfile.mkdtemp(prefix="bcli_")
        cfg = os.path.join(td, "b.json")
        with open(cfg, "w", encoding="utf-8") as fh:
            json.dump({"kind": "mock",
                       "default": {"status": "completed", "relation": "insufficient",
                                   "evidence_ids": [], "spans": []}}, fh)
        out = os.path.join(td, "r.json")
        _run_cli([SAMPLES, "--backend-config", cfg, "--report", out])
        rep = json.loads(open(out, encoding="utf-8").read())
        self.assertEqual(rep["total"], 123)
        self.assertEqual(rep["coverage"], 1.0)
        # every prediction insufficient -> insufficient recall 1.0
        self.assertAlmostEqual(rep["per_class"]["insufficient"]["recall"], 1.0, places=4)

    def test_openai_loopback_mock_end_to_end(self):
        server, thread, url = mock_server.start("insufficient_all")
        try:
            td = tempfile.mkdtemp(prefix="bcli2_")
            cfg = os.path.join(td, "b.json")
            with open(cfg, "w", encoding="utf-8") as fh:
                json.dump({"kind": "openai", "base_url": url, "model": "mock-model",
                           "allow_http_loopback_mock": True}, fh)
            out = os.path.join(td, "r.json")
            _run_cli([SAMPLES, "--backend-config", cfg, "--report", out])
            rep = json.loads(open(out, encoding="utf-8").read())
            self.assertEqual(rep["total"], 123)
            self.assertEqual(rep["coverage"], 1.0)      # all completed insufficient
            self.assertGreater(len(server.requests), 0)  # real HTTP happened
            self.assertAlmostEqual(rep["per_class"]["insufficient"]["recall"], 1.0, places=4)
        finally:
            server.shutdown()

    def test_backend_config_exclusive_with_predictions(self):
        td = tempfile.mkdtemp(prefix="bcli3_")
        cfg = os.path.join(td, "b.json")
        with open(cfg, "w", encoding="utf-8") as fh:
            json.dump({"kind": "mock"}, fh)
        with self.assertRaises(SystemExit):
            _run_cli([SAMPLES, "--backend-config", cfg, "--predictions", cfg])

    def test_openai_default_denies_plain_http_loopback(self):
        # without allow_http_loopback_mock the safety policy must refuse the loopback http target
        server, thread, url = mock_server.start("insufficient_all")
        try:
            td = tempfile.mkdtemp(prefix="bcli4_")
            cfg = os.path.join(td, "b.json")
            with open(cfg, "w", encoding="utf-8") as fh:
                json.dump({"kind": "openai", "base_url": url, "model": "m"}, fh)
            from backends import build_backend
            adapter = build_backend(json.loads(open(cfg, encoding="utf-8").read()))
            sample = {"question": "q", "answer": "a", "evidence": []}
            with self.assertRaises(Exception):
                adapter.predict(sample)
        finally:
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
