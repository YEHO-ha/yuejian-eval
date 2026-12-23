"""Tests for the L18 calibration policy: `service_config` calib block + `calib_policy` verdict.

Run from the repo root:  python -m unittest test_calib_policy
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import calib_policy as cp  # noqa: E402
import service_config as scfg  # noqa: E402

LABELS = ["supports", "refutes", "insufficient"]


def underconfident_dump(n=200, acc=0.85):
    """Accuracy `acc` but the model only says 0.60 on the (mostly correct) top label => under-confident."""
    rows = []
    for i in range(n):
        gold_idx = i % len(LABELS)
        gold = LABELS[gold_idx]
        correct = (i / float(n)) < acc
        top = gold_idx if correct else (gold_idx + 1) % len(LABELS)
        probs = [0.2, 0.2, 0.2]
        probs[top] = 0.6
        rows.append({"id": str(i), "gold": gold, "order": list(LABELS), "probs": probs})
    return rows


class CalibPolicyTests(unittest.TestCase):
    def test_ship_for_verified_domain_when_T_reduces_ece(self):
        rep = cp.evaluate(underconfident_dump(), 0.70, "en", tol=1.0)
        self.assertTrue(rep["ship"], rep["verdict"])
        self.assertLess(rep["ece_after"], rep["ece_before"])
        self.assertLess(rep["nll_after"], rep["nll_before"])
        self.assertGreater(rep["ece_rel_gain"], 0.10)

    def test_hold_when_T_is_noop(self):
        rep = cp.evaluate(underconfident_dump(), 1.0, "en", tol=1.0)
        self.assertFalse(rep["ship"])
        self.assertIn("HOLD", rep["verdict"])

    def test_hold_when_T_sharpens_a_well_calibrated_dump(self):
        # already calibrated (0.85 confidence, 85% accuracy): sharpening must not "help"
        rows = underconfident_dump()
        for r in rows:
            top = max(range(3), key=lambda k: r["probs"][k])
            r["probs"] = [0.05, 0.05, 0.05]
            r["probs"][top] = 0.85
        rep = cp.evaluate(rows, 0.60, "en", tol=1.0, min_ece_gain=0.10)
        self.assertFalse(rep["ship"])

    def test_cross_domain_requires_refit(self):
        rep = cp.evaluate(underconfident_dump(), 0.70, "yue", fitted_domain="en", tol=1.0)
        self.assertFalse(rep["ship"])
        self.assertIn("cross-domain", rep["verdict"])

    def test_T_mismatch_flagged(self):
        rep = cp.evaluate(underconfident_dump(), 2.60, "en", tol=0.15)
        self.assertFalse(rep["ship"])
        self.assertIn("differs from this dump", rep["verdict"])

    def test_cli_exit_codes(self):
        rows = underconfident_dump()
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "p.jsonl")
            with open(p, "w", encoding="utf-8") as fh:
                for r in rows:
                    fh.write(json.dumps(r) + "\n")
            self.assertEqual(cp.main(["--probs", p, "--temp", "0.70", "--tol", "1.0"]), 0)
            self.assertEqual(cp.main(["--probs", p, "--temp", "1.0", "--tol", "1.0"]), 1)


    def test_binary_span_format_matches_real_usage(self):
        """The real dumps are binary {order: ['no_span','span']} built from char scores; lock that path."""
        rows = []
        for i in range(400):
            is_span = (i % 25) == 0
            p = 0.55 if is_span else 0.08          # under-confident on the rare positive class
            rows.append({"id": "r%d" % i, "gold": "span" if is_span else "no_span",
                         "order": ["no_span", "span"], "probs": [round(1 - p, 6), p]})
        rep = cp.evaluate(rows, 0.70, "en", tol=1.0, min_ece_gain=0.0, ece_ok=1.0)
        self.assertTrue(rep["ship"], rep["verdict"])
        self.assertLess(rep["nll_after"], rep["nll_before"])

    def test_examples_span_en_config_carries_the_artefact_pin(self):
        """The shipped span example must pin the calibration to a concrete artefact + calib set (L19/L24)."""
        cfg = os.path.join(HERE, "examples", "service_configs_span_en.json")
        got = scfg.load(cfg)
        sc = got["F_span_en_modernbert_large"]
        self.assertEqual(sc["temp"], 1.45)
        self.assertEqual(sc["calib"]["policy"], "fixed")
        self.assertEqual(sc["calib"]["domain"], "en")
        self.assertIn("calib_official(2278)", sc["calib"]["fitted_on"])
        self.assertTrue(os.path.exists(sc["probs"]))
        rows = json.loads(open(sc["probs"], encoding="utf-8").readline())
        self.assertEqual(rows["order"], ["no_span", "span"])


class ServiceConfigCalibTests(unittest.TestCase):
    def _cfg(self, scenario):
        td = tempfile.mkdtemp()
        p = os.path.join(td, "c.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"scenarios": {"A": scenario}}, fh)
        return p

    def test_fixed_en_with_provenance_ok_and_temp_override(self):
        p = self._cfg({"probs": "x.jsonl", "temp": 1.0,
                       "calib": {"policy": "fixed", "domain": "en", "fitted_on": "calib_official(2278)", "temp": 0.7}})
        got = scfg.load(p)["A"]
        self.assertEqual(got["temp"], 0.7)
        self.assertEqual(got["calib"]["policy"], "fixed")
        self.assertEqual(got["calib"]["fitted_on"], "calib_official(2278)")

    def test_fixed_yue_is_rejected(self):
        p = self._cfg({"probs": "x.jsonl", "calib": {"policy": "fixed", "domain": "yue", "fitted_on": "calib"}})
        with self.assertRaises(ValueError) as cm:
            scfg.load(p)
        self.assertIn("refit_required", str(cm.exception))

    def test_refit_required_yue_is_allowed(self):
        p = self._cfg({"probs": "x.jsonl", "calib": {"policy": "refit_required", "domain": "yue", "temp": 1.35}})
        got = scfg.load(p)["A"]
        self.assertEqual(got["calib"]["policy"], "refit_required")
        self.assertEqual(got["temp"], 1.35)

    def test_fixed_without_provenance_is_rejected(self):
        p = self._cfg({"probs": "x.jsonl", "calib": {"policy": "fixed", "domain": "en"}})
        with self.assertRaises(ValueError) as cm:
            scfg.load(p)
        self.assertIn("fitted_on", str(cm.exception))

    def test_bad_policy_rejected(self):
        p = self._cfg({"probs": "x.jsonl", "calib": {"policy": "yolo", "domain": "en"}})
        with self.assertRaises(ValueError):
            scfg.load(p)

    def test_no_calib_block_still_works(self):
        p = self._cfg({"probs": "x.jsonl"})
        got = scfg.load(p)["A"]
        self.assertIsNone(got["calib"])


if __name__ == "__main__":
    unittest.main()
