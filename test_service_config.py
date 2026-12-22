import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import service_config as sc  # noqa: E402


class ServiceConfigTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.d = tempfile.mkdtemp()
        self.path = os.path.join(self.d, "cfg.json")
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"scenarios": {
                "A": {"probs": "a.jsonl", "mode": "argmax", "conf": 0.92},
                "B": {"probs": "b.jsonl", "mode": "binary", "priors": [0.3, 0.3, 0.4], "tau": 1.5}}}, fh)

    def test_loads_and_resolves_relative(self):
        got = sc.load(self.path)
        self.assertEqual(set(got), {"A", "B"})
        self.assertEqual(got["A"]["probs"], os.path.join(self.d, "a.jsonl"))
        self.assertEqual(got["A"]["conf"], 0.92)
        self.assertEqual(got["A"]["margin"], 0.5)
        self.assertAlmostEqual(got["B"]["priors"]["insufficient"], 0.4)
        self.assertEqual(got["B"]["tau"], 1.5)

    def test_rejects_bad_mode(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"scenarios": {"A": {"probs": "a.jsonl", "mode": "nope"}}}, fh)
        with self.assertRaises(ValueError):
            sc.load(self.path)

    def test_rejects_bad_priors(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"scenarios": {"A": {"probs": "a.jsonl", "priors": [1, 2]}}}, fh)
        with self.assertRaises(ValueError):
            sc.load(self.path)

    def test_temp_parsed_and_default(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"scenarios": {"A": {"probs": "a.jsonl", "temp": 0.7}, "B": {"probs": "b.jsonl"}}}, fh)
        got = sc.load(self.path)
        self.assertEqual(got["A"]["temp"], 0.7)
        self.assertEqual(got["B"]["temp"], 1.0)

    def test_temp_out_of_range_rejected(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"scenarios": {"A": {"probs": "a.jsonl", "temp": 9}}}, fh)
        with self.assertRaises(ValueError):
            sc.load(self.path)

    def test_cli_prints_resolved(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"scenarios": {"A": {"probs": "a.jsonl", "temp": 0.7}}}, fh)
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = sc.main([self.path])
        self.assertEqual(rc, 0)
        out = json.loads(buf.getvalue())
        self.assertEqual(out["A"]["temp"], 0.7)
        self.assertTrue(os.path.isabs(out["A"]["probs"]))

    def test_requires_scenarios(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"foo": 1}, fh)
        with self.assertRaises(ValueError):
            sc.load(self.path)


if __name__ == "__main__":
    unittest.main()
