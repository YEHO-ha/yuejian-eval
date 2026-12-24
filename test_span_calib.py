"""Tests for tools/span_calib.py (character-level temperature + plateau threshold rule).

The real-data fixture is 400 rows of genuine character scores from the L27 Cantonese span artefact (group-disjoint val
slice) plus 400 rows of the numeric-misattribution evaluation slice, dumped by the research script L32. It is small on
purpose so the invariant checks stay fast, but it is REAL model output, not synthetic noise.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import span_calib as sc  # noqa: E402

VAL = os.path.join(HERE, "examples", "span_char", "chars_val_slice.jsonl")
MIS = os.path.join(HERE, "examples", "span_char", "chars_yue_mis_slice.jsonl")


class SpanCalibMathTest(unittest.TestCase):
    def test_temperature_is_monotone_and_identity_at_one(self):
        scores = [0.01, 0.2, 0.5, 0.8, 0.99]
        self.assertEqual(sc.apply_temperature(scores, 1.0), scores)
        for T in (0.3, 0.7, 2.0, 4.0):
            out = sc.apply_temperature(scores, T)
            self.assertEqual(out, sorted(out))
        self.assertAlmostEqual(sc.apply_temperature([0.5], 0.3)[0], 0.5, places=9)  # 0.5 is the fixed point
        with self.assertRaises(ValueError):
            sc.apply_temperature(scores, 0.0)

    def test_logit_sigmoid_roundtrip(self):
        for p in (0.001, 0.2, 0.5, 0.77, 0.999):
            self.assertAlmostEqual(sc.sigmoid(sc.logit(p)), p, places=6)

    def test_check_rows_rejects_misaligned_dumps(self):
        sc.check_rows([{"id": "a", "answer": "ab", "scores": [0.1, 0.9], "labels": [0, 1]}])
        with self.assertRaises(ValueError):
            sc.check_rows([{"id": "a", "answer": "abc", "scores": [0.1, 0.9], "labels": [0, 1]}])
        with self.assertRaises(ValueError):
            sc.check_rows([{"id": "a", "answer": "ab", "scores": [0.1], "labels": [0, 1]}])

    def test_fit_recovers_an_overconfident_synthetic_scale(self):
        # rows whose true character probability is q but whose scores are q^(1/T_true) style sharpened: T<1 must undo it
        rows = []
        for i in range(60):
            labels = [1] * 8 + [0] * 12
            scores = []
            for j, lab in enumerate(labels):
                base = 0.85 if lab else 0.12
                scores.append(sc.sigmoid(sc.logit(base) / 0.3))   # too sharp
            rows.append({"id": "s%d" % i, "scores": scores, "labels": labels})
        fit = sc.fit_temperature(rows)
        self.assertLess(fit["T"], 0.6)
        self.assertGreater(fit["nll_reduction"], 0.2)
        self.assertLess(fit["nll_T"], fit["nll_T1"])

    def test_plateau_rule_prefers_the_temperature_fixed_point(self):
        # a flat-F1 validation set must NOT return the lowest (or highest) candidate threshold
        rows = []
        for i in range(40):
            labels = [1] * 5 + [0] * 5
            scores = [0.995] * 5 + [0.005] * 5
            rows.append({"id": "f%d" % i, "scores": scores, "labels": labels})
        thr = sc.choose_threshold(rows, 1.0, criterion="f1")
        self.assertLessEqual(abs(thr["thr"] - 0.5), 0.05)
        self.assertTrue(thr["plateau_flat"])

    def test_to_preds_merges_contiguous_chars_and_quotes_text(self):
        rows = [{"id": "r1", "answer": "甲乙丙丁", "scores": [0.1, 0.9, 0.9, 0.1], "labels": [0, 1, 1, 0]}]
        preds = sc.to_preds(rows, 1.0, 0.5)
        self.assertEqual(preds[0]["status"], "completed")
        self.assertEqual(len(preds[0]["spans"]), 1)
        span = preds[0]["spans"][0]
        self.assertEqual((span["start"], span["end"]), (1, 3))
        self.assertEqual(span["text"], "乙丙")
        self.assertEqual(rows[0]["answer"][span["start"]:span["end"]], span["text"])


class SpanCalibRealSliceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.val = sc.load(VAL)
        cls.mis = sc.load(MIS)
        cls.fit = sc.fit_temperature(cls.val)

    def test_fit_on_real_slice_improves_nll_and_ece_without_moving_ranking(self):
        f = self.fit
        self.assertTrue(0.2 <= f["T"] <= 0.6, f["T"])
        self.assertGreater(f["nll_reduction"], 0.4)
        self.assertLess(f["ece_T"], f["ece_T1"])
        self.assertLess(f["share_p_ge_99"], 0.10)            # these character scores are NOT saturated

    def test_ap_is_temperature_invariant(self):
        p1, y = sc._flat(self.val, 1.0)
        pT, _ = sc._flat(self.val, self.fit["T"])
        self.assertLess(abs(sc._ap(p1, y) - sc._ap(pT, y)), 2e-3)

    def test_validation_f1_curve_is_a_plateau_so_the_argmax_is_not_reproducible(self):
        thr = sc.choose_threshold(self.val, self.fit["T"], criterion="f1")
        self.assertTrue(thr["plateau_flat"], thr)
        self.assertGreater(thr["plateau_hi"] - thr["plateau_lo"], 0.3)
        self.assertLessEqual(abs(thr["thr"] - 0.5), 0.05)

    def test_f1_at_the_plateau_threshold_does_not_improve_with_temperature(self):
        # the honest claim: temperature fixes calibration, NOT F1 at a sane fixed threshold
        thr = sc.choose_threshold(self.val, self.fit["T"], criterion="f1")["thr"]
        a = sc.evaluate(self.mis, self.fit["T"], thr)
        b = sc.evaluate(self.mis, 1.0, thr)
        self.assertLess(abs(a["f1"] - b["f1"]), 0.02, (a["f1"], b["f1"]))
        self.assertGreaterEqual(a["f1"], 0.85)

    def test_temperature_makes_high_precision_thresholds_usable(self):
        # with T=1 the score collapses beyond ~0.9; with the fitted T it still selects spans
        hi = sc.evaluate(self.mis, self.fit["T"], 0.9)
        hi1 = sc.evaluate(self.mis, 1.0, 0.9)
        self.assertGreater(hi["recall"], hi1["recall"] + 0.10)

    def test_end_to_end_preds_feed_span_eval(self):
        with tempfile.TemporaryDirectory() as td:
            pred = os.path.join(td, "preds.jsonl")
            gold = os.path.join(td, "gold.jsonl")
            html = os.path.join(td, "span_report.html")
            thr = sc.choose_threshold(self.val, self.fit["T"], criterion="f1")["thr"]
            preds = sc.to_preds(self.mis[:40], self.fit["T"], thr)
            for p in preds:
                for s in p["spans"]:
                    self.assertTrue(0 <= s["start"] < s["end"])
            with open(pred, "w", encoding="utf-8") as fh:
                for p in preds:
                    fh.write(json.dumps(p, ensure_ascii=False) + "\n")
            with open(gold, "w", encoding="utf-8") as fh:
                for r in self.mis[:40]:
                    fh.write(json.dumps({"id": r["id"], "answer": r["answer"],
                                         "gold_spans": r.get("gold_spans") or []}, ensure_ascii=False) + "\n")
            proc = subprocess.run([sys.executable, os.path.join(HERE, "tools", "span_eval.py"),
                                   "--gold", gold, "--pred", pred, "--out", html],
                                  capture_output=True, text=True, cwd=HERE)
            self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
            self.assertTrue(os.path.exists(html))
            body = open(html, encoding="utf-8").read()
            self.assertIn("f1", body)
            out = json.loads(proc.stdout)
            self.assertEqual(out["n_rows"], 40)

    def test_cli_writes_json_preds_and_html(self):
        with tempfile.TemporaryDirectory() as td:
            js = os.path.join(td, "cal.json")
            pred = os.path.join(td, "p.jsonl")
            html = os.path.join(td, "r.html")
            proc = subprocess.run([sys.executable, os.path.join(HERE, "tools", "span_calib.py"),
                                   "--val", VAL, "--test", MIS, "--json-out", js,
                                   "--pred-out", pred, "--pred-set", "test", "--out", html],
                                  capture_output=True, text=True, cwd=HERE)
            self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
            rep = json.load(open(js, encoding="utf-8"))
            self.assertIn("fit", rep)
            self.assertEqual(len(rep["tests"]), 1)
            self.assertIn("at_fit", rep["tests"][0])
            self.assertIn("at_T1_val_thr", rep["tests"][0])
            self.assertGreater(rep["pred_out"]["n"], 0)
            self.assertTrue(os.path.exists(html))
            self.assertIn("span calibration", open(html, encoding="utf-8").read().lower())

    def test_cli_no_temp_keeps_t_one(self):
        with tempfile.TemporaryDirectory() as td:
            js = os.path.join(td, "cal.json")
            proc = subprocess.run([sys.executable, os.path.join(HERE, "tools", "span_calib.py"),
                                   "--val", VAL, "--no-temp", "--json-out", js],
                                  capture_output=True, text=True, cwd=HERE)
            self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
            self.assertEqual(json.load(open(js, encoding="utf-8"))["fit"]["T"], 1.0)


if __name__ == "__main__":
    unittest.main()
