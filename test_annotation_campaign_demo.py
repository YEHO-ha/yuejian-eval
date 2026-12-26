"""Runs the examples/annotation_campaign_demo end-to-end through the real tools and asserts the
documented results, so the showcased pipeline is CI-proven (not just a README claim)."""
import io
import json
import os
import unittest

import tools.source_screen as ss
import tools.consensus as cs

DEMO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "examples", "annotation_campaign_demo")


def _load(name):
    rows = []
    with io.open(os.path.join(DEMO, name), encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


class AnnotationCampaignDemoTest(unittest.TestCase):
    def test_screen_hk_drops_short_and_nolicense(self):
        m = ss.parse_map("id=record_id,claim=payload.text,group=task,license=license_recorded")
        cand, rep = ss.build(_load("raw_hk.jsonl"), m, source_name="demo_hk", min_len=10,
                             drop_flags_field="quality_flags", require_license=True)
        self.assertEqual(len(cand), 2)
        self.assertEqual({c["id"] for c in cand}, {"hk1", "hk2"})

    def test_screen_nli_pairs(self):
        m = ss.parse_map("id=id,claim=hypothesis,evidence=premise,label=label")
        cand, rep = ss.build(_load("raw_nli.jsonl"), m, source_name="demo_nli", min_len=5)
        self.assertEqual(len(cand), 4)
        self.assertTrue(all(c["evidence"] for c in cand))

    def test_consensus_produces_expected_gold(self):
        idx = lambda rows: {r["id"]: r for r in rows}  # noqa: E731
        sheets = [idx(_load("sheet_alice.jsonl")), idx(_load("sheet_bob.jsonl"))]
        adj = idx(_load("sheet_adjudicator.jsonl"))
        gold, disputes, rep = cs.consensus(sheets, adjudicator=adj)
        self.assertEqual(len(gold), 4)
        self.assertEqual(len(disputes), 0)
        by = {g["id"]: g for g in gold}
        self.assertEqual(by["n1"]["relation"], "supports")
        self.assertEqual(by["n1"]["adjudicated_by"], "consensus")
        self.assertEqual(by["n2"]["relation"], "insufficient")
        self.assertEqual(by["n2"]["adjudicated_by"], "adjudicator")
        self.assertEqual(by["n3"]["relation"], "supports")
        self.assertEqual(by["n4"]["adjudicated_by"], "adjudicator")


if __name__ == "__main__":
    unittest.main()
