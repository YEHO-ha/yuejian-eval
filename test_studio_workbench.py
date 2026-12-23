"""W04 Studio workbench tests. Run: python -m unittest test_studio_workbench."""
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))
from span_backend import char_span_prf  # noqa: E402
import studio_workbench as sw  # noqa: E402


def rel_fixture():
    samples = {
        "a": {"id": "a", "lang": "zh", "question": "q1", "answer": "SECRET_ANSWER_ONE",
              "evidence": [{"id": "E1", "text": "SECRET_EVIDENCE_ONE"}],
              "reference": {"relation": "supports"}},
        "b": {"id": "b", "lang": "yue", "question": "q2", "answer": "SECRET_ANSWER_TWO",
              "evidence": [{"id": "E1", "text": "SECRET_EVIDENCE_TWO"}],
              "reference": {"relation": "refutes"}},
        "c": {"id": "c", "lang": "zh", "question": "q3", "answer": "SECRET_ANSWER_THREE",
              "evidence": [{"id": "E1", "text": "SECRET_EVIDENCE_THREE"}],
              "reference": {"relation": "insufficient"}},
        "d": {"id": "d", "lang": "zh", "question": "q4", "answer": "SECRET_ANSWER_FOUR",
              "evidence": [{"id": "E1", "text": "SECRET_EVIDENCE_FOUR"}],
              "reference": {"relation": "refutes"}},
    }
    preds = {"a": {"status": "completed", "relation": "supports", "spans": [{"start": 1, "end": 3}]},
             "b": {"status": "completed", "relation": "insufficient", "spans": []},
             "c": {"status": "completed", "relation": "insufficient", "spans": []}}
    return samples, preds


class RelationMetricsTest(unittest.TestCase):
    def test_counts_and_scores(self):
        samples, preds = rel_fixture()
        m = sw.relation_metrics(samples, preds)
        self.assertEqual((m["n"], m["completed"], m["unknown"], m["failed"]), (4, 3, 1, 0))
        self.assertAlmostEqual(m["accuracy"], 2 / 4, places=4)          # a,c correct; b wrong; d missing
        self.assertAlmostEqual(m["per_class"]["supports"]["precision"], 1.0, places=4)
        self.assertAlmostEqual(m["per_class"]["supports"]["recall"], 1.0, places=4)
        self.assertEqual(m["confusion"]["refutes"]["insufficient"], 1)
        self.assertEqual(m["confusion"]["refutes"]["missing"], 1)

    def test_failed_status_not_scored_as_correct(self):
        samples = {"x": {"id": "x", "reference": {"relation": "supports"}}}
        m = sw.relation_metrics(samples, {"x": {"status": "failed", "reason": "boom"}})
        self.assertEqual(m["failed"], 1)
        self.assertEqual(m["accuracy"], 0.0)


class StressMetricsTest(unittest.TestCase):
    def test_uses_expected_probe_and_reports_category(self):
        pairs = [{"id": "p1", "category": "number", "expected_probe": "refutes"},
                 {"id": "p2", "category": "number", "expected_probe": "refutes"},
                 {"id": "p3", "category": "time", "expected_probe": "supports"}]
        probe = {"p1": {"relation": "refutes", "conf": .9},
                 "p2": {"relation": "supports", "conf": .8},
                 "p3": {"relation": "supports", "conf": .95}}
        m = sw.stress_metrics(pairs, probe)
        self.assertEqual(m["n"], 3)
        self.assertEqual(m["correct"], 2)
        self.assertAlmostEqual(m["accuracy"], 2 / 3, places=4)
        self.assertAlmostEqual(m["per_category"]["number"]["accuracy"], 0.5, places=4)
        self.assertAlmostEqual(m["per_category"]["time"]["accuracy"], 1.0, places=4)

    def test_missing_prediction_is_wrong_not_dropped(self):
        m = sw.stress_metrics([{"id": "p", "category": "t", "expected_probe": "supports"}], {})
        self.assertEqual((m["n"], m["correct"]), (1, 0))


class SanitizeTest(unittest.TestCase):
    def test_no_text_leaks(self):
        samples, preds = rel_fixture()
        span_rows = [{"id": "s1", "source": "number", "answer": "SECRET_SPAN_TEXT", "gold_spans": [[0, 3]]}]
        rep = sw.sanitize_report(samples, preds, span_rows, {"s1": {"status": "completed", "spans": [{"start": 0, "end": 2}]}})
        blob = json.dumps(rep, ensure_ascii=False)
        for secret in ("SECRET_ANSWER_ONE", "SECRET_EVIDENCE_ONE", "SECRET_SPAN_TEXT", "q1"):
            self.assertNotIn(secret, blob)
        self.assertEqual(rep["samples"][0]["answer_len"], len("SECRET_ANSWER_ONE"))
        self.assertEqual(rep["span_rows"][0]["pred_spans"], [[0, 2]])
        self.assertIn("已脱敏", rep["note"])

    def test_cli_sanitize_writes_file_with_hashes(self):
        samples, preds = rel_fixture()
        with tempfile.TemporaryDirectory() as td:
            sp = os.path.join(td, "s.jsonl")
            pp = os.path.join(td, "p.jsonl")
            out = os.path.join(td, "r.json")
            with open(sp, "w", encoding="utf-8") as fh:
                for r in samples.values():
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            with open(pp, "w", encoding="utf-8") as fh:
                for k, v in preds.items():
                    fh.write(json.dumps({"id": k, **v}, ensure_ascii=False) + "\n")
            sw.main(["x", "sanitize", "--samples", sp, "--preds", pp, "--out", out])
            with open(out, encoding="utf-8") as fh2:
                rep = json.load(fh2)
            self.assertEqual(len(rep["inputs"]["samples_sha256"]), 64)
            self.assertAlmostEqual(rep["relation_metrics"]["accuracy"], 0.5, places=4)


class HtmlTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = sw.build_payload()
        cls.td = tempfile.mkdtemp()
        cls.path = os.path.join(cls.td, "studio.html")
        sw.build_html(cls.payload, cls.path)
        with open(cls.path, encoding="utf-8") as fh:
            cls.html = fh.read()

    def test_offline_no_remote_refs(self):
        for bad in ("http://", "https://", "<script src", "<link ", "@import url"):
            self.assertNotIn(bad, self.html, bad)

    def test_payload_embedded_and_parses(self):
        m = re.search(r"const BUILTIN = (\{.*?\});\nconst MET", self.html, re.S)
        self.assertIsNotNone(m)
        data = json.loads(m.group(1))
        self.assertEqual(len(data["span"]["samples"]), 30)
        self.assertEqual(len(data["stress"]["pairs"]), 42)
        self.assertIn("provenance", data)

    def test_metrics_match_python(self):
        m = re.search(r"const MET = (\{.*?\});\nlet S", self.html, re.S)
        met = json.loads(m.group(1))
        self.assertAlmostEqual(met["span"]["f1"], self.payload["metrics"]["span"]["f1"], places=6)
        self.assertAlmostEqual(met["stress"]["accuracy"], self.payload["metrics"]["stress"]["accuracy"], places=6)

    def test_structure_markers(self):
        for marker in ("pane-overview", "pane-samples", "pane-stress", "pane-compare", "pane-export",
                       "highlight(", "buildReport()", "脱敏"):
            self.assertIn(marker, self.html)

    def test_span_metrics_equal_shared_impl(self):
        span_rows = self.payload["span"]["samples"]
        span_preds = self.payload["span"]["preds"]
        a = sw.char_span_prf(span_rows, span_preds)
        b = char_span_prf(span_rows, span_preds)
        self.assertEqual({k: a[k] for k in ("char_tp", "char_fp", "char_fn", "unknown", "failed")},
                         {k: b[k] for k in ("char_tp", "char_fp", "char_fn", "unknown", "failed")})


class StudioSpanPartialTest(unittest.TestCase):
    """W02 follow-up: Studio's span denominator must match char_span_prf for `partial` rows."""

    def _fixture(self):
        rows = [
            {"id": "p", "answer": "0123456789", "gold_spans": [[0, 4]]},   # partial, spans score
            {"id": "c", "answer": "abcdef", "gold_spans": [[1, 3]]},       # completed hit
            {"id": "f", "answer": "hello", "gold_spans": []},              # failed
            {"id": "u", "answer": "world", "gold_spans": []},              # unknown (absent)
            {"id": "n", "answer": "clean", "gold_spans": []},              # clean, false alarm
        ]
        preds = {
            "p": {"status": "partial", "spans": [{"start": 0, "end": 4}]},
            "c": {"status": "completed", "spans": [{"start": 1, "end": 3}]},
            "f": {"status": "failed", "reason": "boom", "spans": []},
            "n": {"status": "completed", "spans": [{"start": 0, "end": 2}]},
        }
        return rows, preds

    def test_js_mirror_equals_char_span_prf(self):
        rows, preds = self._fixture()
        a = sw.span_metrics_like_js(rows, preds)
        b = char_span_prf(rows, preds)
        for k in ("char_tp", "char_fp", "char_fn", "unknown", "failed", "partial",
                  "gold_unknown", "clean_rows", "clean_scored", "clean_false_alarm_rows"):
            self.assertEqual(a[k], b[k], k)
        for k in ("precision", "recall", "f1"):
            self.assertAlmostEqual(a[k], b[k], places=4)
        self.assertEqual(a["clean_false_alarm_rate"], b["clean_false_alarm_rate"])

    def test_js_mirror_equals_char_span_prf_on_null_and_clean_failed(self):
        # W02: null/missing gold = unknown (excluded); [] = clean; failed clean row must NOT dilute FPR.
        rows = [
            {"id": "a", "answer": "abcdef", "gold_spans": None, "source": "x"},
            {"id": "b", "answer": "abcdef", "gold_spans": [], "source": "x"},
            {"id": "c", "answer": "abcdef", "gold_spans": [], "source": "x"},
            {"id": "d", "answer": "abcdef"},                       # missing key -> unknown gold
        ]
        preds = {"a": {"status": "completed", "spans": [{"start": 0, "end": 2}]},
                 "b": {"status": "completed", "spans": [{"start": 0, "end": 1}]},
                 "c": {"status": "failed", "spans": []}}
        a = sw.span_metrics_like_js(rows, preds)
        b = char_span_prf(rows, preds)
        for k in ("char_tp", "char_fp", "char_fn", "unknown", "failed", "partial",
                  "gold_unknown", "clean_rows", "clean_scored", "clean_false_alarm_rows"):
            self.assertEqual(a[k], b[k], k)
        self.assertEqual(a["clean_false_alarm_rate"], b["clean_false_alarm_rate"])
        self.assertEqual(b["gold_unknown"], 2)
        self.assertEqual(b["clean_scored"], 1)
        self.assertEqual(b["clean_false_alarm_rate"], 1.0)   # 1/1 not 1/2

    def test_partial_is_scored_not_failed(self):
        rows, preds = self._fixture()
        m = sw.span_metrics_like_js(rows, preds)
        self.assertEqual(m["partial"], 1)
        self.assertEqual(m["failed"], 1)      # only the real failed row
        self.assertEqual(m["unknown"], 1)
        self.assertGreaterEqual(m["char_tp"], 4)  # partial row's 4 chars counted

    def test_html_span_metrics_scores_partial(self):
        payload = sw.build_payload()
        td = tempfile.mkdtemp()
        path = os.path.join(td, "studio.html")
        sw.build_html(payload, path)
        with open(path, encoding="utf-8") as fh:
            html = fh.read()
        self.assertIn('if (rec.status === "partial") partial++;', html)
        self.assertIn("partial, clean_rows", html)   # spanMetrics return includes partial
        self.assertIn("partial", payload["metrics"]["span"])

    def test_html_span_metrics_uses_codepoints(self):
        # W02: astral chars (emoji) need code-point indexing, not UTF-16 code units.
        sw.build_html(sw.build_payload(), os.path.join(tempfile.mkdtemp(), "studio.html"))
        td = tempfile.mkdtemp()
        path = os.path.join(td, "studio.html")
        sw.build_html(sw.build_payload(), path)
        with open(path, encoding="utf-8") as fh:
            html = fh.read()
        self.assertIn("const cps = Array.from(ans)", html)
        self.assertIn("cps.slice(sp.start, sp.end).join", html)
        self.assertIn("sp.end<=cps.length", html)


class PackagedDemoDataTest(unittest.TestCase):
    """The wheel ships only tools/data (span_w02 + stress_w03); those copies must not drift."""

    FILES = [("span_w02", "spans_w02_samples.jsonl"), ("span_w02", "w02_h0_preds.jsonl"),
             ("span_w02", "prompt_qa_prompt_cn.txt"),
             ("stress_w03", "stress_w03_pairs.jsonl"), ("stress_w03", "w03_probe_preds.jsonl"),
             ("stress_tasks", "task_pairs.jsonl"), ("stress_tasks", "task_preds_g25s17.jsonl"),
             ("stress_tasks", "task_score_g25s17.json"),
             ("stress_tasks", "task_pairs_real.jsonl"), ("stress_tasks", "task_preds_real_g25s17.jsonl"),
             ("stress_tasks", "task_real_score_g25s17.json")]

    def test_copies_identical_to_repo_examples(self):
        for sub, name in self.FILES:
            a = os.path.join(HERE, "examples", sub, name)
            b = os.path.join(HERE, "tools", "data", sub, name)
            self.assertTrue(os.path.exists(b), b)
            with open(a, "rb") as fh:
                da = fh.read()
            with open(b, "rb") as fh:
                db = fh.read()
            self.assertEqual(da, db, "packaged copy drifted: %s/%s" % (sub, name))

    def test_build_payload_from_packaged_dir_only(self):
        payload = sw.build_payload(os.path.join(HERE, "tools", "data"))
        self.assertEqual(len(payload["span"]["samples"]), 30)
        self.assertEqual(len(payload["stress"]["pairs"]), 42)
        self.assertAlmostEqual(payload["metrics"]["span"]["f1"], 0.8676, places=4)
        self.assertAlmostEqual(payload["metrics"]["stress"]["accuracy"], 39 / 42, places=4)

    def test_env_var_resolution(self):
        import span_backend as sbm
        old = os.environ.get("YUEJIAN_EXAMPLES")
        try:
            os.environ["YUEJIAN_EXAMPLES"] = os.path.join(HERE, "examples")
            self.assertEqual(os.path.realpath(sbm.find_examples_root()),
                             os.path.realpath(os.path.join(HERE, "examples")))
        finally:
            if old is None:
                os.environ.pop("YUEJIAN_EXAMPLES", None)
            else:
                os.environ["YUEJIAN_EXAMPLES"] = old


if __name__ == "__main__":
    unittest.main()
