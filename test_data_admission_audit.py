import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import data_admission_audit as da  # noqa: E402


def r(i, **kw):
    base = {"id": i, "group": "g%s" % i, "char_reference": [1, None],
            "reference_quality": "trusted", "answer": "ok", "context": ["ev"]}
    base.update(kw)
    return base


class CleanTest(unittest.TestCase):
    def test_clean_pass(self):
        rep = da.audit([r(i) for i in range(5)])
        self.assertEqual(rep["blocker_rows"], 0)
        self.assertFalse(rep["blocked"] if "blocked" in rep else rep["blocker_rows"] > 0)


class DetectorsTest(unittest.TestCase):
    def test_invalid_label(self):
        rep = da.audit([r(0, char_reference=[1, 2])])
        self.assertEqual(rep["counts"].get("invalid_label"), 1)

    def test_duplicate_id(self):
        rep = da.audit([r(0), r(0)])
        self.assertEqual(rep["counts"].get("duplicate"), 1)

    def test_cross_group(self):
        a = r(0, input_sha256="SAME", group="gA")
        b = r(1, input_sha256="SAME", group="gB")
        rep = da.audit([a, b])
        self.assertEqual(rep["counts"].get("cross_group"), 1)

    def test_no_answer(self):
        rep = da.audit([r(0, answer="", context=[])])
        self.assertEqual(rep["counts"].get("no_answer"), 1)

    def test_unknown_as_negative(self):
        rep = da.audit([r(0, char_reference=[1, 0], reference_quality="trusted")])
        self.assertEqual(rep["counts"].get("unknown_as_negative"), 1)

    def test_verified_negative_not_flagged(self):
        rep = da.audit([r(0, char_reference=[0, 0], reference_quality="verified_negative")])
        self.assertNotIn("unknown_as_negative", rep["counts"])

    def test_unmapped_source(self):
        rep = da.audit([r(0, source="Mystery")], known_sources={"MARCO"})
        self.assertEqual(rep["counts"].get("unmapped_source"), 1)

    def test_historical_exclusion(self):
        rep = da.audit([r(0)], ex_ids={0})
        self.assertEqual(rep["counts"].get("historical_exclusion"), 1)

    def test_multi_file_exclusion_union(self):
        with tempfile.TemporaryDirectory() as d:
            j = os.path.join(d, "a1.json")
            with open(j, "w", encoding="utf-8") as f:
                json.dump({"excluded_ids": ["x1"], "excluded_groups": ["gg1"]}, f)
            jl = os.path.join(d, "a2.jsonl")
            with open(jl, "w", encoding="utf-8") as f:
                f.write(json.dumps({"id": "x2"}) + "\n")
            ids, groups = da.load_exclusions([j, jl])
            self.assertEqual(ids, {"x1", "x2"})
            self.assertEqual(groups, {"gg1"})
            # a row hitting the second-file id is flagged
            rep = da.audit([r(0, id="x2")], ids, groups)
            self.assertEqual(rep["counts"].get("historical_exclusion"), 1)


class ReadinessTest(unittest.TestCase):
    def test_verified_negative_count(self):
        rows = [r(0, char_reference=[0, 0], reference_quality="verified_negative"),
                r(1, char_reference=[0, None], reference_quality="verified_negative"),
                r(2, char_reference=[1, None])]
        rep = da.audit(rows)
        self.assertEqual(rep["verified_negative"], 1)  # only fully-observed all-0

    def test_require_verified_normal_and_min_total(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.jsonl")
            with open(p, "w", encoding="utf-8") as f:
                for i in range(3):
                    f.write(json.dumps(r(i, char_reference=[1, None])) + "\n")
            out = os.path.join(d, "r.json")
            rc = da.main(["--data", p, "--require-verified-normal", "5", "--min-total", "40000", "--out", out])
            self.assertEqual(rc, 1)
            rep = json.load(open(out, encoding="utf-8"))
            self.assertIn("insufficient_verified_normal", rep["dataset_issues"])
            self.assertIn("below_min_total", rep["dataset_issues"])
            self.assertTrue(rep["blocked"])


class SpanAnswerInContextTest(unittest.TestCase):
    def test_span_answer_in_context_flags_unknown_as_normal(self):
        rows = [
            {"id": "a", "spans": [], "answer": "foo", "context": "xx foo yy"},        # verified normal
            {"id": "b", "spans": [], "answer": "I am unable to", "context": "xx yy"},  # unknown_as_normal
            {"id": "c", "spans": [{"start": 0, "end": 2}], "answer": "foo", "context": "foo"},  # positive -> skip
        ]
        rep = da.audit(rows, require_answer_in_context=True)
        self.assertEqual(rep["verified_normal_span"], 1)
        self.assertEqual(rep["counts"].get("unknown_as_normal"), 1)
        # off by default: no such flag
        rep2 = da.audit(rows)
        self.assertIsNone(rep2["counts"].get("unknown_as_normal"))
        self.assertEqual(rep2["verified_normal_span"], 0)

    def test_cli_span_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.jsonl")
            with open(p, "w", encoding="utf-8") as f:
                f.write(json.dumps({"id": "b", "spans": [], "answer": "no", "context": "x"}) + "\n")
            out = os.path.join(d, "r.json")
            rc = da.main(["--data", p, "--require-answer-in-context", "--out", out])
            self.assertEqual(rc, 1)
            rep = json.load(open(out, encoding="utf-8"))
            self.assertEqual(rep["counts"].get("unknown_as_normal"), 1)
            self.assertTrue(rep["blocked"])


class CliTest(unittest.TestCase):
    def test_cli_blocked_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.jsonl")
            with open(p, "w", encoding="utf-8") as f:
                f.write(json.dumps(r(0)) + "\n" + json.dumps(r(0)) + "\n")
            out = os.path.join(d, "rep.json")
            rc = da.main(["--data", p, "--out", out])
            self.assertEqual(rc, 1)  # duplicate blocks
            rep = json.load(open(out, encoding="utf-8"))
            self.assertTrue(rep["blocked"])
            self.assertEqual(rep["n"], 2)
            self.assertEqual(da.main(["--data", os.path.join(d, "nope.jsonl")]), 2)

    def test_cli_clean_exit0(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "clean.jsonl")
            with open(p, "w", encoding="utf-8") as f:
                for i in range(3):
                    f.write(json.dumps(r(i)) + "\n")
            self.assertEqual(da.main(["--data", p]), 0)


if __name__ == "__main__":
    unittest.main()
