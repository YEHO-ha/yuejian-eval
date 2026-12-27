# -*- coding: utf-8 -*-
"""Tests for span_eval (character-span localization -> offline HTML)."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from tools import span_eval as se  # noqa: E402


class SpanEvalTest(unittest.TestCase):
    def _gold(self):
        return [
            {"id": "a", "answer": "0123456789", "gold_spans": [[2, 5]], "source": "number"},   # chars 2,3,4
            {"id": "b", "answer": "abcdefghij", "gold_spans": [[0, 3]], "source": "time"},      # chars 0,1,2
            {"id": "c", "answer": "clean text", "gold_spans": [], "source": "clean"},            # no span
        ]

    def test_build_spec_metrics(self):
        gold = self._gold()
        pred_map = {
            "a": {"status": "completed", "spans": [{"start": 2, "end": 5}]},   # exact -> tp3
            "b": {"status": "completed", "spans": [{"start": 0, "end": 2}]},   # partial tp2, fn1
            "c": {"status": "completed", "spans": []},                          # clean, no fp
        }
        spec, m = se.build_spec(gold, pred_map)
        self.assertEqual(m["char_tp"], 5)
        self.assertEqual(m["char_fp"], 0)
        self.assertEqual(m["char_fn"], 1)
        self.assertAlmostEqual(m["precision"], 1.0)
        self.assertAlmostEqual(m["recall"], round(5 / 6, 4))
        types = [b["type"] for b in spec["blocks"]]
        self.assertEqual(types[:3], ["text", "table", "bars"])
        self.assertIn("Per-source", [b["title"] for b in spec["blocks"]])

    def test_unknown_and_failed(self):
        gold = self._gold()
        pred_map = {"a": {"status": "failed", "spans": []}}  # b missing (unknown), c missing
        _, m = se.build_spec(gold, pred_map)
        self.assertEqual(m["failed"], 1)
        self.assertEqual(m["unknown"], 2)
        self.assertEqual(m["char_tp"], 0)

    def test_offline_html_no_network(self):
        gold = self._gold()
        pred_map = {"a": {"status": "completed", "spans": [{"start": 2, "end": 5}]}}
        spec, _ = se.build_spec(gold, pred_map)
        out = se.write_report(spec, os.path.join(tempfile.mkdtemp(), "s.html"))
        text = open(str(out), encoding="utf-8").read()
        self.assertIn("<table", text)
        self.assertIn("<svg", text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)

    def test_cli_end_to_end(self):
        d = tempfile.mkdtemp()
        gp = os.path.join(d, "g.jsonl")
        pp = os.path.join(d, "p.jsonl")
        with open(gp, "w", encoding="utf-8") as fh:
            for r in self._gold():
                fh.write(json.dumps(r) + "\n")
        with open(pp, "w", encoding="utf-8") as fh:
            for r in [{"id": "a", "status": "completed", "spans": [{"start": 2, "end": 5}]},
                      {"id": "b", "status": "completed", "spans": [{"start": 0, "end": 3}]}]:
                fh.write(json.dumps(r) + "\n")
        out = os.path.join(d, "s.html")
        rc = se.main(["--gold", gp, "--pred", pp, "--out", out])
        self.assertEqual(rc, 0)
        self.assertTrue(os.path.exists(out))
        self.assertIn("<svg", open(out, encoding="utf-8").read())


class SpanEvalExportAndFaultTest(unittest.TestCase):
    """Regression for MVP: JSON/Markdown export + friendly non-zero exit on bad input."""

    def setUp(self):
        self.d = tempfile.mkdtemp()

    def _write(self, rows, name):
        p = os.path.join(self.d, name)
        with open(p, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        return p

    def test_json_md_export(self):
        g = self._write([{"id": "a", "answer": "0123456789", "gold_spans": [[2, 5]]}], "g.jsonl")
        p = self._write([{"id": "a", "status": "completed", "spans": [{"start": 2, "end": 5}]}], "p.jsonl")
        j = os.path.join(self.d, "m.json"); md = os.path.join(self.d, "m.md")
        rc = se.main(["--gold", g, "--pred", p, "--json-out", j, "--md-out", md])
        self.assertEqual(rc, 0)
        self.assertTrue(os.path.exists(j) and os.path.exists(md))
        self.assertEqual(json.load(open(j, encoding="utf-8"))["metrics"]["char_tp"], 3)

    def test_pred_span_out_of_range_exit2(self):
        g = self._write([{"id": "a", "answer": "0123456789", "gold_spans": [[2, 5]]}], "g.jsonl")
        p = self._write([{"id": "a", "status": "completed", "spans": [{"start": 2, "end": 99}]}], "p.jsonl")
        self.assertEqual(se.main(["--gold", g, "--pred", p, "--out", os.path.join(self.d, "x.html")]), 2)

    def test_empty_gold_exit2(self):
        g = os.path.join(self.d, "g.jsonl"); open(g, "w").close()
        p = self._write([{"id": "a", "status": "completed", "spans": []}], "p.jsonl")
        self.assertEqual(se.main(["--gold", g, "--pred", p, "--out", os.path.join(self.d, "x.html")]), 2)

    def test_duplicate_pred_id_exit2(self):
        g = self._write([{"id": "a", "answer": "ab", "gold_spans": [[0, 1]]}], "g.jsonl")
        p = self._write([{"id": "a", "status": "completed", "spans": []},
                         {"id": "a", "status": "completed", "spans": []}], "p.jsonl")
        self.assertEqual(se.main(["--gold", g, "--pred", p, "--out", os.path.join(self.d, "x.html")]), 2)


if __name__ == "__main__":
    unittest.main()
