"""Tests for tools/gen_judge_eval.py (generative-LLM / any-predictor evidence-judge evaluation). ML-free core."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import gen_judge_eval as gj  # noqa: E402


class PureCoreTest(unittest.TestCase):
    def test_norm_label(self):
        self.assertEqual(gj.norm_label("supports"), "supports")
        self.assertEqual(gj.norm_label("REFUTES"), "refutes")
        self.assertEqual(gj.norm_label("insufficient"), "insufficient")
        self.assertEqual(gj.norm_label("ins"), "insufficient")
        self.assertIsNone(gj.norm_label("whatever"))

    def test_parse_pick(self):
        self.assertEqual(gj.parse_pick('{"pick": 2}'), 2)
        self.assertEqual(gj.parse_pick("pick:4"), 4)
        self.assertEqual(gj.parse_pick("候选 3"), 3)
        self.assertIsNone(gj.parse_pick("nope"))

    def test_macro_f1_perfect_and_zero(self):
        m = gj.macro_f1([("supports", "supports"), ("refutes", "refutes"), ("insufficient", "insufficient")])
        self.assertEqual(m["macroF1"], 1.0)
        self.assertEqual(m["acc"], 1.0)
        z = gj.macro_f1([("supports", "refutes"), ("refutes", "insufficient"), ("insufficient", "supports")])
        self.assertEqual(z["macroF1"], 0.0)
        self.assertEqual(z["acc"], 0.0)

    def test_macro_f1_partial_known(self):
        pairs = [("supports", "supports"), ("refutes", "refutes"), ("insufficient", "refutes")]
        m = gj.macro_f1(pairs)
        self.assertAlmostEqual(m["acc"], 0.6667, places=3)
        self.assertAlmostEqual(m["macroF1"], 0.5556, places=3)
        self.assertEqual(m["gold_dist"], {"supports": 1, "refutes": 1, "insufficient": 1})

    def test_build_prompts(self):
        rp = gj.build_relation_prompt("CLAIMX", "EVIDX")
        self.assertIn("CLAIMX", rp)
        self.assertIn("EVIDX", rp)
        self.assertIn("supports", rp)
        sp = gj.build_select_prompt("C", ["t-zero", "t-one"])
        self.assertIn("候选0", sp)
        self.assertIn("t-one", sp)

    def test_module_has_hf_backend_but_lazy(self):
        # make_hf_predictor must exist; importing the module must not require torch at import time
        self.assertTrue(callable(gj.make_hf_predictor))


class EvaluatorTest(unittest.TestCase):
    def _rel(self):
        return [{"id": "a", "claim": "c1", "evidence": "e1", "gold": "supports"},
                {"id": "b", "claim": "c2", "evidence": "e2", "gold": "refutes"}]

    def test_relation_perfect_stub(self):
        recs = self._rel()
        tbl = {gj.build_relation_prompt(r["claim"], r["evidence"]): '{"relation":"%s"}' % r["gold"] for r in recs}
        rep = gj.evaluate_relation(recs, lambda p: tbl[p])["report"]
        self.assertEqual(rep["macroF1"], 1.0)
        self.assertEqual(rep["failures"], 0)

    def test_relation_raising_is_failure_not_correct(self):
        def boom(p):
            raise RuntimeError("model down")
        rep = gj.evaluate_relation(self._rel(), boom)["report"]
        self.assertEqual(rep["failures"], 2)
        self.assertEqual(rep["acc"], 0.0)

    def test_relation_empty_is_failure(self):
        rep = gj.evaluate_relation(self._rel(), lambda p: "   ")["report"]
        self.assertEqual(rep["failures"], 2)
        self.assertEqual(rep["acc"], 0.0)

    def _sel(self):
        return [{"id": "s", "claim": "c", "gold": "supports",
                 "candidates": [{"text": "right", "correct": True}, {"text": "wrong", "correct": False}]}]

    def test_select_correct(self):
        rep = gj.evaluate_select(self._sel(), lambda p: '{"pick":0}', shuffle=False)["report"]
        self.assertEqual(rep["selector_acc"], 1.0)
        self.assertEqual(rep["errors"], 0)

    def test_select_wrong_index(self):
        rep = gj.evaluate_select(self._sel(), lambda p: '{"pick":1}', shuffle=False)["report"]
        self.assertEqual(rep["selector_acc"], 0.0)

    def test_select_unparseable_is_error(self):
        rep = gj.evaluate_select(self._sel(), lambda p: "garbage", shuffle=False)["report"]
        self.assertEqual(rep["selector_acc"], 0.0)
        self.assertEqual(rep["errors"], 1)


class CliTest(unittest.TestCase):
    def _run(self, args):
        return subprocess.run([sys.executable, os.path.join(HERE, "tools", "gen_judge_eval.py")] + args,
                              capture_output=True, text=True)

    def test_self_test_cli(self):
        r = self._run(["--self-test"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("SELF_TEST OK", r.stdout)

    def test_demo_relation_cli(self):
        r = self._run(["--demo", "--task", "relation"])
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(rep["task"], "relation")
        self.assertIn("macroF1", rep)

    def test_demo_select_cli(self):
        r = self._run(["--demo", "--task", "select"])
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(rep["task"], "select")
        self.assertIn("selector_acc", rep)

    def test_missing_input_returns_2(self):
        r = self._run([])
        self.assertEqual(r.returncode, 2)

    def test_real_data_without_model_returns_2(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "d.jsonl")
        with open(p, "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "a", "claim": "c", "evidence": "e", "gold": "supports"}, ensure_ascii=False) + "\n")
        r = self._run(["--task", "relation", "--data", p])
        self.assertEqual(r.returncode, 2)

    def test_out_file_written_with_model_stub_via_module(self):
        # exercise the file->evaluate path without a real model by calling the evaluator directly
        d = tempfile.mkdtemp()
        p = os.path.join(d, "d.jsonl")
        recs = [{"id": "a", "claim": "c", "evidence": "e", "gold": "supports"}]
        with open(p, "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        tbl = {gj.build_relation_prompt(r["claim"], r["evidence"]): '{"relation":"supports"}' for r in recs}
        out = gj.evaluate_relation(recs, lambda q: tbl[q])
        op = os.path.join(d, "o.json")
        with open(op, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        self.assertTrue(os.path.exists(op))
        self.assertEqual(json.load(open(op, encoding="utf-8"))["report"]["macroF1"], 1.0)


class SpanTest(unittest.TestCase):
    def test_char_span_prf(self):
        self.assertEqual(gj.char_span_prf([[2, 5]], [[2, 5]], 10)["F1"], 1.0)
        r = gj.char_span_prf([[2, 5]], [[3, 5]], 10)
        self.assertEqual(r["P"], 1.0)
        self.assertEqual(r["fn"], 1)
        self.assertEqual(gj.char_span_prf([], [], 10)["F1"], 1.0)
        self.assertEqual(gj.char_span_prf([[1, 3]], [], 10)["F1"], 0.0)

    def test_locate_parse_merge(self):
        self.assertEqual(gj.locate_quote("abcdabcd", "bc"), [(1, 3), (5, 7)])
        self.assertEqual(gj.locate_quote("abc", "zz"), [])
        ans = "2021年人口约960万"
        self.assertEqual(gj.parse_span_output("无误", ans), [])
        i0 = ans.find("960万")
        self.assertEqual(gj.parse_span_output("960万", ans), [(i0, i0 + len("960万"))])
        self.assertEqual(gj.merge_spans([(1, 3), (2, 5), (8, 9)]), [(1, 5), (8, 9)])

    def test_evaluate_span_and_raise(self):
        recs = [{"id": "a", "answer": "xy12", "context": ["xy12"], "gold_spans": [[2, 4]]},
                {"id": "b", "answer": "noerr", "context": ["noerr"], "gold_spans": []}]
        rep = gj.evaluate_span(recs, lambda p: ("12" if "xy12" in p else "无误"))["report"]
        self.assertEqual(rep["char_F1"], 1.0)
        self.assertEqual(rep["failures"], 0)
        self.assertEqual(rep["rows_with_gold"], 1)

        def boom(p):
            raise RuntimeError("x")
        rep = gj.evaluate_span(recs, boom)["report"]
        self.assertEqual(rep["failures"], 2)
        self.assertEqual(rep["char_F1"], 0.0)

    def test_cli_demo_span_html(self):
        d = tempfile.mkdtemp()
        hp = os.path.join(d, "sp.html")
        r = subprocess.run([sys.executable, os.path.join(HERE, "tools", "gen_judge_eval.py"),
                            "--demo", "--task", "span", "--html", hp],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        html = open(hp, encoding="utf-8").read()
        self.assertIn("<svg", html)
        self.assertIn("span localization", html)

    def test_difflib_spans(self):
        self.assertEqual(gj.difflib_spans("abcXdef", "abcdef"), [(3, 4)])
        self.assertEqual(gj.difflib_spans("abc", "abc"), [])
        self.assertEqual(gj.pick_ref("a", ["b", "a"]), "b")

    def test_span_baseline_difflib_on_shipped_data(self):
        # offline, no model: shipped real Cantonese val_slice sample reproduces the documented baseline
        path = os.path.join(HERE, "examples", "data", "span_valslice_150.jsonl")
        recs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
        rep = gj.evaluate_span(recs, None, baseline="difflib")["report"]
        self.assertEqual(rep["n"], 150)
        self.assertEqual(rep["baseline"], "difflib")
        self.assertAlmostEqual(rep["char_F1"], 0.3325, places=3)

    def test_cli_span_baseline_no_model(self):
        d = tempfile.mkdtemp()
        op = os.path.join(d, "b.json")
        r = subprocess.run([sys.executable, os.path.join(HERE, "tools", "gen_judge_eval.py"),
                            "--task", "span", "--baseline", "difflib",
                            "--data", os.path.join(HERE, "examples", "data", "span_valslice_150.jsonl"),
                            "--out", op],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.load(open(op, encoding="utf-8"))["report"]
        self.assertEqual(rep["baseline"], "difflib")
        self.assertAlmostEqual(rep["char_F1"], 0.3325, places=3)


class HtmlReportTest(unittest.TestCase):
    def test_render_relation_html(self):
        preds = [{"gold": "supports", "pred": "supports"},
                 {"gold": "refutes", "pred": "insufficient"},
                 {"gold": "insufficient", "pred": "insufficient"}]
        rep = gj.macro_f1([(gj.norm_label(p["gold"]), gj.norm_label(p["pred"])) for p in preds])
        rep["task"] = "relation"
        rep["failures"] = 0
        html = gj.render_html(rep, preds)
        self.assertIn("<svg", html)
        self.assertIn("macro-F1", html)
        self.assertIn("confusion", html)
        self.assertIn("<!doctype html>", html)

    def test_render_select_html(self):
        rep = {"task": "select", "selector_acc": 0.5, "n": 4, "correct": 2, "errors": 0}
        html = gj.render_html(rep, [])
        self.assertIn("<svg", html)
        self.assertIn("selector_acc", html)

    def test_cli_demo_writes_html(self):
        d = tempfile.mkdtemp()
        hp = os.path.join(d, "r.html")
        r = subprocess.run([sys.executable, os.path.join(HERE, "tools", "gen_judge_eval.py"),
                            "--demo", "--task", "relation", "--html", hp],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(hp))
        self.assertIn("<svg", open(hp, encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
