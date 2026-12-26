"""Tests for tools/calib_service.py - calibrated + gated service recipe builder.

Locks the composition order that matters: temperature is fitted out-of-fold and the gate is fitted on
the *temperature-scaled* confidences (not raw), so a served config is internally consistent. All synthetic;
no torch / research data needed.
"""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import calib_service as CS  # noqa: E402

LABELS = ["supports", "refutes", "insufficient"]


def _row(i, gold, pred, conf):
    others = [l for l in LABELS if l != pred]
    rest = (1.0 - conf) / 2.0
    p = []
    for l in LABELS:
        p.append(conf if l == pred else rest)
    return {"id": "r%03d" % i, "gold": gold, "order": LABELS, "probs": p}


def _write(tmp, rows, name):
    path = os.path.join(tmp, name)
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path


def _overconfident(n=200, correct_frac=0.70):
    rows = []
    ncorrect = int(n * correct_frac)
    for i in range(n):
        gold = LABELS[i % 3]
        if i < ncorrect:
            pred = gold
        else:
            pred = [l for l in LABELS if l != gold][i % 2]
        rows.append(_row(i, gold, pred, 0.98))
    return rows


def _well_calibrated(n=200):
    rows = []
    ncorrect = int(n * 0.95)
    for i in range(n):
        gold = LABELS[i % 3]
        pred = gold if i < ncorrect else [l for l in LABELS if l != gold][i % 2]
        rows.append(_row(i, gold, pred, 0.90))
    return rows


class TestCalibService(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="cs_")

    def test_overconfident_temperature_reduces_ece_and_emits_config(self):
        p = _write(self.tmp, _overconfident(), "over.jsonl")
        rec = CS.build_recipe([p], mode="argmax", target_acc=0.65, min_coverage=0.2)
        self.assertGreater(rec["temp"], 1.0)          # over-confident -> soften
        self.assertLess(rec["ece_after"], rec["ece_before"])
        self.assertTrue(rec["gate"].get("ok"))
        self.assertIsNotNone(rec["config"])
        cfg = rec["config"]["scenarios"]["scenario"]
        self.assertEqual(cfg["calib"]["policy"], "refit_required")
        self.assertAlmostEqual(cfg["calib"]["temp"], rec["temp"], places=6)

    def test_well_calibrated_gate_ok_config(self):
        p = _write(self.tmp, _well_calibrated(), "well.jsonl")
        rec = CS.build_recipe([p], mode="argmax", target_acc=0.90, min_coverage=0.2, slug="zhrel")
        self.assertTrue(rec["gate"].get("ok"))
        cfg = rec["config"]["scenarios"]["zhrel"]
        self.assertEqual(cfg["mode"], "argmax")
        self.assertIn("conf", cfg)
        self.assertIn("margin", cfg)
        # gate must be feasible: achieved archived accuracy >= target
        self.assertGreaterEqual(rec["gate"]["auto_acc"], 0.90 - 1e-9)

    def test_ensemble_identity_single_vs_duplicate(self):
        rows = _overconfident()
        p1 = _write(self.tmp, rows, "a.jsonl")
        p2 = _write(self.tmp, rows, "b.jsonl")
        single = CS.build_recipe([p1], mode="argmax", target_acc=0.65, min_coverage=0.2)
        ens = CS.build_recipe([p1, p2], mode="argmax", target_acc=0.65, min_coverage=0.2)
        self.assertAlmostEqual(single["temp"], ens["temp"], places=4)
        self.assertEqual(single["n"], ens["n"])
        self.assertAlmostEqual(single["accuracy"], ens["accuracy"], places=6)

    def test_binary_projection_drops_insufficient(self):
        rows = []
        for i in range(90):
            gold = ["supports", "refutes", "insufficient"][i % 3]
            pred = "supports" if i % 2 == 0 else "refutes"
            rows.append(_row(i, gold, pred, 0.8))
        p = _write(self.tmp, rows, "tri.jsonl")
        rec = CS.build_recipe([p], mode="binary", target_acc=0.5, min_coverage=0.2)
        # insuff-gold rows (30) removed -> 60 remain, mode binary
        self.assertEqual(rec["n"], 60)
        self.assertEqual(rec["mode"], "binary")

    def test_cli_main_writes_config_and_returns_zero(self):
        p = _write(self.tmp, _well_calibrated(), "cli.jsonl")
        cfg_path = os.path.join(self.tmp, "svc.json")
        card_path = os.path.join(self.tmp, "card.md")
        rc = CS.main(["--probs", p, "--mode", "argmax", "--target-acc", "0.90",
                      "--min-coverage", "0.2", "--out-config", cfg_path, "--out-card", card_path])
        self.assertEqual(rc, 0)
        self.assertTrue(os.path.exists(cfg_path))
        cfg = json.load(open(cfg_path, encoding="utf-8"))
        self.assertIn("scenarios", cfg)
        card = io.open(card_path, encoding="utf-8").read()
        self.assertIn("校准服务配方卡", card)

    def test_out_of_sample_reported_by_default(self):
        p = _write(self.tmp, _overconfident(), "oos.jsonl")
        rec = CS.build_recipe([p], mode="argmax", target_acc=0.65, min_coverage=0.2)
        self.assertIsNotNone(rec["out_of_sample"])
        self.assertGreater(rec["n_holdout"], 0)
        self.assertEqual(rec["n_calib"] + rec["n_holdout"], rec["n"])
        oos = rec["out_of_sample"]
        for k in ("coverage", "auto_acc", "n"):
            self.assertIn(k, oos)
        self.assertGreaterEqual(oos["coverage"], 0.0)
        self.assertLessEqual(oos["coverage"], 1.0)

    def test_holdout_disabled_gives_in_sample_only(self):
        p = _write(self.tmp, _well_calibrated(), "nosplit.jsonl")
        rec = CS.build_recipe([p], mode="argmax", target_acc=0.90, min_coverage=0.2, holdout_frac=0.0)
        self.assertIsNone(rec["out_of_sample"])
        self.assertEqual(rec["n_holdout"], 0)
        self.assertEqual(rec["n_calib"], rec["n"])

    def test_unreachable_gate_returns_negative_no_config(self):
        # 50% accuracy, gate target 0.99 unreachable -> no config, exit 1 from main
        rows = []
        for i in range(100):
            gold = LABELS[i % 3]
            pred = gold if i < 50 else [l for l in LABELS if l != gold][i % 2]
            rows.append(_row(i, gold, pred, 0.55))
        p = _write(self.tmp, rows, "bad.jsonl")
        rec = CS.build_recipe([p], mode="argmax", target_acc=0.99, min_coverage=0.6)
        self.assertFalse(rec["gate"].get("ok"))
        self.assertIsNone(rec["config"])
        rc = CS.main(["--probs", p, "--mode", "argmax", "--target-acc", "0.99",
                      "--min-coverage", "0.6"])
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
