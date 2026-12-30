import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from yuejian_eval import audit, compare, evaluate
from yuejian_eval.__main__ import report

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/examples.jsonl"


class Evaluation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rows = [json.loads(s) for s in DATA.read_text(encoding="utf-8").splitlines()]
        self.pred = [{"id": row["id"], "status": "completed",
                      "relation": row["reference"]["relation"],
                      "spans": copy.deepcopy(row["reference"]["spans"])} for row in self.rows]

    def write(self, rows, name="run"):
        path = self.root / name
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        return path

    def test_perfect_reordered(self):
        result = evaluate(DATA, self.write(reversed(self.pred)))
        for s in (result["overall"], *result["languages"].values()):
            for key in ("coverage", "character_f1", "macro_f1", "accuracy_completed"):
                self.assertEqual(s[key], 1)

    def test_swap(self):
        runs = self.root / "demo"
        subprocess.run([sys.executable, ROOT / "tools/demo.py", runs], check=True)
        result = compare(DATA, runs / "before.jsonl", runs / "after.jsonl")
        self.assertEqual(result["changes"], dict(fixed=1, regression=1, kept_correct=31, incomplete=3))
        for k in ("before", "after"):
            s = result[k]["overall"]
            self.assertEqual([s[x] for x in ("correct", "completed", "failed", "abstained", "missing")],
                             [32, 33, 1, 1, 1])

    def test_all_missing(self):
        s = evaluate(DATA, self.write([]))["overall"]
        self.assertEqual((s["missing"], s["coverage"], s["support_unfinished"]), (36, 0, 12))
        for key in ("accuracy_completed", "character_f1", "macro_f1"):
            self.assertIsNone(s[key])

    def test_missing_class(self):
        s = evaluate(DATA, self.write(self.pred[:2]))["overall"]
        self.assertIsNone(s["macro_f1"])

    def test_span_union(self):
        self.pred[1]["spans"].append({"start": 2, "end": 3, "text": "三"})
        self.assertEqual(evaluate(DATA, self.write(self.pred))["overall"]["character_f1"], 1)

    def test_partial_overlap(self):
        self.pred[1]["spans"] = [{"start": 2, "end": 3, "text": "三"}]
        s = evaluate(DATA, self.write(self.pred[1:2]))["overall"]
        self.assertAlmostEqual(s["character_f1"], 2 / 3)

    def test_false_highlight(self):
        self.pred[0]["spans"] = self.pred[1]["spans"]
        s = evaluate(DATA, self.write(self.pred))["overall"]
        self.assertEqual(s["support_false_highlight_rate"], 1 / 12)

    def test_bad_offsets(self):
        for start in (True, -1, 3, 2.0):
            self.pred[1]["spans"][0]["start"] = start
            with self.assertRaisesRegex(ValueError, "line 2"):
                evaluate(DATA, self.write(self.pred))

    def test_bad_citation(self):
        self.rows[0]["reference"]["evidence_ids"] = ["bad"]
        with self.assertRaisesRegex(ValueError, "citations"):
            audit(self.write(self.rows))

    def test_split(self):
        for r in self.rows:
            r["split"] = "train"
        self.assertEqual(audit(self.write(self.rows))["total"], 36)
        self.rows[0]["split"] = "test"
        with self.assertRaisesRegex(ValueError, "crosses"):
            audit(self.write(self.rows))

    def test_invalid_predictions(self):
        for item in ({"id": "other"}, self.pred[0], dict(self.pred[1], status="failed"),
                     dict(self.pred[1], relation="unknown"), dict(self.pred[1], spans=None)):
            with self.assertRaises(ValueError):
                evaluate(DATA, self.write([self.pred[0], item]))

    def test_bad_json(self):
        for raw in (b'{"id":"x","id":"y"}', b'{"id":NaN}', b'\xff', b''):
            path = self.root / "invalid"
            path.write_bytes(raw)
            with self.assertRaises(ValueError):
                audit(path)

    def test_report(self):
        self.rows[0]["id"] = "<script>alert(1)</script>"
        blank = self.write([])
        html = report(compare(self.write(self.rows, "data"), blank, blank))
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn(self.rows[0]["answer"], html)

    def test_no_clobber(self):
        path = self.write([])
        cmd = [sys.executable, "-m", "yuejian_eval", "compare", DATA, path, path,
               "--html", path]
        result = subprocess.run(cmd, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"already exists", result.stderr)
        self.assertEqual(path.read_bytes(), b"")

