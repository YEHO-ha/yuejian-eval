"""Compat test: version_regression can consume real_backend_check's run rows {id,status,relation,...}
by using --samples for gold, instead of only decoded {id,predicted,gold}. Closes the schema gap
registered in I11 (KeyError: 'predicted')."""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import version_regression as vr  # noqa: E402


def dump(rows):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "x.jsonl")
    with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return p


SAMPLES = [
    {"id": "a", "reference": {"relation": "supports"}},
    {"id": "b", "reference": {"relation": "refutes"}},
    {"id": "c", "reference": {"relation": "supports"}},
]


class TestVersionRegressionCompat(unittest.TestCase):
    def test_load_gold_samples(self):
        g = vr.load_gold_samples(dump(SAMPLES))
        self.assertEqual(g, {"a": "supports", "b": "refutes", "c": "supports"})

    def test_run_rows_with_samples(self):
        samples = dump(SAMPLES)
        gold = vr.load_gold_samples(samples)
        base = dump([{"id": "a", "status": "completed", "relation": "supports"},
                     {"id": "b", "status": "completed", "relation": "supports"},   # wrong
                     {"id": "c", "status": "completed", "relation": "supports"}])
        new = dump([{"id": "a", "status": "completed", "relation": "supports"},
                    {"id": "b", "status": "completed", "relation": "refutes"},    # fixed
                    {"id": "c", "status": "completed", "relation": "supports"}])
        b = vr.load(base, gold)
        n = vr.load(new, gold)
        self.assertEqual(b["a"]["predicted"], "supports")   # relation -> predicted
        self.assertEqual(b["a"]["gold"], "supports")        # gold from samples
        rep = vr.compare(b, n)
        self.assertEqual(rep["n"], 3)
        self.assertAlmostEqual(rep["base_acc"], round(2 / 3, 4), places=4)
        self.assertAlmostEqual(rep["new_acc"], round(3 / 3, 4), places=4)
        self.assertEqual(rep["transitions"]["fixed"], 1)

    def test_old_format_still_works(self):
        base = dump([{"id": "a", "predicted": "supports", "gold": "supports"}])
        new = dump([{"id": "a", "predicted": "refutes", "gold": "supports"}])
        rep = vr.compare(vr.load(base), vr.load(new))
        self.assertEqual(rep["transitions"]["regressed"], 1)


if __name__ == "__main__":
    unittest.main()
