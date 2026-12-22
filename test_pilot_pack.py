"""Blind pilot packet: the sheet handed out must be blind, the key stays sealed, scoring works end to end."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import pilot_pack as pp  # noqa: E402

DATA = os.path.join(HERE, "examples", "stress_tasks", "task_pairs_600.jsonl")
PROBS = os.path.join(HERE, "examples", "stress_tasks", "probs600.jsonl")

PAIR = [{"id": "a1", "claim": "c1", "evidence": [{"text": "e1"}], "expected": "supports", "shape": "qa_short", "source": "dev-x"},
        {"id": "a2", "claim": "c2", "evidence": "e2", "expected": "refutes", "shape": "table_kv", "source": "dev-x"},
        {"id": "a3", "claim": "c3", "evidence": "e3", "expected": "insufficient", "shape": "qa_short", "source": "test-x"}]
PROB = [{"id": "a1", "order": ["supports", "refutes", "insufficient"], "probs": [0.5, 0.3, 0.2]},
        {"id": "a2", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
        {"id": "a3", "order": ["supports", "refutes", "insufficient"], "probs": [0.4, 0.35, 0.25]}]


def _write(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


class PilotSelectTest(unittest.TestCase):
    def test_items_are_blind_and_key_holds_gold(self):
        items, key, _ = pp.select(PAIR, PROB, n=3, seed=1)
        for it in items:
            for f in ("gold", "expected", "probs", "pred", "prediction", "relation"):
                self.assertNotIn(f, it)
            self.assertIsNone(it["label"])
            self.assertIn("claim", it)
            self.assertIn("evidence", it)
        self.assertEqual(len(key), 3)
        self.assertEqual(key["a2"]["gold"], "refutes")

    def test_split_filter_and_cap(self):
        items, key, _ = pp.select(PAIR, PROB, n=10, split="dev")
        self.assertEqual({i["id"] for i in items}, {"a1", "a2"})
        items2, _, _ = pp.select(PAIR, PROB, n=1, split="dev")
        self.assertEqual(len(items2), 1)

    def test_deterministic(self):
        a, ka, _ = pp.select(PAIR, PROB, n=3, seed=7)
        b, kb, _ = pp.select(PAIR, PROB, n=3, seed=7)
        self.assertEqual([i["id"] for i in a], [i["id"] for i in b])
        self.assertEqual(ka, kb)

    def test_real_600_pairs_uncertainty_branch_is_marked(self):
        rows = pp._load(DATA) if os.path.exists(DATA) else None
        if not rows:
            self.skipTest("600-pair fixture not present")
        probs = pp._load(PROBS)
        items, key, n_unc = pp.select(rows, probs, n=80, seed=17, split="dev")
        self.assertEqual(len(items), 80)
        self.assertGreater(n_unc, 0)
        self.assertEqual(sum(1 for v in key.values() if v["selection"] == "uncertainty"), n_unc)


class LeakGuardTest(unittest.TestCase):
    def test_clean_sheet_passes(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "items.jsonl")
            _write(p, [{"id": "a", "claim": "c", "evidence": "e", "label": None}])
            rep = pp.check_items(p)
            self.assertTrue(rep["clean"])

    def test_gold_in_sheet_is_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "items.jsonl")
            _write(p, [{"id": "a", "claim": "c", "evidence": "e", "label": None, "gold": "supports"},
                       {"id": "b", "claim": "c", "evidence": "e", "label": None, "probability": 0.9,
                        "probs": [0.9, 0.05, 0.05]}])
            rep = pp.check_items(p)
            self.assertFalse(rep["clean"])
            self.assertEqual({l["field"] for l in rep["leaks"]}, {"gold", "probs"})


class ScoreTest(unittest.TestCase):
    def test_two_sheets_produce_gold_and_model_comparison(self):
        _, key, _ = pp.select(PAIR, PROB, n=3, seed=1)
        doc = {"items": key}
        a = {"a1": "supports", "a2": "refutes", "a3": "insufficient"}
        b = {"a1": "supports", "a2": "insufficient", "a3": "insufficient"}
        rep = pp.score({"A": a, "B": b}, doc)
        self.assertEqual(rep["gold"]["n"], 2)            # a1 agreed, a2 disagreed, a3 agreed
        self.assertEqual(rep["gold"]["unresolved"], 1)
        self.assertIn("expert_vs_sealed_gold", rep)
        self.assertIn("expert_vs_model", rep)
        self.assertEqual(rep["expert_vs_sealed_gold"]["n"], 2)

    def test_single_sheet_is_not_a_gold_set(self):
        _, key, _ = pp.select(PAIR, PROB, n=3, seed=1)
        rep = pp.score({"A": {"a1": "supports"}}, {"items": key})
        self.assertIn("not a gold set", rep["gold"]["note"])


if __name__ == "__main__":
    unittest.main()
