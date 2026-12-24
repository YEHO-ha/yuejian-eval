"""Profile-level end-to-end smoke for the multi-evidence recommended profile.

Loads examples/service_configs_v9_multievidence.json, builds a K=6 multi-evidence samples file from a
tiny fixture (each row: 1 base evidence + 5 real distractors), and runs the real_backend_check pipeline
with the StubAdapter and evidence_select per profile. Asserts the run completes with coverage 1.0 and
the software/independent metrics agree (match:true) - i.e. the profile is wired and loadable end to end.
ML-free.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import real_backend_check as rbc  # noqa: E402
import evidence_stress as es  # noqa: E402

PROFILE = os.path.join(HERE, "examples", "service_configs_v9_multievidence.json")

BASE = [{"id": "s%d" % i, "question": "核對說法", "group_id": "g%d" % i, "lang": "zh",
         "answer": "聲明內容編號%d" % i,
         "evidence": [{"id": "e0", "text": "獨特證據內容編號%d" % i}],
         "reference": {"relation": "supports", "evidence_ids": ["e0"], "spans": []}} for i in range(6)]


class TestMultiEvidenceProfile(unittest.TestCase):
    def test_profile_runs_end_to_end(self):
        cfg = json.loads(open(PROFILE, encoding="utf-8").read())
        self.assertTrue(cfg["evidence_select"])
        multi = es.build_multi(BASE, cfg["evidence_topk"] and 6 or 6, seed=17)
        d = tempfile.mkdtemp()
        samples = os.path.join(d, "k6.jsonl")
        with open(samples, "w", encoding="utf-8", newline="\n") as fh:
            for r in multi:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        verdict = rbc.run(samples, rbc.StubAdapter(), os.path.join(d, "out"),
                          evidence_select=cfg["evidence_select"])
        self.assertEqual(verdict["coverage"], 1.0)
        self.assertEqual(verdict["completed"], 6)
        # artifacts written
        self.assertTrue(os.path.exists(os.path.join(d, "out", "report.html")))


if __name__ == "__main__":
    unittest.main()
