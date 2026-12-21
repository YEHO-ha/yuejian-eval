"""A1 edge-case tests for the frozen v0.1 contract. Run: python -m unittest test_edges."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import yuejian_eval as y


def write(directory, name, rows):
    p = Path(directory) / name
    p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    return p


def base_sample(**over):
    row = {"id": "s1", "question": "几点开始？", "answer": "三点开始。",
           "group_id": "g", "lang": "zh", "evidence": [],
           "reference": {"relation": "insufficient", "evidence_ids": [], "spans": []}}
    row.update(over)
    return row


class Edges(unittest.TestCase):
    def test_empty_file(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "e.jsonl"
            p.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError):
                y.load(p)

    def test_nan_rejected(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "n.jsonl"
            p.write_text('{"id":"a","question":"q","answer":"a","group_id":"g","lang":"zh","evidence":[],"score":NaN}\n',
                         encoding="utf-8")
            with self.assertRaises(ValueError):
                y.load(p)

    def test_emoji_offsets(self):
        answer = "看😀開始"  # codepoints: 看0 😀1 開2 始3, len 4
        row = base_sample(answer=answer,
                          evidence=[{"id": "E1", "text": "看😀開始"}],
                          reference={"relation": "refutes", "evidence_ids": ["E1"],
                                     "spans": [{"start": 2, "end": 4, "text": "開始"}]})
        with TemporaryDirectory() as d:
            p = write(d, "ok.jsonl", [row])
            loaded = y.load(p)
            self.assertEqual(loaded["s1"]["reference"]["spans"][0]["text"], "開始")
            bad = json.loads(json.dumps(row))
            bad["reference"]["spans"][0] = {"start": 1, "end": 4, "text": "😀開始"}  # valid actually
            # now break it
            bad["reference"]["spans"][0] = {"start": 1, "end": 5, "text": "😀開始"}
            p2 = write(d, "bad.jsonl", [bad])
            with self.assertRaises(ValueError):
                y.load(p2)

    def test_combining_char(self):
        answer = "e\u0301cole"  # e + combining acute, then cole
        row = base_sample(answer=answer,
                          evidence=[{"id": "E1", "text": "ecole"}],
                          reference={"relation": "refutes", "evidence_ids": ["E1"],
                                     "spans": [{"start": 0, "end": 2, "text": "e\u0301"}]})
        with TemporaryDirectory() as d:
            p = write(d, "c.jsonl", [row])
            self.assertIn("s1", y.load(p))

    def test_empty_evidence_ok(self):
        with TemporaryDirectory() as d:
            p = write(d, "ev.jsonl", [base_sample()])
            self.assertIn("s1", y.load(p))

    def test_out_of_range_span(self):
        row = base_sample(answer="abc",
                          evidence=[{"id": "E1", "text": "abc"}],
                          reference={"relation": "refutes", "evidence_ids": ["E1"],
                                     "spans": [{"start": 0, "end": 9, "text": "abc"}]})
        with TemporaryDirectory() as d:
            p = write(d, "o.jsonl", [row])
            with self.assertRaises(ValueError):
                y.load(p)

    def test_partial_status(self):
        with TemporaryDirectory() as d:
            s = write(d, "s.jsonl", [base_sample()])
            samples = y.load(s)
            pred = write(d, "p.jsonl", [{"id": "s1", "status": "partial", "reason": "timeout mid"}])
            predictions = y.load(pred, samples)
            self.assertEqual(predictions["s1"]["status"], "partial")
            r = y.evaluate(samples, predictions)
            self.assertEqual(r["status"].get("partial"), 1)

    def test_partial_requires_reason(self):
        with TemporaryDirectory() as d:
            s = write(d, "s.jsonl", [base_sample()])
            samples = y.load(s)
            pred = write(d, "p.jsonl", [{"id": "s1", "status": "partial"}])
            with self.assertRaises(ValueError):
                y.load(pred, samples)

    def test_missing_vs_failed(self):
        with TemporaryDirectory() as d:
            s = write(d, "s.jsonl", [base_sample(id="a"), base_sample(id="b")])
            samples = y.load(s)
            pred = write(d, "p.jsonl", [{"id": "a", "status": "failed", "reason": "boom"}])
            predictions = y.load(pred, samples)
            r = y.evaluate(samples, predictions)
            self.assertEqual(r["status"].get("failed"), 1)
            self.assertEqual(r["status"].get("missing"), 1)

    def test_positions_union_overlap(self):
        rec = {"spans": [{"start": 0, "end": 3, "text": "abc"},
                         {"start": 2, "end": 5, "text": "cde"}]}
        self.assertEqual(y.positions(rec), {0, 1, 2, 3, 4})

    def test_fingerprint_deterministic(self):
        with TemporaryDirectory() as d:
            p = write(d, "s.jsonl", [base_sample()])
            samples = y.load(p)
            f1 = y.fingerprint(samples, config={"model": "m", "prompt": "v1"})
            f2 = y.fingerprint(samples, config={"model": "m", "prompt": "v1"})
            self.assertEqual(f1, f2)
            for key in ("input_hash", "reference_hash", "group_manifest", "config_hash", "run_id", "schema_version"):
                self.assertIn(key, f1)
            self.assertEqual(f1["schema_version"], y.SCHEMA_VERSION)
            f3 = y.fingerprint(samples, config={"model": "m", "prompt": "v2"})
            self.assertNotEqual(f1["run_id"], f3["run_id"])

    def test_plan_cli(self):
        here = Path(__file__).resolve().parent
        out = subprocess.run([sys.executable, "yuejian_eval.py", "data/examples.jsonl", "--plan"],
                             cwd=here, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["n"], 36)
        self.assertIn("run_id", data["plan"])


if __name__ == "__main__":
    unittest.main()
