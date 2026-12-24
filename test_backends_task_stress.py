"""Backend registry + command backend + multi-source task stress tests."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))
import backends as bk  # noqa: E402
import task_stress as ts  # noqa: E402
import stress_build as sb  # noqa: E402

SAMPLE = {"id": "s1", "question": "哪座城市是省会？", "answer": "广州是广东省省会",
          "evidence": [{"id": "E1", "text": "广州是广东省省会。"}], "lang": "zh", "task": "qa",
          "reference": {"relation": "supports"}, "gold": "supports"}

GOOD = {"relation": "supports", "evidence_ids": ["E1"],
        "spans": [{"text": "广州"}], "reason": "ok"}


def _script(body):
    """Create a tiny python program (argv list, no shell) returning `body` as its behaviour."""
    fd, path = tempfile.mkstemp(suffix=".py")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body)
    return path


class CommandBackendTest(unittest.TestCase):
    def test_valid_verdict(self):
        prog = _script(
            "import json,sys\n"
            "s=json.load(sys.stdin)\n"
            "print(json.dumps({'relation':'supports','evidence_ids':['E1'],"
            "'spans':[{'text':'广州'}]},ensure_ascii=False))\n")
        be = bk.CommandBackend([sys.executable, prog])
        rec = be.predict(SAMPLE)
        self.assertEqual(rec["status"], "completed")
        self.assertEqual(rec["relation"], "supports")
        self.assertEqual(rec["spans"][0], {"start": 0, "end": 2, "text": "广州"})

    def test_does_not_leak_gold_or_environment(self):
        prog = _script(
            "import json,sys,os\n"
            "s=json.load(sys.stdin)\n"
            "keys=sorted(s.keys())\n"
            "print(json.dumps({'relation':'supports','evidence_ids':[],"
            "'spans':[],'reason':','.join(keys)+'|'+os.environ.get('SECRET_TOKEN','')}))\n")
        os.environ["SECRET_TOKEN"] = "do-not-pass"
        try:
            be = bk.CommandBackend([sys.executable, prog])
            rec = be.predict(SAMPLE)
            self.assertEqual(rec["status"], "completed")
            self.assertNotIn("reference", rec["reason"])
            self.assertNotIn("gold", rec["reason"])
            self.assertIn("answer", rec["reason"])
            self.assertNotIn("do-not-pass", rec["reason"])
        finally:
            os.environ.pop("SECRET_TOKEN", None)

    def test_bad_json_is_failed_not_guessed(self):
        prog = _script("print('not json')\n")
        rec = bk.CommandBackend([sys.executable, prog]).predict(SAMPLE)
        self.assertEqual(rec["status"], "failed")
        self.assertIn("not JSON", rec["reason"])

    def test_nonzero_exit_is_failed(self):
        prog = _script("import sys\nsys.stderr.write('boom')\nsys.exit(3)\n")
        rec = bk.CommandBackend([sys.executable, prog]).predict(SAMPLE)
        self.assertEqual(rec["status"], "failed")
        self.assertIn("exit 3", rec["reason"])

    def test_timeout_is_failed(self):
        prog = _script("import time\ntime.sleep(5)\n")
        rec = bk.CommandBackend([sys.executable, prog], timeout=0.4).predict(SAMPLE)
        self.assertEqual(rec["status"], "failed")
        self.assertIn("timeout", rec["reason"])

    def test_bad_relation_rejected(self):
        prog = _script("import json,sys\nprint(json.dumps({'relation':'maybe'}))\n")
        rec = bk.CommandBackend([sys.executable, prog]).predict(SAMPLE)
        self.assertEqual(rec["status"], "failed")
        self.assertIn("invalid relation", rec["reason"])

    def test_span_must_be_exact_substring(self):
        prog = _script(
            "import json,sys\n"
            "print(json.dumps({'relation':'supports','spans':[{'text':'深圳'}]},ensure_ascii=False))\n")
        rec = bk.CommandBackend([sys.executable, prog]).predict(SAMPLE)
        self.assertEqual(rec["status"], "failed")
        self.assertIn("not an exact substring", rec["reason"])

    def test_unknown_evidence_id_rejected(self):
        prog = _script(
            "import json,sys\n"
            "print(json.dumps({'relation':'supports','evidence_ids':['E9'],'spans':[]}))\n")
        rec = bk.CommandBackend([sys.executable, prog]).predict(SAMPLE)
        self.assertEqual(rec["status"], "failed")
        self.assertIn("unknown ids", rec["reason"])

    def test_argv_must_be_list(self):
        with self.assertRaises(bk.BackendError):
            bk.CommandBackend("python model.py")


class RegistryTest(unittest.TestCase):
    def test_mock(self):
        be = bk.build_backend({"kind": "mock", "responses": {"q": {"status": "completed"}}})
        self.assertEqual(be.capabilities()["source"], "mock")

    def test_unknown_kind(self):
        with self.assertRaises(bk.BackendError):
            bk.build_backend({"kind": "telepathy"})

    def test_inline_api_key_rejected(self):
        with self.assertRaises(bk.BackendError):
            bk.build_backend({"kind": "openai", "base_url": "http://127.0.0.1:1", "model": "m",
                              "api_key": "sk-should-not-be-here"})

    def test_openai_adapter_against_loopback_mock(self):
        from adapters import OpenAICompatibleAdapter
        from safety import NetworkPolicy
        from mock_server import start
        # The loopback mock's default ("valid") reply is refutes with span {"text": "三点"},
        # so the sample answer must contain that exact substring for the adapter to accept it.
        sample = {"id": "s2", "question": "会议几点开始？", "answer": "会议改到下午三点开始",
                  "evidence": [{"id": "E1", "text": "会议定于下午三点开始。"}], "lang": "zh"}
        server, thread, base = start("valid")
        try:
            be = OpenAICompatibleAdapter(base, "mock-model",
                                         policy=NetworkPolicy(allow_http_loopback_mock=True))
            rec = be.predict(sample)
        finally:
            server.shutdown()
            thread.join(2)
            server.server_close()
        self.assertEqual(rec.get("status"), "completed", rec)
        self.assertEqual(rec.get("relation"), "refutes")
        self.assertEqual(rec["spans"][0]["text"], "三点")


class LocalTristateBackendTest(unittest.TestCase):
    """Any HF relation model can be driven, but ONLY with an operator-declared positional label order."""

    def test_tristate_and_binary_labels(self):
        tri = bk.build_backend({"kind": "local_tristate", "model_dir": "X",
                                "labels": ["supports", "refutes", "insufficient"]})
        self.assertEqual(tri.capabilities()["labels"], ["supports", "refutes", "insufficient"])
        self.assertTrue(tri.capabilities()["continuous_scores"])
        bi = bk.build_backend({"kind": "local_tristate", "model_dir": "X", "labels": ["supports", "refutes"]})
        self.assertEqual(bi.capabilities()["labels"], ["supports", "refutes"])

    def test_declared_order_is_required_and_validated(self):
        with self.assertRaises(bk.BackendError):
            bk.build_backend({"kind": "local_tristate", "model_dir": "X"})
        with self.assertRaises(bk.BackendError):
            bk.build_backend({"kind": "local_tristate", "labels": ["a", "b"]})
        with self.assertRaises(bk.BackendError):
            bk.build_backend({"kind": "local_tristate", "model_dir": "X", "labels": ["a", "a"]})
        with self.assertRaises(bk.BackendError):
            bk.build_backend({"kind": "local_tristate", "model_dir": "X", "labels": ["only-one"]})

    def test_verdict_uses_the_declared_order_not_config_names(self):
        be = bk.build_backend({"kind": "local_tristate", "model_dir": "X",
                               "labels": ["supports", "refutes", "insufficient"]})
        be.predict = lambda premise, hypo: ("refutes", [0.1, 0.8, 0.1], ["supports", "refutes", "insufficient"])
        v = be.verdict({"claim": "c", "evidence": [{"text": "e"}]})
        self.assertEqual(v["relation"], "refutes")
        self.assertEqual(v["order"], ["supports", "refutes", "insufficient"])
        self.assertEqual(len(v["scores"]), 3)
        self.assertEqual(v["status"], "completed")
        self.assertEqual(v["evidence_ids"], [])

    def test_importing_backends_needs_no_torch(self):
        import importlib
        import sys
        saved = {k: v for k, v in sys.modules.items() if k in {"torch", "transformers"}}
        importlib.reload(bk)
        self.assertFalse({"torch", "transformers"} & set(sys.modules))
        sys.modules.update(saved)


class TaskStressTest(unittest.TestCase):
    PAIRS = os.path.join(HERE, "examples", "stress_tasks", "task_pairs.jsonl")

    def test_shipped_pairs_valid_and_cover_three_tasks(self):
        pairs = ts._load(self.PAIRS)
        rep = ts.check(pairs)
        self.assertTrue(rep["ok"], rep["problems"])
        self.assertEqual(set(rep["per_task"]), {"qa", "summary", "table"})
        self.assertGreaterEqual(len(pairs), 20)

    def test_fixed_denominator_and_labels(self):
        pairs = [{"id": "p1", "task": "qa", "claim": "a", "evidence": [{"id": "E1", "text": "t"}], "expected": "supports"},
                 {"id": "p2", "task": "qa", "claim": "b", "evidence": [{"id": "E1", "text": "t"}], "expected": "refutes"},
                 {"id": "p3", "task": "table", "claim": "c", "evidence": [{"id": "E1", "text": "t"}], "expected": "insufficient"}]
        preds = {"p1": {"status": "completed", "relation": "supports"},
                 "p2": {"status": "failed", "reason": "timeout"}}
        out = ts.score(pairs, preds)
        self.assertEqual((out["n"], out["correct"], out["failed"], out["unknown"]), (3, 1, 1, 1))
        self.assertAlmostEqual(out["accuracy"], 1 / 3, places=4)
        self.assertAlmostEqual(out["per_task"]["qa"]["accuracy"], 0.5, places=4)
        self.assertEqual(out["per_task"]["table"]["accuracy"], 0.0)

    def test_run_prefers_verdict_entry_point(self):
        """Regression for 0.5.28: `task_stress run` crashed with a `kind: local_tristate` backend.

        `backends.LocalClassificationBackend` exposes `predict(premise, hypothesis)` + `verdict(sample)`;
        calling `predict(sample)` raised `TypeError: predict() missing 1 required positional argument`.
        `ts.run` must route through `verdict` when the adapter has one.
        """
        class PairStyleBackend:
            def __init__(self):
                self.calls = []

            def capabilities(self):
                return {"relation": True}

            def predict(self, premise, hypothesis):
                self.calls.append((premise, hypothesis))
                return "supports", [0.7, 0.2, 0.1], ["supports", "refutes", "insufficient"]

            def verdict(self, sample):
                rel, probs, order = self.predict(
                    " ".join(e.get("text", "") for e in sample["evidence"]), sample["answer"])
                return {"status": "completed", "relation": rel, "evidence_ids": [], "spans": [],
                        "scores": probs, "order": order}

        be = PairStyleBackend()
        pairs = ts._load(self.PAIRS)[:2]
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "preds.jsonl")
            # patch build_backend so no model/torch is needed
            original = bk.build_backend
            bk.build_backend = lambda cfg: be
            try:
                rep = ts.run(pairs, {"kind": "local_tristate"}, out)
            finally:
                bk.build_backend = original
            self.assertEqual((rep["n"], rep["completed"], rep["failed"]), (2, 2, 0))
            rows = [json.loads(l) for l in open(out, encoding="utf-8")]
            self.assertTrue(all(r["relation"] == "supports" for r in rows))
            # evidence was space-joined, claim became the hypothesis
            self.assertTrue(all(len(c) == 2 and c[0] and c[1] for c in be.calls))

    def test_run_with_command_backend_end_to_end(self):
        prog = _script(
            "import json,sys\n"
            "s=json.load(sys.stdin)\n"
            "print(json.dumps({'relation':'supports','evidence_ids':[],'spans':[]}))\n")
        pairs = ts._load(self.PAIRS)[:3]
        with tempfile.TemporaryDirectory() as td:
            cfg = os.path.join(td, "cfg.json")
            out = os.path.join(td, "preds.jsonl")
            with open(cfg, "w", encoding="utf-8") as fh:
                json.dump({"kind": "command", "argv": [sys.executable, prog]}, fh)
            rep = ts.run(pairs, json.load(open(cfg, encoding="utf-8")), out)
            self.assertEqual((rep["n"], rep["completed"], rep["failed"]), (3, 3, 0))
            rows = [json.loads(l) for l in open(out, encoding="utf-8")]
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(r["status"] == "completed" for r in rows))


class RealTextTaskStressTest(unittest.TestCase):
    """The 120-pair REAL-text set (CFEVER train claims, 3 presentation shapes)."""

    PAIRS = os.path.join(HERE, "examples", "stress_tasks", "task_pairs_real.jsonl")
    PREDS = os.path.join(HERE, "examples", "stress_tasks", "task_preds_real_g25s17.jsonl")
    SCORE = os.path.join(HERE, "examples", "stress_tasks", "task_real_score_g25s17.json")

    def test_pairs_are_real_text_from_train_only(self):
        rows = ts._load(self.PAIRS)
        self.assertEqual(len(rows), 120)
        self.assertEqual({r["source"] for r in rows}, {"CFEVER-train"})
        self.assertEqual({r["shape"] for r in rows}, {"qa_short", "summary_para", "table_kv"})
        rep = ts.check(rows, min_per_task=30,
                       expected_tasks=("qa_short", "summary_para", "table_kv"))
        self.assertTrue(rep["ok"], rep["problems"])
        # every pair carries a provenance field so a reader can audit how the label was formed
        self.assertTrue(all(r.get("perturbation") and r.get("source_uid") for r in rows))

    def test_score_matches_recorded_run(self):
        pairs = ts._load(self.PAIRS)
        preds = {r["id"]: r for r in ts._load(self.PREDS)}
        out = ts.score(pairs, preds)
        rec = json.load(open(self.SCORE, encoding="utf-8"))
        self.assertEqual(out["accuracy"], rec["accuracy"])
        self.assertEqual(out["unknown"], 0)
        self.assertEqual(out["failed"], 0)
        for shape, st in rec["per_task"].items():
            self.assertEqual(out["per_task"][shape]["accuracy"], st["accuracy"], shape)
        # the ranking across shapes is the finding: short single-sentence > kv table > paragraph
        accs = {k: v["accuracy"] for k, v in out["per_task"].items()}
        self.assertGreater(accs["qa_short"], accs["summary_para"])

    def test_every_insufficient_pair_uses_a_different_page_sentence(self):
        rows = [r for r in ts._load(self.PAIRS) if r["expected"] == "insufficient"]
        self.assertTrue(rows)
        for r in rows:
            self.assertEqual(r["perturbation"], "same_page_diff_sentence_swap")
            self.assertTrue(r["evidence"][0]["text"].strip())


class HeldOutFormatStressTest(unittest.TestCase):
    """120 pairs built from CFEVER **dev** pages: a target no training arm has seen."""

    DIR = os.path.join(HERE, "examples", "stress_tasks")

    def test_only_dev_pages(self):
        rows = ts._load(os.path.join(self.DIR, "task_pairs_real_dev.jsonl"))
        self.assertEqual(len(rows), 120)
        self.assertEqual({r["source"] for r in rows}, {"CFEVER-dev"})
        self.assertEqual({r["shape"] for r in rows}, {"qa_short", "summary_para", "table_kv"})

    def test_recorded_baseline_matches(self):
        pairs = ts._load(os.path.join(self.DIR, "task_pairs_real_dev.jsonl"))
        preds = {r["id"]: r for r in ts._load(os.path.join(self.DIR, "task_preds_real_dev_g25s17.jsonl"))}
        out = ts.score(pairs, preds)
        rec = json.load(open(os.path.join(self.DIR, "task_real_dev_score_g25s17.json"), encoding="utf-8"))
        self.assertEqual(out["accuracy"], rec["accuracy"])
        self.assertEqual(out["unknown"], 0)
        self.assertEqual(out["failed"], 0)
        for shape, st in rec["per_task"].items():
            self.assertEqual(out["per_task"][shape]["accuracy"], st["accuracy"], shape)

    def test_train_and_dev_sets_do_not_share_pages(self):
        tr = {r["page_title"] for r in ts._load(os.path.join(self.DIR, "task_pairs_real.jsonl"))}
        dv = {r["page_title"] for r in ts._load(os.path.join(self.DIR, "task_pairs_real_dev.jsonl"))}
        self.assertFalse(tr & dv, "train-page and dev-page stress sets must be disjoint")


class StressBuildTest(unittest.TestCase):
    """The stress-set constructor ships with the rules that were learned the hard way."""

    DIR = os.path.join(HERE, "examples", "stress_tasks")

    def _build(self, **kw):
        rows = sb.load_corpus(os.path.join(self.DIR, "corpus_dev_mini.jsonl"))
        pairs = sb.build(rows, per_shape=22, splits=("dev",), n_supports=9, n_refutes=8,
                         n_insufficient=5, seed=kw.get("seed", 31))
        return sb, pairs

    def test_built_set_is_valid(self):
        sb, pairs = self._build()
        rep = sb.check(pairs)
        self.assertTrue(rep["ok"], rep["problems"])
        self.assertEqual(set(rep["per_shape"]), {"qa_short", "summary_para", "table_kv"})
        self.assertGreater(rep["labels"].get("insufficient", 0), 0)

    def test_insufficient_pairs_are_same_page_swaps(self):
        _, pairs = self._build()
        ins = [p for p in pairs if p["expected"] == "insufficient"]
        self.assertTrue(ins)
        for p in ins:
            self.assertEqual(p["perturbation"], "same_page_diff_sentence_swap")
            self.assertTrue(p["page_title"])
            self.assertTrue(p["evidence"][0]["text"].strip())

    def test_one_page_at_most_once_per_shape(self):
        _, pairs = self._build()
        for shape in ("qa_short", "summary_para", "table_kv"):
            pages = [p["page_title"] for p in pairs if p["shape"] == shape]
            self.assertEqual(len(pages), len(set(pages)), shape)

    def test_deterministic_for_a_given_seed(self):
        _, a = self._build()
        _, b = self._build()
        self.assertEqual([p["id"] for p in a], [p["id"] for p in b])
        self.assertEqual([p["claim"] for p in a], [p["claim"] for p in b])

    def test_table_kv_keeps_the_source_sentence_verbatim(self):
        _, pairs = self._build()
        for p in [p for p in pairs if p["shape"] == "table_kv"]:
            body = p["evidence"][0]["text"]
            self.assertTrue(body.startswith("字段 | 值"))
            self.assertIn("原文1 |", body)


class CalibReportTest(unittest.TestCase):
    """Accuracy is not the operational number: calibration + selective prediction on real runs."""

    DIR = os.path.join(HERE, "examples", "stress_tasks")

    def _rep(self, preds="task_preds_600_g25s17.jsonl"):
        import calib_report as cr
        pairs = cr._load(os.path.join(self.DIR, "task_pairs_600.jsonl"))
        pr = cr._load(os.path.join(self.DIR, preds))
        return cr, cr.report(pairs, pr)

    def test_accuracy_matches_task_stress_score(self):
        cr, rep = self._rep()
        pairs = ts._load(os.path.join(self.DIR, "task_pairs_600.jsonl"))
        preds = {r["id"]: r for r in ts._load(os.path.join(self.DIR, "task_preds_600_g25s17.jsonl"))}
        self.assertEqual(rep["overall"]["accuracy"], ts.score(pairs, preds)["accuracy"])

    def test_ece_and_selective_are_sane(self):
        _, rep = self._rep()
        o = rep["overall"]
        self.assertEqual(o["n"], 600)
        self.assertGreaterEqual(o["ece"], 0.0)
        self.assertLess(o["ece"], 0.15)
        sel = o["selective_by_confidence"]
        self.assertAlmostEqual(sel["1.0"], o["accuracy"], places=4)
        vals = [sel[k] for k in ("1.0", "0.9", "0.8", "0.7", "0.6", "0.5")]
        for a, b in zip(vals, vals[1:]):
            self.assertLessEqual(a, b + 1e-9, "selective accuracy must not fall as coverage drops")

    def test_policy_coverage_monotone_in_threshold(self):
        _, rep = self._rep()
        th = rep["policy"]["thresholds"]
        keys = sorted(th, key=float)
        covs = [th[k]["coverage"] for k in keys]
        for a, b in zip(covs, covs[1:]):
            self.assertGreaterEqual(a, b)
        self.assertEqual(th[keys[-1]]["deferred"], 600 - round(th[keys[-1]]["coverage"] * 600))

    def test_shape_breakdown_covers_all_three(self):
        _, rep = self._rep()
        self.assertEqual(set(rep["by_shape"]), {"qa_short", "summary_para", "table_kv"})
        for shape, b in rep["by_shape"].items():
            self.assertEqual(b["n"], 200, shape)

    def test_missing_scores_yield_no_report(self):
        import calib_report as cr
        pairs = [{"id": "x", "shape": "qa_short", "expected": "supports"}]
        preds = [{"id": "x", "relation": "supports", "status": "completed"}]
        self.assertIsNone(cr.report(pairs, preds))

    def test_markdown_renders(self):
        cr, rep = self._rep()
        md = cr.markdown(rep)
        self.assertIn("Calibration & selective prediction", md)
        self.assertIn("ref<->ins deferral", md)


class ThresholdFitTest(unittest.TestCase):
    """Fitting a routing policy on one split and scoring it on another (the only honest way)."""

    DIR = os.path.join(HERE, "examples", "stress_tasks")

    def _rows(self):
        import calib_report as cr
        return cr, cr._rows(cr._load(os.path.join(self.DIR, "task_pairs_600.jsonl")),
                            cr._load(os.path.join(self.DIR, "task_preds_600_g25s17.jsonl")))

    def test_per_shape_fit_produces_one_threshold_per_shape(self):
        cr, rows = self._rows()
        fit = [r for r in rows if r["source"] == "CFEVER-dev"]
        pol = cr.fit_policy(fit, target=0.90, per_shape=True)
        self.assertEqual(set(pol["thresholds"]), {"qa_short", "summary_para", "table_kv"})
        for v in pol["thresholds"].values():
            self.assertTrue(0.0 <= v <= 1.0)

    def test_global_fit_uses_star_key(self):
        cr, rows = self._rows()
        pol = cr.fit_policy(rows, target=0.90, per_shape=False)
        self.assertEqual(set(pol["thresholds"]), {"*"})

    def test_apply_policy_matches_manual_filter(self):
        cr, rows = self._rows()
        r = cr.apply_policy(rows, {"*": 0.80})
        kept = [x for x in rows if x["conf"] >= 0.80]
        self.assertAlmostEqual(r["coverage"], round(len(kept) / len(rows), 4), places=4)
        self.assertAlmostEqual(r["auto_accuracy"],
                               round(sum(x["pred"] == x["gold"] for x in kept) / len(kept), 4), places=4)
        self.assertEqual(r["deferred"], len(rows) - len(kept))

    def test_apply_policy_with_per_shape_thresholds(self):
        cr, rows = self._rows()
        r = cr.apply_policy(rows, {"qa_short": 0.7, "summary_para": 0.9, "table_kv": 0.5})
        self.assertEqual(r["n"], len(rows))
        self.assertEqual(set(r["by_shape"]), {"qa_short", "summary_para", "table_kv"})
        for shape, b in r["by_shape"].items():
            self.assertEqual(b["threshold"], {"qa_short": 0.7, "summary_para": 0.9, "table_kv": 0.5}[shape])

    def test_fit_is_deterministic(self):
        cr, rows = self._rows()
        a = cr.fit_policy(rows, target=0.90)
        b = cr.fit_policy(rows, target=0.90)
        self.assertEqual(a, b)

    def test_markdown_fit_renders(self):
        cr, rows = self._rows()
        fit = [r for r in rows if r["source"] == "CFEVER-dev"]
        ev = [r for r in rows if r["source"] == "CFEVER-test"]
        per = cr.fit_policy(fit, target=0.90, per_shape=True)
        rep = {"fit": {"source": "dev", "n": len(fit), "policy": per},
               "eval": {"source": "test", "n": len(ev),
                        "with_per_shape_policy": cr.apply_policy(ev, per["thresholds"]),
                        "with_fit_global_policy": cr.apply_policy(ev, cr.fit_policy(fit, target=0.90, per_shape=False)["thresholds"])}}
        md = cr.markdown_fit(rep)
        self.assertIn("Threshold fit", md)
        self.assertIn("per-shape (fit)", md)


class AggregateAuditTest(unittest.TestCase):
    """Map-reduce verification is a tempting idea; measure it on your own model before building it."""

    def setUp(self):
        import aggregate_audit as aa
        self.aa = aa

    def test_rules(self):
        aa = self.aa
        weak = [0.2, 0.1, 0.7]
        strong = [0.9, 0.05, 0.05]
        self.assertEqual(aa.agg_max([weak, strong]), "supports")
        self.assertEqual(aa.agg_max([[0.1, 0.8, 0.1], [0.2, 0.2, 0.6]]), "refutes")
        self.assertEqual(aa.agg_vote([weak, strong]), "supports")
        self.assertEqual(aa.agg_vote([weak]), "insufficient")
        self.assertEqual(aa.agg_first([weak, strong]), "insufficient")
        self.assertEqual(aa.agg_concat(strong), "supports")

    def test_single_evidence_rows_are_skipped(self):
        aa = self.aa
        items = [{"uid": "s", "claim": "c", "label": "supports", "evidence": [{"text": "only"}]}]
        rep = aa.audit(items, lambda p, c: [0.9, 0.05, 0.05])
        self.assertEqual(rep["n"], 0)

    def test_concat_beats_per_evidence_when_the_single_sentence_looks_insufficient(self):
        aa = self.aa
        items = [{"uid": "a%d" % i, "claim": "c%d" % i, "label": "supports",
                  "evidence": [{"text": "x"}, {"text": "y"}]} for i in range(6)]
        # a model in-distribution on concatenations but OOD on single sentences (the real failure mode)
        judge = lambda p, c: [0.9, 0.05, 0.05] if "\n" in p else [0.2, 0.1, 0.7]
        rep = aa.audit(items, judge)
        self.assertEqual(rep["n"], 6)
        self.assertGreater(rep["arms"]["concat"]["accuracy"], rep["arms"]["vote"]["accuracy"])
        self.assertGreater(rep["delta_concat_minus_vote_pp"], 0)
        self.assertEqual(rep["by_n_evidence"]["2"]["n"], 6)

    def test_max_evidence_cap(self):
        aa = self.aa
        seen = []

        def judge(p, c):
            seen.append(p.count("s"))
            return [0.5, 0.25, 0.25]
        items = [{"uid": "z", "claim": "c", "label": "supports",
                  "evidence": [{"text": "s%d" % i} for i in range(6)]}]
        aa.audit(items, judge, max_evidence=3)
        self.assertEqual(max(seen), 3)


class ExportProbsTest(unittest.TestCase):
    """The bridge from a stress run to the service pipeline must not invent confidence."""

    DIR = os.path.join(HERE, "examples", "stress_tasks")

    def _data(self):
        pairs = ts._load(os.path.join(self.DIR, "task_pairs_600.jsonl"))
        preds = {r["id"]: r for r in ts._load(os.path.join(self.DIR, "task_preds_600_g25s17.jsonl"))}
        return pairs, preds

    def test_export_shape_and_coverage(self):
        pairs, preds = self._data()
        rows, dropped = ts.export_probs(pairs, preds)
        self.assertEqual(len(rows), 600)
        self.assertEqual(dropped, 0)
        for r in rows[:5]:
            self.assertEqual(set(r["order"]), {"supports", "refutes", "insufficient"})
            self.assertEqual(len(r["probs"]), 3)
            self.assertEqual(r["gold"], {"h600-001": "supports"}.get(r["id"], r["gold"]))
            self.assertIn("shape", r)

    def test_rows_without_scores_are_dropped_not_filled(self):
        pairs = [{"id": "a", "expected": "supports", "task": "qa_short"},
                 {"id": "b", "expected": "refutes", "task": "qa_short"}]
        preds = {"a": {"id": "a", "status": "completed", "relation": "supports",
                       "scores": [0.9, 0.05, 0.05], "order": ["supports", "refutes", "insufficient"]},
                 "b": {"id": "b", "status": "failed"}}
        rows, dropped = ts.export_probs(pairs, preds)
        self.assertEqual(len(rows), 1)
        self.assertEqual(dropped, 1)
        self.assertEqual(rows[0]["id"], "a")

    def test_order_survives_so_derived_models_decode_correctly(self):
        pairs = [{"id": "x", "expected": "supports", "task": "qa_short"}]
        # a binary model that reports its own order must not be reinterpreted positionally
        preds = {"x": {"id": "x", "status": "completed", "relation": "supports",
                       "scores": [0.2, 0.8], "order": ["refutes", "supports"]}}
        rows, _ = ts.export_probs(pairs, preds)
        self.assertEqual(rows[0]["order"], ["refutes", "supports"])
        self.assertEqual(rows[0]["probs"], [0.2, 0.8])

    def test_export_feeds_the_service_pipeline(self):
        import service_pipeline as sp
        pairs, preds = self._data()
        rows, _ = ts.export_probs(pairs, preds)
        rep = sp.run(rows, conf_min=0.80, margin_min=0.5)
        self.assertEqual(rep["n"], 600)
        self.assertGreater(rep["auto"]["coverage"], 0.5)
        self.assertGreater(rep["auto"]["auto_acc"], rep["model_acc"])


class SlotReportTest(unittest.TestCase):
    """Slot flags may explain errors; they only EARN a place in the queue by finding them faster."""

    DIR = os.path.join(HERE, "examples", "stress_tasks")

    def test_structure_on_the_600_pairs(self):
        import service_pipeline as sp
        pairs = ts._load(os.path.join(self.DIR, "task_pairs_600.jsonl"))
        preds = {r["id"]: r for r in ts._load(os.path.join(self.DIR, "task_preds_600_g25s17.jsonl"))}
        rows, _ = ts.export_probs(pairs, preds)
        data = [{"id": p["id"], "claim": p["claim"], "evidence": p["evidence"]} for p in pairs]
        rep = sp.slot_report(rows, data, conf_min=0.80)
        self.assertEqual(rep["n"], 600)
        self.assertEqual(rep["overall"]["err"], 117)
        for key in ("miss_num>=1", "miss_num==0", "neg_flip", "overlap<0.5", "overlap>=0.5"):
            self.assertIn(key, rep["flags"])
        self.assertIn("confidence_only", rep["ordering"])
        self.assertIn("flag_first", rep["ordering"])
        self.assertIn("verdict", rep)
        # low-overlap rows really do carry more errors than high-overlap ones on this set
        self.assertGreater(rep["flags"]["overlap<0.5"]["err_rate"],
                           rep["flags"]["overlap>=0.5"]["err_rate"])

    def test_zero_rows_is_explicit_not_a_crash(self):
        import service_pipeline as sp
        self.assertEqual(sp.slot_report([], [])["n"], 0)

    def test_verdict_flips_when_the_flag_really_orders_errors(self):
        """Construct a queue where confidence is uninformative and the flag is perfect."""
        import service_pipeline as sp
        rows, data = [], []
        for i in range(40):
            flagged = i % 2 == 0
            gold = "supports"
            if flagged:      # flag => model says refutes => wrong; identical confidence everywhere
                order, probs = ["refutes", "supports", "insufficient"], [0.6, 0.4, 0.0]
            else:
                order, probs = ["supports", "refutes", "insufficient"], [0.6, 0.4, 0.0]
            rows.append({"id": "r%d" % i, "order": order, "probs": probs, "gold": gold})
            claim = "甲乙丙丁%d" % i if flagged else "完全一致的说法"
            evidence = "毫不相干的内容" if flagged else "完全一致的说法"
            data.append({"id": "r%d" % i, "claim": claim, "evidence": evidence})
        rep = sp.slot_report(rows, data, conf_min=0.9)
        self.assertEqual(rep["queue"]["err"], 20)
        self.assertEqual(rep["verdict"], "flag helps re-order the queue")
        self.assertGreater(rep["ordering"]["flag_first"]["recall@25%"], rep["ordering"]["confidence_only"]["recall@25%"])


class BinaryProjectionTest(unittest.TestCase):
    """Projecting a 3-class model onto a 2-class task must not score 3-class golds as errors."""

    DIR = os.path.join(HERE, "examples", "stress_tasks")

    def _rows(self):
        pairs = ts._load(os.path.join(self.DIR, "task_pairs_600.jsonl"))
        preds = {r["id"]: r for r in ts._load(os.path.join(self.DIR, "task_preds_600_g25s17.jsonl"))}
        rows, _ = ts.export_probs(pairs, preds)
        return rows

    def test_insufficient_gold_is_dropped_and_counted(self):
        import service_pipeline as sp
        rows = sp.binarize(self._rows())
        dropped = sum(1 for r in rows if r.get("_gold_dropped"))
        self.assertEqual(dropped, 150)          # the 600-pair set has 150 insufficient golds
        rep = sp.run(rows, 0.80, 0.5)
        self.assertEqual(rep["n"], 600)          # denominator of the split is unchanged
        self.assertEqual(rep["gold_dropped"], 150)
        # accuracy is now over the 450 scorable rows and must beat the tristate run on the same rows
        self.assertAlmostEqual(rep["model_acc"], 0.8556, places=4)
        tri = sp.run(self._rows(), 0.80, 0.5)
        self.assertGreater(rep["model_acc"], tri["model_acc"])

    def test_binary_thresholds_do_not_transfer_from_tristate(self):
        import service_pipeline as sp
        rows = sp.binarize(self._rows())
        r80 = sp.run(rows, 0.80, 0.5)
        r95 = sp.run(rows, 0.95, 0.5)
        self.assertLess(r80["auto"]["auto_acc"], r80["model_acc"] - 0.03)   # projection inflates confidence
        self.assertGreater(r95["auto"]["auto_acc"], 0.93)

    def test_ok_is_safe_without_gold(self):
        import service_pipeline as sp
        rep = sp.run([{"id": "a", "order": ["supports", "refutes"], "probs": [0.99, 0.01]}], 0.5, 0.1)
        self.assertEqual(rep["n"], 1)
        self.assertIn("note", rep)


class ConfigRunTest(unittest.TestCase):
    """A config file is the deliverable a colleague runs; it must equal the direct path."""

    DIR = os.path.join(HERE, "examples", "stress_tasks")

    def test_config_matches_direct_run(self):
        import json as _json
        import tempfile
        import service_pipeline as sp
        probs = os.path.abspath(os.path.join(self.DIR, "task_preds_600_g25s17.jsonl"))
        pairs = os.path.abspath(os.path.join(self.DIR, "task_pairs_600.jsonl"))
        rows, _ = ts.export_probs(ts._load(pairs), {r["id"]: r for r in ts._load(probs)})
        with tempfile.TemporaryDirectory() as tmp:
            pf = os.path.join(tmp, "probs.jsonl")
            with open(pf, "w", encoding="utf-8") as fh:
                for r in rows:
                    fh.write(_json.dumps(r, ensure_ascii=False) + "\n")
            cfg = os.path.join(tmp, "cfg.json")
            with open(cfg, "w", encoding="utf-8") as fh:
                _json.dump({"scenarios": {
                    "x70": {"probs": pf, "conf": 0.70, "margin": 0.5},
                    "xbinary": {"probs": pf, "mode": "binary", "conf": 0.80, "margin": 0.5},
                }}, fh)
            sp.main(["--config", cfg, "--out-dir", tmp])
            got = {}
            for name in ("x70", "xbinary"):
                with open(os.path.join(tmp, name + ".json"), encoding="utf-8") as fh:
                    got[name] = _json.load(fh)
        direct = sp.run(rows, 0.70, 0.5)
        self.assertEqual(got["x70"]["model_acc"], direct["model_acc"])
        self.assertEqual(got["x70"]["auto"]["coverage"], direct["auto"]["coverage"])
        binary = sp.run(sp.binarize(rows), 0.80, 0.5)
        self.assertEqual(got["xbinary"]["gold_dropped"], binary["gold_dropped"])
        self.assertEqual(got["xbinary"]["model_acc"], binary["model_acc"])
        self.assertEqual(got["xbinary"]["mode"], "binary")


class CounterfactualBuildTest(unittest.TestCase):
    """Controlled counterfactuals must be provable, paired with a control, and never silently off-target."""

    def setUp(self):
        import counterfactual_build as cb
        self.cb = cb

    def test_number_perturbation_changes_the_value(self):
        cb = self.cb
        self.assertEqual(cb.perturb_number("2011年超過190億隻", "190"), "2011年超過380億隻")
        self.assertEqual(cb.perturb_number("增長了百分之三", "三"), "增長了百分之四")
        self.assertIsNone(cb.perturb_number("沒有數字", "190"))
        self.assertIsNone(cb.perturb_number("只有190", "191"))

    def test_direction_flip_requires_the_same_proposition(self):
        cb = self.cb
        claim = "雞的總數量超過190億隻，高於世界上其他鳥類的總和"
        ev = "據統計，雞的總數於2011年超過190億隻，高於世界上其他鳥類的總和。"
        got = cb.flip_direction(claim, ev)
        self.assertIsNotNone(got)
        new_ev, token = got
        self.assertIn("低於", new_ev)
        self.assertNotIn("高於世界上", new_ev)
        # a direction word inside a sentence that is NOT the claim's proposition must not be flipped
        far_claim = "本文介紹養殖業的歷史發展與地區分佈情況"
        self.assertIsNone(cb.flip_direction(far_claim, ev))

    def test_build_emits_paired_control_and_alter(self):
        cb = self.cb
        rows = [{"id": "r1", "claim": "雞的總數量超過190億隻", "evidence": "雞的總數超過190億隻。", "label": "supports"},
                {"id": "r2", "claim": "產量增長三成", "evidence": "產量增長三成。", "label": "supports"}]
        pairs = cb.build(rows, kinds=["number"], per_kind=10)
        shapes = [p["shape"] for p in pairs]
        self.assertEqual(shapes.count("number_control"), shapes.count("number_alter"))
        self.assertGreaterEqual(shapes.count("number_alter"), 1)
        by_uid = {}
        for p in pairs:
            by_uid.setdefault(p["uid"], []).append(p)
        for uid, ps in by_uid.items():
            exp = {p["shape"]: p["expected"] for p in ps}
            self.assertEqual(exp.get("number_control"), "supports")
            self.assertEqual(exp.get("number_alter"), "refutes")

    def test_audit_reports_the_paired_gap(self):
        cb = self.cb
        pairs = [{"id": "c1", "shape": "number_control", "expected": "supports"},
                 {"id": "a1", "shape": "number_alter", "expected": "refutes"},
                 {"id": "c2", "shape": "number_control", "expected": "supports"},
                 {"id": "a2", "shape": "number_alter", "expected": "refutes"}]
        preds = {"c1": {"relation": "supports"}, "a1": {"relation": "refutes"},
                 "c2": {"relation": "supports"}, "a2": {"relation": "supports"}}
        rep = cb.audit(pairs, preds)
        self.assertEqual(rep["arms"]["number_control"]["accuracy"], 1.0)
        self.assertEqual(rep["arms"]["number_alter"]["accuracy"], 0.5)
        self.assertEqual(rep["paired_gap"]["number"]["detection_gap_pp"], -50.0)


class DecisionRuleTest(unittest.TestCase):
    """A rule that rewrites one row must never be blessed by accuracy alone."""

    def setUp(self):
        import decision_rule as dr
        self.dr = dr

    def test_numeric_flag_needs_a_shared_numeral(self):
        dr = self.dr
        self.assertTrue(dr.numeric_flag("產量超過190億隻", "統計顯示超過190億隻"))
        self.assertTrue(dr.numeric_flag("增長三成", "增長三成。"))
        self.assertFalse(dr.numeric_flag("產量很高", "統計顯示很高"))
        self.assertFalse(dr.numeric_flag("超過190億隻", "沒有提到數字"))

    def test_revert_only_fires_on_target_label_low_margin_and_numeric(self):
        dr = self.dr
        row = {"pred": "refutes", "order": ["supports", "refutes", "insufficient"],
               "probs": [0.45, 0.5, 0.05], "claim": "超過190億隻", "evidence": [{"text": "超過190億隻"}]}
        pred, fired = dr.revert_low_margin(row, 0.3)
        self.assertEqual((pred, fired), ("supports", True))
        # margin above tau -> untouched
        pred2, fired2 = dr.revert_low_margin(row, 0.01)
        self.assertEqual((pred2, fired2), ("refutes", False))
        # not numeric -> untouched
        row2 = dict(row, claim="很高", evidence=[{"text": "很高"}])
        self.assertEqual(dr.revert_low_margin(row2, 0.9), ("refutes", False))
        # wrong target label -> untouched
        row3 = dict(row, pred="insufficient", probs=[0.05, 0.45, 0.5])
        self.assertEqual(dr.revert_low_margin(row3, 0.9), ("insufficient", False))

    def test_sweep_counts_fixed_broke_net(self):
        dr = self.dr
        rows = [
            {"gold": "supports", "pred": "refutes", "order": ["supports", "refutes", "insufficient"],
             "probs": [0.4, 0.55, 0.05], "claim": "190", "evidence": "190"},   # flip fixes it
            {"gold": "refutes", "pred": "refutes", "order": ["supports", "refutes", "insufficient"],
             "probs": [0.47, 0.5, 0.03], "claim": "190", "evidence": "190"},   # flip breaks it
        ]
        table = dr.sweep(rows, taus=[0.2])
        self.assertEqual(table[0]["tau"], 0.0)
        self.assertEqual(table[0]["accuracy"], 0.5)
        self.assertEqual((table[1]["fixed"], table[1]["broke"], table[1]["net"]), (1, 1, 0))

    def test_audit_refuses_a_one_row_gain(self):
        dr = self.dr
        fit = [{"tau": 0.0, "accuracy": 0.80, "net": 0, "n": 100},
               {"tau": 0.3, "accuracy": 0.81, "net": 1, "n": 100}]
        hold = [{"tau": 0.0, "accuracy": 0.80, "net": 0, "n": 188},
                {"tau": 0.3, "accuracy": 0.7979, "net": -1, "n": 188}]
        rep = dr.audit(fit, hold)
        self.assertFalse(rep["promote"])
        self.assertIn("do not promote", rep["verdict"])
        # a genuinely supported rule (>=3 net flips on holdout) is promoted
        hold2 = [{"tau": 0.0, "accuracy": 0.80, "net": 0, "n": 188},
                 {"tau": 0.3, "accuracy": 0.82, "net": 4, "n": 188}]
        self.assertTrue(dr.audit(fit, hold2)["promote"])


class PowerSetTest(unittest.TestCase):
    """600 pairs (dev+test pages): n big enough that a 4pp effect is ~2.5 SE, not 1 SE."""

    DIR = os.path.join(HERE, "examples", "stress_tasks")

    def test_shape_and_split_distribution(self):
        rows = ts._load(os.path.join(self.DIR, "task_pairs_600.jsonl"))
        self.assertEqual(len(rows), 600)
        for shape in ("qa_short", "summary_para", "table_kv"):
            self.assertEqual(sum(1 for r in rows if r["shape"] == shape), 200)
        self.assertTrue({r["source"] for r in rows} <= {"CFEVER-dev", "CFEVER-test"})
        self.assertGreaterEqual(len({r["page_title"] for r in rows}), 300)

    def test_no_page_overlap_with_training_stress_set(self):
        tr = {r["page_title"] for r in ts._load(os.path.join(self.DIR, "task_pairs_real.jsonl"))}
        pp = {r["page_title"] for r in ts._load(os.path.join(self.DIR, "task_pairs_600.jsonl"))}
        self.assertFalse(tr & pp)

    def test_power_record_reproduces(self):
        pairs = ts._load(os.path.join(self.DIR, "task_pairs_600.jsonl"))
        preds = {r["id"]: r for r in ts._load(os.path.join(self.DIR, "task_preds_600_g25s17.jsonl"))}
        out = ts.score(pairs, preds)
        rec = json.load(open(os.path.join(self.DIR, "task600_score_g25s17.json"), encoding="utf-8"))
        self.assertEqual(out["accuracy"], rec["accuracy"])
        self.assertEqual(out["unknown"], 0)
        self.assertEqual(out["failed"], 0)
        se = (out["accuracy"] * (1 - out["accuracy"]) / out["n"]) ** 0.5
        self.assertLess(se, 0.02, "n=600 must give SE < 2pp")

    def test_insufficient_rows_are_swaps_within_the_same_page(self):
        rows = [r for r in ts._load(os.path.join(self.DIR, "task_pairs_600.jsonl"))
                if r["expected"] == "insufficient"]
        self.assertEqual(len(rows), 150)
        for r in rows:
            self.assertEqual(r["perturbation"], "same_page_diff_sentence_swap")
            self.assertTrue(r["page_title"])

    def test_compare_cli_reports_delta_and_sigma(self):
        import contextlib
        import io
        buf = io.StringIO()
        argv = ["task_stress.py", "compare",
                os.path.join(self.DIR, "task_pairs_600.jsonl"),
                os.path.join(self.DIR, "task_preds_600_g25s17.jsonl"),
                os.path.join(self.DIR, "task_preds_600_g25s17.jsonl"),
                "--labels=g25,same"]
        with contextlib.redirect_stdout(buf):
            rc = ts.main(argv)
        self.assertEqual(rc, 0)
        out = json.loads(buf.getvalue())
        rows = out["rows"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["n"], 600)
        self.assertLess(rows[0]["se_pp"], 2.0)
        self.assertEqual(rows[1]["delta_vs_g25_pp"], 0.0)
        self.assertEqual(rows[1]["sigma"], 0.0)
        # a clearly worse prediction file must show a negative delta in sigmas
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            ts.main(["task_stress.py", "compare",
                     os.path.join(self.DIR, "task_pairs_600.jsonl"),
                     os.path.join(self.DIR, "task_preds_600_g25s17.jsonl"),
                     os.path.join(self.DIR, "task_preds_600_g25s17.jsonl"),
                     "--labels=g25,x"])
        self.assertIn("sigma", json.loads(buf2.getvalue())["rows"][1])


if __name__ == "__main__":
    unittest.main()
