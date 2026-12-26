# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

import tools.span_context_audit as sca


def _rows_robust():
    return [{"gold": [[0, 3]], "with_context": [[0, 3]], "without_context": [[0, 3]]},
            {"gold": [[10, 12]], "with_context": [[10, 12]], "without_context": [[10, 12]]}]


def _rows_load_bearing():
    # with predicts exactly gold; without over-predicts the whole answer => P collapses
    return [{"gold": [[5, 8]], "with_context": [[5, 8]], "without_context": [[0, 20]]},
            {"gold": [[2, 4]], "with_context": [[2, 4]], "without_context": [[0, 20]]}]


class SpanContextAuditTest(unittest.TestCase):
    def test_robust_when_scores_match(self):
        rep = sca.audit(_rows_robust())
        self.assertEqual(rep["verdict"], "robust")
        self.assertAlmostEqual(rep["with_context"]["F1"], 1.0, places=4)
        self.assertAlmostEqual(rep["without_context"]["F1"], 1.0, places=4)
        self.assertAlmostEqual(rep["delta_F1"], 0.0, places=4)
        self.assertFalse(rep["context_load_bearing"])

    def test_load_bearing_verdict(self):
        rep = sca.audit(_rows_load_bearing())
        self.assertEqual(rep["verdict"], "context_load_bearing")
        self.assertTrue(rep["context_load_bearing"])
        self.assertAlmostEqual(rep["with_context"]["F1"], 1.0, places=4)
        # without: gold=5 chars, pred=40 chars, tp=5 -> P=.125, R=1, F1=2*.125/1.125=.2222
        self.assertAlmostEqual(rep["without_context"]["F1"], round(2 * (5 / 40) / (1 + 5 / 40), 4), places=4)
        self.assertGreaterEqual(rep["delta_F1"], 0.2)

    def test_context_hurts(self):
        rows = [{"gold": [[0, 3]], "with_context": [[0, 20]], "without_context": [[0, 3]]}]
        rep = sca.audit(rows)
        self.assertEqual(rep["verdict"], "context_hurts")
        self.assertLessEqual(rep["delta_F1"], -0.2)

    def test_dict_spans_and_empty_gold(self):
        rows = [{"gold": [{"start": 1, "end": 3}], "with_context": [{"start": 1, "end": 3}],
                 "without_context": []}]
        rep = sca.audit(rows)
        self.assertAlmostEqual(rep["with_context"]["F1"], 1.0, places=4)
        # without predicts nothing => F1 0, delta 1.0
        self.assertAlmostEqual(rep["without_context"]["F1"], 0.0, places=4)
        self.assertEqual(rep["verdict"], "context_load_bearing")

    def test_cli_exit_codes(self):
        d = tempfile.mkdtemp()
        good = os.path.join(d, "robust.jsonl")
        bad = os.path.join(d, "lb.jsonl")
        with open(good, "w", encoding="utf-8") as fh:
            for r in _rows_robust():
                fh.write(json.dumps(r) + "\n")
        with open(bad, "w", encoding="utf-8") as fh:
            for r in _rows_load_bearing():
                fh.write(json.dumps(r) + "\n")
        self.assertEqual(sca.main(["--in", good]), 0)
        self.assertEqual(sca.main(["--in", bad]), 1)


if __name__ == "__main__":
    unittest.main()
