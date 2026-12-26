# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import service_config as sc  # noqa: E402

PIPE = os.path.join(HERE, "tools", "service_pipeline.py")
O = ["supports", "refutes", "insufficient"]


def _rows():
    r = [{"id": str(i), "order": O, "probs": [0.40, 0.05, 0.55], "gold": "supports"} for i in range(6)]
    r += [{"id": "i%d" % i, "order": O, "probs": [0.10, 0.05, 0.85], "gold": "insufficient"} for i in range(4)]
    r += [{"id": "r%d" % i, "order": O, "probs": [0.10, 0.80, 0.10], "gold": "refutes"} for i in range(2)]
    return r


class Config(unittest.TestCase):
    def test_autocalib_ok(self):
        d = tempfile.mkdtemp()
        pf = os.path.join(d, "p.jsonl")
        open(pf, "w", encoding="utf-8").write("\n".join(json.dumps(x) for x in _rows()))
        cfg = {"scenarios": {"A": {"probs": "p.jsonl", "autocalib": {"target": "insufficient", "down_insufficient": 0.5}}}}
        cp = os.path.join(d, "c.json")
        open(cp, "w", encoding="utf-8").write(json.dumps(cfg))
        got = sc.load(cp)
        self.assertIsNotNone(got["A"]["autocalib"])
        self.assertEqual(got["A"]["autocalib"]["target"], "insufficient")
        self.assertEqual(got["A"]["autocalib"]["down_insufficient"], 0.5)

    def test_autocalib_bad(self):
        d = tempfile.mkdtemp()
        pf = os.path.join(d, "p.jsonl"); open(pf, "w", encoding="utf-8").write("{}")
        cfg = {"scenarios": {"A": {"probs": "p.jsonl", "autocalib": {"target": "nope"}}}}
        cp = os.path.join(d, "c.json"); open(cp, "w", encoding="utf-8").write(json.dumps(cfg))
        with self.assertRaises(ValueError):
            sc.load(cp)

    def test_no_autocalib_none(self):
        d = tempfile.mkdtemp()
        pf = os.path.join(d, "p.jsonl"); open(pf, "w", encoding="utf-8").write("{}")
        cfg = {"scenarios": {"A": {"probs": "p.jsonl"}}}
        cp = os.path.join(d, "c.json"); open(cp, "w", encoding="utf-8").write(json.dumps(cfg))
        self.assertIsNone(sc.load(cp)["A"]["autocalib"])

    def test_autocalib_lang_match_ok(self):
        d = tempfile.mkdtemp()
        pf = os.path.join(d, "p.jsonl"); open(pf, "w", encoding="utf-8").write("{}")
        cfg = {"scenarios": {"A": {"probs": "p.jsonl", "lang": "yue",
                                   "autocalib": {"target": "refutes", "lang": "yue"}}}}
        cp = os.path.join(d, "c.json"); open(cp, "w", encoding="utf-8").write(json.dumps(cfg))
        got = sc.load(cp)
        self.assertEqual(got["A"]["lang"], "yue")
        self.assertEqual(got["A"]["autocalib"]["lang"], "yue")

    def test_autocalib_lang_mismatch_rejected(self):
        d = tempfile.mkdtemp()
        pf = os.path.join(d, "p.jsonl"); open(pf, "w", encoding="utf-8").write("{}")
        # bias fitted on zh (supports) must not be reused on a yue scenario (r639 cross-language harm)
        cfg = {"scenarios": {"A": {"probs": "p.jsonl", "lang": "yue",
                                   "autocalib": {"target": "supports", "lang": "zh"}}}}
        cp = os.path.join(d, "c.json"); open(cp, "w", encoding="utf-8").write(json.dumps(cfg))
        with self.assertRaises(ValueError):
            sc.load(cp)

    def test_autocalib_lang_no_scenario_lang_ok(self):
        # backward compatible: lang unset on scenario -> no cross-language assertion
        d = tempfile.mkdtemp()
        pf = os.path.join(d, "p.jsonl"); open(pf, "w", encoding="utf-8").write("{}")
        cfg = {"scenarios": {"A": {"probs": "p.jsonl",
                                   "autocalib": {"target": "supports", "lang": "zh"}}}}
        cp = os.path.join(d, "c.json"); open(cp, "w", encoding="utf-8").write(json.dumps(cfg))
        got = sc.load(cp)
        self.assertEqual(got["A"]["autocalib"]["lang"], "zh")
        self.assertIsNone(got["A"]["lang"])


class PipelineConfig(unittest.TestCase):
    def test_pipeline_applies_autocalib(self):
        d = tempfile.mkdtemp()
        pf = os.path.join(d, "p.jsonl")
        open(pf, "w", encoding="utf-8").write("\n".join(json.dumps(x) for x in _rows()))
        cfg = {"scenarios": {"A": {"probs": "p.jsonl", "autocalib": {"target": "supports", "trigger": 0.28}}}}
        cp = os.path.join(d, "c.json"); open(cp, "w", encoding="utf-8").write(json.dumps(cfg))
        pr = subprocess.run([sys.executable, PIPE, "--config", cp], capture_output=True, text=True)
        self.assertEqual(pr.returncode, 0, pr.stderr)
        rep = json.loads(pr.stdout)
        self.assertIn("auto_calib", rep["scenarios"]["A"])
        self.assertTrue(rep["scenarios"]["A"]["auto_calib"]["enabled"])


if __name__ == "__main__":
    unittest.main()
