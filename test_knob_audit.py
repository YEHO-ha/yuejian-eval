# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import knob_audit as ka  # noqa: E402

O = ["supports", "refutes", "insufficient"]
TOOL = os.path.join(HERE, "tools", "knob_audit.py")


def _write(rows, probs):
    d = tempfile.mkdtemp()
    dp = os.path.join(d, "d.jsonl"); pp = os.path.join(d, "p.jsonl")
    open(dp, "w", encoding="utf-8").write("\n".join(json.dumps(x) for x in rows))
    open(pp, "w", encoding="utf-8").write("\n".join(json.dumps(x) for x in probs))
    return dp, pp


def _case():
    # 6 supports predicted insufficient (should recover under down-insufficient),
    # 2 supports where refutes is a close runner-up (for the harm test),
    # 3 insufficient correct, 2 refutes correct
    rows = [{"id": str(i), "claim": "c", "evidence": "e", "gold": "supports"} for i in range(6)]
    rows += [{"id": "s%d" % i, "claim": "c", "evidence": "e", "gold": "supports"} for i in range(2)]
    rows += [{"id": "i%d" % i, "claim": "c", "evidence": "e", "gold": "insufficient"} for i in range(3)]
    rows += [{"id": "r%d" % i, "claim": "c", "evidence": "e", "gold": "refutes"} for i in range(2)]
    probs = [{"order": O, "probs": [0.40, 0.05, 0.55]} for _ in range(6)]
    probs += [{"order": O, "probs": [0.45, 0.40, 0.15]} for _ in range(2)]
    probs += [{"order": O, "probs": [0.10, 0.05, 0.85]} for _ in range(3)]
    probs += [{"order": O, "probs": [0.10, 0.80, 0.10]} for _ in range(2)]
    return rows, probs


class Audit(unittest.TestCase):
    def test_press_insufficient_recovers_supports_no_harm_on_refutes(self):
        rows, probs = _case()
        dp, pp = _write(rows, probs)
        rep = ka.audit([{"name": "x", "data": dp, "probs": pp}], down_insufficient=0.5, tol=0.01)
        s = rep["sets"][0]
        # supports recovers (F1 up), refutes untouched -> not harmful
        self.assertGreater(s["per_class"]["supports"]["delta"], 0.0)
        self.assertEqual(s["per_class"]["refutes"]["delta"], 0.0)
        self.assertFalse(s["harmful"])
        self.assertGreater(s["macro_delta_pp"], 0.0)

    def test_harm_flag_when_class_tanks(self):
        # construct a knob (down_insufficient tiny) that would not harm; instead force harm by
        # a target boost that steals from refutes: use target refutes with big weight
        rows, probs = _case()
        dp, pp = _write(rows, probs)
        rep = ka.audit([{"name": "x", "data": dp, "probs": pp}], target="refutes",
                       trigger=1.0, weight=10.0, ratio=0.6, tol=0.01)
        # over-boosting refutes steals the two close supports rows -> a class tanks
        self.assertTrue(rep["summary"]["any_harmful"])
        self.assertTrue(rep["sets"][0]["harmful"])

    def test_cli(self):
        rows, probs = _case()
        dp, pp = _write(rows, probs)
        pr = subprocess.run([sys.executable, TOOL, "--set", "x|%s|%s" % (dp, pp),
                             "--down-insufficient", "0.5"], capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
        self.assertEqual(pr.returncode, 0, pr.stderr)
        rep = json.loads(pr.stdout)
        self.assertEqual(rep["summary"]["n_sets"], 1)

    def test_gate_metrics_when_requested(self):
        rows, probs = _case()
        dp, pp = _write(rows, probs)
        rep = ka.audit([{"name": "x", "data": dp, "probs": pp}], down_insufficient=0.5,
                       gate_conf=0.5, gate_margin=0.0)
        s = rep["sets"][0]
        self.assertIn("gate", s)
        g = s["gate"]
        for k in ("coverage_before", "coverage_after", "acc_before", "acc_after",
                  "matched_coverage_acc_after", "matched_acc_delta"):
            self.assertIn(k, g)
        self.assertIn("gate", rep["summary"])
        # no gate block when not requested
        rep2 = ka.audit([{"name": "x", "data": dp, "probs": pp}], down_insufficient=0.5)
        self.assertNotIn("gate", rep2["sets"][0])


if __name__ == "__main__":
    unittest.main()
