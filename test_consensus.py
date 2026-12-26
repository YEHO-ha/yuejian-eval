"""Tests for tools/consensus.py (multi-annotator -> consensus/adjudicated gold)."""
import io
import json
import os
import tempfile
import unittest

import tools.consensus as cs


def idx(rows):
    return {r["id"]: r for r in rows}


class ConsensusTest(unittest.TestCase):
    def test_unanimous(self):
        a = idx([{"id": "1", "label": "supports"}, {"id": "2", "label": "refutes"}])
        b = idx([{"id": "1", "label": "supports"}, {"id": "2", "label": "refutes"}])
        gold, dis, rep = cs.consensus([a, b])
        self.assertEqual(len(gold), 2); self.assertEqual(len(dis), 0)
        self.assertEqual(gold[0]["adjudicated_by"], "consensus")
        self.assertEqual(gold[0]["flag"], "unanimous")
        self.assertEqual(rep["unanimous"], 2)

    def test_dispute_without_adjudicator(self):
        a = idx([{"id": "1", "label": "supports"}])
        b = idx([{"id": "1", "label": "refutes"}])
        gold, dis, rep = cs.consensus([a, b])
        self.assertEqual(len(gold), 0); self.assertEqual(len(dis), 1)
        self.assertEqual(rep["disputed"], 1)

    def test_adjudicator_resolves(self):
        a = idx([{"id": "1", "label": "supports"}])
        b = idx([{"id": "1", "label": "refutes"}])
        adj = idx([{"id": "1", "label": "insufficient"}])
        gold, dis, rep = cs.consensus([a, b], adjudicator=adj)
        self.assertEqual(len(gold), 1); self.assertEqual(len(dis), 0)
        self.assertEqual(gold[0]["relation"], "insufficient")
        self.assertEqual(gold[0]["adjudicated_by"], "adjudicator")
        self.assertEqual(rep["adjudicated"], 1)

    def test_three_sheet_majority(self):
        a = idx([{"id": "1", "label": "supports"}])
        b = idx([{"id": "1", "label": "supports"}])
        c = idx([{"id": "1", "label": "refutes"}])
        gold, dis, rep = cs.consensus([a, b, c])
        self.assertEqual(len(gold), 1)
        self.assertEqual(gold[0]["relation"], "supports")
        self.assertEqual(gold[0]["flag"], "majority")
        self.assertEqual(rep["majority"], 1)

    def test_unknown_handling(self):
        a = idx([{"id": "1", "unknown": True}])
        b = idx([{"id": "1", "unknown": True}])
        gold, _, _ = cs.consensus([a, b])
        self.assertEqual(gold[0]["relation"], "unknown")
        self.assertTrue(gold[0]["unknown"])

    def test_single_vote_below_min_agree_is_dispute(self):
        a = idx([{"id": "1", "label": "supports"}])
        b = idx([])  # item only in one sheet
        gold, dis, rep = cs.consensus([a, b])
        self.assertEqual(len(gold), 0)
        self.assertEqual(len(dis), 1)

    def test_passthrough_fields(self):
        a = idx([{"id": "1", "label": "supports", "claim": "說法", "evidence": "證據", "source_id": "s"}])
        b = idx([{"id": "1", "label": "supports"}])
        gold, _, _ = cs.consensus([a, b])
        self.assertEqual(gold[0]["claim"], "說法")
        self.assertEqual(gold[0]["evidence"], "證據")
        self.assertEqual(gold[0]["source_id"], "s")


class CliTest(unittest.TestCase):
    def _w(self, rows):
        fd, p = tempfile.mkstemp(suffix=".jsonl")
        with io.open(fd, "w", encoding="utf-8", newline="\n") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        return p

    def test_cli_end_to_end(self):
        a = self._w([{"id": "1", "label": "supports"}, {"id": "2", "label": "refutes"}])
        b = self._w([{"id": "1", "label": "supports"}, {"id": "2", "label": "supports"}])
        adj = self._w([{"id": "2", "label": "insufficient"}])
        d = tempfile.mkdtemp()
        out = os.path.join(d, "gold.jsonl"); dis = os.path.join(d, "dis.jsonl"); rep = os.path.join(d, "r.json")
        rc = cs.main(["--sheet", "A=" + a, "--sheet", "B=" + b, "--adjudicator", adj,
                      "--out", out, "--disputes", dis, "--report", rep])
        self.assertEqual(rc, 0)
        with io.open(out, encoding="utf-8") as fh:
            rows = [json.loads(l) for l in fh]
        self.assertEqual(len(rows), 2)  # id1 unanimous, id2 adjudicated

    def test_cli_lt_two_sheets_exit2(self):
        a = self._w([{"id": "1", "label": "supports"}])
        self.assertEqual(cs.main(["--sheet", "A=" + a, "--out", "x.jsonl"]), 2)

    def test_cli_bad_spec_exit2(self):
        a = self._w([{"id": "1", "label": "supports"}])
        self.assertEqual(cs.main(["--sheet", "nospec", "--sheet", "B=" + a, "--out", "x.jsonl"]), 2)


if __name__ == "__main__":
    unittest.main()
