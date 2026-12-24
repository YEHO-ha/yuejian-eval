"""Tests for tools/error_anatomy.py - decides whether a class error budget is a threshold job or a training job."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import error_anatomy as ea  # noqa: E402

LABELS = ["supports", "refutes", "insufficient"]


def row(rid, gold, probs, order=None):
    return {"id": rid, "gold": gold, "order": order or list(LABELS), "probs": list(probs)}


class TestAnatomy(unittest.TestCase):
    def test_confident_errors_are_called_representation(self):
        # gold supports, confidently called insufficient: margin far above the close threshold
        rows = [row("a", "supports", [0.02, 0.03, 0.95]),
                row("b", "supports", [0.05, 0.05, 0.90]),
                row("c", "supports", [0.80, 0.10, 0.10])]
        rep = ea.anatomy(rows)
        sup = rep["classes"]["supports"]
        self.assertEqual(sup["errors"], 2)
        self.assertEqual(sup["close_calls"], 0)
        self.assertEqual(sup["verdict"], "representation")
        self.assertEqual(rep["verdict"], "representation")
        self.assertAlmostEqual(rep["confident_share"], 1.0, places=4)

    def test_close_calls_are_called_threshold(self):
        # gold supports, called insufficient, but only just (margin .03)
        rows = [row("a", "supports", [0.63, 0.02, 0.66]),
                row("b", "supports", [0.64, 0.02, 0.66]),
                row("c", "insufficient", [0.05, 0.05, 0.90])]
        rep = ea.anatomy(rows)
        sup = rep["classes"]["supports"]
        self.assertEqual(sup["errors"], 2)
        self.assertEqual(sup["close_calls"], 2)
        self.assertEqual(sup["verdict"], "threshold_may_help")
        self.assertEqual(rep["verdict"], "threshold_may_help")

    def test_confusion_pairs_are_explicit(self):
        rows = [row("a", "supports", [0.1, 0.1, 0.8]), row("b", "refutes", [0.8, 0.1, 0.1])]
        rep = ea.anatomy(rows)
        self.assertEqual(rep["confusion"], {"supports->insufficient": 1, "refutes->supports": 1})

    def test_rows_without_probs_are_skipped_and_counted(self):
        rows = [row("a", "supports", [0.9, 0.05, 0.05]),
                {"id": "b", "gold": "supports"},
                {"id": "c", "gold": "refutes", "order": LABELS, "probs": None}]
        rep = ea.anatomy(rows)
        self.assertEqual(rep["n"], 1)
        self.assertEqual(rep["skipped_no_probs"], 2)

    def test_perfect_model_has_no_errors_and_no_gate(self):
        rows = [row("a", "supports", [0.9, 0.05, 0.05]), row("b", "insufficient", [0.05, 0.05, 0.9])]
        rep = ea.anatomy(rows)
        self.assertEqual(rep["errors_total"], 0)
        self.assertEqual(rep["verdict"], "no_errors")
        self.assertIsNone(rep["confident_share"])

    def test_covariates_only_for_rows_with_samples(self):
        rows = [row("a", "supports", [0.02, 0.03, 0.95]), row("b", "supports", [0.9, 0.05, 0.05])]
        samples = [{"id": "a", "claim": "苹果是水果的一种食物", "evidence": [{"id": "E1", "text": "香蕉属于热带水果"}]},
                   {"id": "b", "claim": "苹果是水果的一种食物", "evidence": [{"id": "E1", "text": "苹果是水果的一种食物"}]}]
        rep = ea.anatomy(rows, samples)
        f = rep["classes"]["supports"]["features"]
        self.assertGreater(f["correct"]["ev_len"], f["errors"]["ev_len"])
        self.assertGreater(f["correct"]["overlap"], f["errors"]["overlap"])


class TestCli(unittest.TestCase):
    def _run(self, args):
        cmd = [sys.executable, os.path.join(HERE, "tools", "error_anatomy.py")] + args
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")

    def test_gate_fires_on_confident_errors(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "p.jsonl")
        with open(p, "w", encoding="utf-8") as fh:
            for r in (row("a", "supports", [0.02, 0.03, 0.95]), row("b", "supports", [0.02, 0.03, 0.95])):
                fh.write(json.dumps(r) + "\n")
        res = self._run(["--probs", p, "--fail-on-confident-share", "50"])
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertIn("GATE FIRED", res.stderr)

    def test_gate_silent_on_close_calls(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "p.jsonl")
        with open(p, "w", encoding="utf-8") as fh:
            for r in (row("a", "supports", [0.63, 0.01, 0.66]), row("b", "supports", [0.64, 0.01, 0.66])):
                fh.write(json.dumps(r) + "\n")
        res = self._run(["--probs", p, "--fail-on-confident-share", "50"])
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_bom_input_is_read(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "p.jsonl")
        with open(p, "w", encoding="utf-8-sig") as fh:
            fh.write(json.dumps(row("a", "supports", [0.9, 0.05, 0.05])) + "\n")
        res = self._run(["--probs", p])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("rows=1", res.stdout)

    def test_missing_file_returns_2(self):
        res = self._run(["--probs", os.path.join(tempfile.mkdtemp(), "nope.jsonl")])
        self.assertEqual(res.returncode, 2)

    def test_out_file_is_written(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "p.jsonl")
        o = os.path.join(d, "a.json")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(row("a", "supports", [0.9, 0.05, 0.05])) + "\n")
        res = self._run(["--probs", p, "--out", o])
        self.assertEqual(res.returncode, 0, res.stderr)
        with open(o, encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(data["n"], 1)


if __name__ == "__main__":
    unittest.main()
