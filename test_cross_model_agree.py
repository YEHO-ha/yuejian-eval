# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import cross_model_agree as cma  # noqa: E402

TOOL = os.path.join(HERE, "tools", "cross_model_agree.py")
DATA = os.path.join(HERE, "examples", "data")


class UnitTest(unittest.TestCase):
    def test_argmax(self):
        self.assertEqual(cma.argmax_label([0.1, 0.2, 0.7], ["a", "b", "c"]), "c")
        self.assertIsNone(cma.argmax_label([], ["a"]))

    def test_per_model_and_agreement(self):
        cands = [
            {"id": "0", "gold": "insufficient", "char_jaccard": 0.05},  # clean, both correct
            {"id": "1", "gold": "insufficient", "char_jaccard": 0.50},  # noisy, both flag (label noise)
            {"id": "2", "gold": "insufficient", "char_jaccard": 0.60},  # noisy, one flags
        ]
        o = ["supports", "refutes", "insufficient"]
        mA = [{"id": "0", "order": o, "probs": [0.05, 0.05, 0.90]},
              {"id": "1", "order": o, "probs": [0.80, 0.10, 0.10]},
              {"id": "2", "order": o, "probs": [0.10, 0.10, 0.80]}]
        mB = [{"id": "0", "order": o, "probs": [0.10, 0.10, 0.80]},
              {"id": "1", "order": o, "probs": [0.70, 0.20, 0.10]},
              {"id": "2", "order": o, "probs": [0.60, 0.20, 0.20]}]
        rep = cma.screen(cands, {"A": mA, "B": mB}, thresholds=(0.10,))
        self.assertEqual(rep["per_model"]["A"]["fp"], 1)
        self.assertEqual(rep["per_model"]["B"]["fp"], 2)
        self.assertEqual(rep["per_model"]["A"]["by_noise"]["le_0.10"]["fp"], 0)
        ag = rep["agreement"]["by_noise"]
        # item1 flagged by both A and B -> ge2 >=1; item2 flagged only B -> ge2 no
        self.assertEqual(ag["gt_0.10"]["ge2_model_fp"], 1)
        self.assertEqual(ag["gt_0.10"]["all_model_fp"], 1)
        self.assertEqual(ag["le_0.10"]["any_model_fp"], 0)
        self.assertTrue(rep["_NOT_gold"])

    def test_positional_fallback_without_ids(self):
        cands = [{"gold": "insufficient", "char_jaccard": 0.05},
                 {"gold": "insufficient", "char_jaccard": 0.50}]
        o = ["supports", "refutes", "insufficient"]
        rows = [{"order": o, "probs": [0.05, 0.05, 0.90]},
                {"order": o, "probs": [0.80, 0.10, 0.10]}]
        rep = cma.screen(cands, {"M": rows}, thresholds=(0.10,))
        self.assertEqual(rep["per_model"]["M"]["fp"], 1)
        self.assertEqual(rep["per_model"]["M"]["by_noise"]["gt_0.10"]["fp"], 1)

    def test_decomposition_label_noise_vs_genuine(self):
        cands = [
            {"id": "0", "gold": "insufficient", "char_jaccard": 0.05},  # all correct
            {"id": "1", "gold": "insufficient", "char_jaccard": 0.50},  # A,B,C all flag -> noise
            {"id": "2", "gold": "insufficient", "char_jaccard": 0.60},  # A,B flag only -> genuine
        ]
        o = ["supports", "refutes", "insufficient"]
        A = [{"id": "0", "order": o, "probs": [0.05, 0.05, 0.90]},
             {"id": "1", "order": o, "probs": [0.80, 0.10, 0.10]},
             {"id": "2", "order": o, "probs": [0.80, 0.10, 0.10]}]
        B = [{"id": "0", "order": o, "probs": [0.10, 0.10, 0.80]},
             {"id": "1", "order": o, "probs": [0.70, 0.20, 0.10]},
             {"id": "2", "order": o, "probs": [0.80, 0.10, 0.10]}]
        Cm = [{"id": "0", "order": o, "probs": [0.10, 0.10, 0.80]},
              {"id": "1", "order": o, "probs": [0.60, 0.30, 0.10]},
              {"id": "2", "order": o, "probs": [0.10, 0.10, 0.80]}]
        rep = cma.screen(cands, {"A": A, "B": B, "C": Cm}, thresholds=(0.10,), target="A")
        dec = rep["decomposition"]["overall"]
        self.assertEqual(dec["target_fp"], 2)     # items 1,2 flagged by A
        self.assertEqual(dec["label_noise_fp"], 1)  # item1: B,C also flag (>=2)
        self.assertEqual(dec["genuine_fp"], 1)      # item2: only B also flags (<2)


class CliTest(unittest.TestCase):
    def test_screen_on_shipped_real_data(self):
        d = tempfile.mkdtemp()
        op = os.path.join(d, "r.json")
        r = subprocess.run([sys.executable, TOOL, "screen",
                            "--cands", os.path.join(DATA, "cm_cands.jsonl"),
                            "--probs", "g25=" + os.path.join(DATA, "cm_probs_g25.jsonl"),
                            "--probs", "g22=" + os.path.join(DATA, "cm_probs_g22.jsonl"),
                            "--probs", "g18b=" + os.path.join(DATA, "cm_probs_g18b.jsonl"),
                            "--thresholds", "0.10", "--out", op],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.load(open(op, encoding="utf-8"))
        self.assertEqual(rep["n"], 214)
        # per-model clean-bucket FP reproduced from research r453
        self.assertEqual(rep["per_model"]["g25"]["by_noise"]["le_0.10"]["fp"], 3)
        self.assertEqual(rep["per_model"]["g22"]["by_noise"]["le_0.10"]["fp"], 0)
        self.assertEqual(rep["per_model"]["g18b"]["by_noise"]["le_0.10"]["fp"], 0)
        # agreement: noisy bucket 30/89 flagged by >=2 models, 17/89 by all 3; clean 0 by >=2
        gt = rep["agreement"]["by_noise"]["gt_0.10"]
        self.assertEqual(gt["ge2_model_fp"], 30)
        self.assertEqual(gt["all_model_fp"], 17)
        self.assertEqual(rep["agreement"]["by_noise"]["le_0.10"]["ge2_model_fp"], 0)

    def test_decomposition_on_shipped_real_data(self):
        d = tempfile.mkdtemp()
        op = os.path.join(d, "r.json")
        r = subprocess.run([sys.executable, TOOL, "screen",
                            "--cands", os.path.join(DATA, "cm_cands.jsonl"),
                            "--probs", "g25=" + os.path.join(DATA, "cm_probs_g25.jsonl"),
                            "--probs", "g22=" + os.path.join(DATA, "cm_probs_g22.jsonl"),
                            "--probs", "g18b=" + os.path.join(DATA, "cm_probs_g18b.jsonl"),
                            "--target", "g25", "--out", op],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.load(open(op, encoding="utf-8"))
        dec = rep["decomposition"]
        self.assertEqual(dec["target"], "g25")
        # reproduces research r458 (s17 == cm_probs_g25): 27 FP = 17 label-noise + 10 genuine
        self.assertEqual(dec["overall"]["target_fp"], 27)
        self.assertEqual(dec["overall"]["label_noise_fp"], 17)
        self.assertEqual(dec["overall"]["genuine_fp"], 10)
        self.assertEqual(dec["by_noise"]["le_0.10"]["genuine_fp"], 3)
        self.assertEqual(dec["by_noise"]["le_0.10"]["label_noise_fp"], 0)
        self.assertEqual(dec["by_noise"]["gt_0.10"]["label_noise_fp"], 17)


if __name__ == "__main__":
    unittest.main()
