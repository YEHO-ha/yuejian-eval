# -*- coding: utf-8 -*-
"""Issue #2 Adapter contract tests. Mock server proves protocol/error handling ONLY, never model quality."""
import json
import os
import shutil
import tempfile
import unittest

from tools import model_adapter as ma


def samples():
    return [
        {"id": "s1", "question": "Q1", "answer": "A1", "evidence": [{"id": "E1", "text": "支持内容"}]},
        {"id": "s2", "question": "Q2", "answer": "A2", "evidence": [{"id": "E2", "text": "明显反驳"}]},
        {"id": "s3", "question": "Q3", "answer": "A3", "evidence": [{"id": "E3", "text": "无法确定"}]},
    ]


class ContractTest(unittest.TestCase):
    def test_catalog_and_schema(self):
        cat = ma.catalog()
        ids = {c["adapter_id"] for c in cat}
        self.assertEqual(ids, {"baseline-heuristic", "local-hf", "openai-compatible", "local-hf-span"})
        for c in cat:
            self.assertEqual(c["schema_version"], ma.SCHEMA_VERSION)
            self.assertIn("status", c)
        self.assertNotIn("api_key", json.dumps(cat).lower())

    def test_ids_order_and_deterministic_baseline(self):
        a = ma.get_adapter("baseline-heuristic")
        r = a.predict_batch(list(reversed(samples())))
        self.assertEqual(r["status"], "success")
        self.assertEqual([p["id"] for p in r["predictions"]], ["s3", "s2", "s1"])
        rel = {p["id"]: p["relation"] for p in r["predictions"]}
        self.assertEqual(rel, {"s1": "supports", "s2": "refutes", "s3": "insufficient"})
        # deterministic
        self.assertEqual(a.predict_batch(samples())["predictions"], a.predict_batch(samples())["predictions"])
        self.assertFalse(a.metadata()["is_model"])  # never counts as a real model

    def test_missing_and_duplicate_id(self):
        a = ma.get_adapter("baseline-heuristic")
        with self.assertRaises(ma.AdapterError) as cm:
            a.predict_batch([{"question": "x"}])
        self.assertEqual(cm.exception.code, "missing_sample_id")
        with self.assertRaises(ma.AdapterError) as cm:
            a.predict_batch([{"id": "x"}, {"id": "x"}])
        self.assertEqual(cm.exception.code, "duplicate_sample_id")

    def test_task_mismatch(self):
        a = ma.get_adapter("baseline-heuristic")
        with self.assertRaises(ma.AdapterError) as cm:
            a.predict_batch(samples(), task="span")
        self.assertEqual(cm.exception.code, "task_mismatch")

    def test_partial_failure_keeps_successes(self):
        class Flaky(ma.BaselineHeuristicAdapter):
            def _classify(self, s):
                if s["id"] == "s2":
                    raise RuntimeError("boom")
                return "supports"

        r = ma.get_adapter("baseline-heuristic")
        r._classify = Flaky()._classify
        out = r.predict_batch(samples())
        self.assertEqual(out["status"], "partial")
        self.assertEqual(out["counts"], {"total": 3, "completed": 2, "failed": 1, "cancelled": 0})
        self.assertEqual([f["id"] for f in out["failed"]], ["s2"])
        self.assertEqual(len(ma.to_engine_preds(out)), 2)  # failures never become blank predictions

    def test_cancel(self):
        a = ma.get_adapter("baseline-heuristic")
        state = {"n": 0}

        def cancel():
            state["n"] += 1
            return state["n"] > 1

        out = a.predict_batch(samples(), cancel=cancel)
        self.assertEqual(out["status"], "cancelled")
        self.assertEqual(out["counts"]["total"], 1)

    def test_local_hf_missing_dependency_and_model(self):
        empty = tempfile.mkdtemp()
        try:
            a = ma.get_adapter("local-hf", {"model_dir": empty})
            v = a.validate_config()
            self.assertFalse(v["ok"])
            self.assertIn("missing_dependency", [e["code"] for e in v["errors"]])
            self.assertEqual(a.status()["status"], "missing_dependency")
            with self.assertRaises(ma.AdapterError):
                a.predict_batch(samples())
            # with plausible files but no deps -> still missing_dependency, never fake output
            with open(os.path.join(empty, "config.json"), "w") as f:
                f.write("{}")
            with open(os.path.join(empty, "model.safetensors"), "wb") as f:
                f.write(b"00")
            v2 = a.validate_config()
            self.assertIn("missing_dependency", [e["code"] for e in v2["errors"]])
        finally:
            shutil.rmtree(empty, ignore_errors=True)

    def test_local_hf_weights_sha(self):
        d = tempfile.mkdtemp()
        try:
            with open(os.path.join(d, "a.safetensors"), "wb") as f:
                f.write(b"AAAA")
            with open(os.path.join(d, "b.bin"), "wb") as f:
                f.write(b"BB")
            sha = ma.weights_sha256(d)
            self.assertEqual(len(sha), 64)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class OpenAIContractTest(unittest.TestCase):
    def test_dry_run_never_predictions(self):
        a = ma.get_adapter("openai-compatible", {"base_url": "https://example.com/v1", "model": "m"})
        reqs = a.preview(samples())
        self.assertEqual(len(reqs), 3)
        self.assertIn("payload", reqs[0])
        self.assertEqual(reqs[0]["url"], "https://example.com/v1")
        with self.assertRaises(ma.AdapterError) as cm:
            a.predict_batch(samples(), dry_run=True)
        self.assertEqual(cm.exception.code, "dry_run_not_predictions")
        self.assertEqual(a.connect_test(dry_run=True)["status"], "preview_only")

    def test_missing_key_and_egress_block(self):
        a = ma.get_adapter("openai-compatible", {"base_url": "https://example.com/v1", "model": "m",
                                                 "api_key_env": "NO_SUCH_KEY_FOR_TEST"})
        v = a.validate_config()
        self.assertFalse(v["ok"])
        self.assertEqual(v["status"], "auth_error")
        b = ma.get_adapter("openai-compatible", {"base_url": "https://example.com/v1", "model": "m"})
        os.environ.pop("G_REMOTE", None)
        with self.assertRaises(ma.AdapterError) as cm:
            b.predict_batch(samples())
        self.assertEqual(cm.exception.code, "egress_not_authorized")


class EngineConversionTest(unittest.TestCase):
    def test_span_conversion_keeps_only_completed(self):
        res = {"task": "span", "predictions": [
            {"id": "s1", "status": "completed", "spans": [{"start": 0, "end": 2}]},
            {"id": "s2", "status": "failed", "spans": [], "message": "boom"}]}
        out = ma.to_engine_preds(res, task="span")
        self.assertEqual(out, [{"id": "s1", "status": "completed",
                                "spans": [{"start": 0, "end": 2}]}])

    def test_span_adapter_missing_files_is_explicit(self):
        a = ma.get_adapter("local-hf-span", {"model_dir": "", "code_dir": ""})
        st = a.status()
        self.assertIn(st["status"], ("missing_dependency", "missing_model", "invalid_config"))
        self.assertTrue(st.get("detail") or st.get("fix"))

    def test_engine_classification_conversion(self):
        res = {"task": "classification", "predictions": [
            {"id": "s1", "status": "completed", "relation": "supports"},
            {"id": "s2", "status": "abstained"}]}
        out = ma.to_engine_preds(res, task="classification")
        self.assertEqual(out, [{"id": "s1", "status": "completed", "relation": "supports"}])


if __name__ == "__main__":
    unittest.main(verbosity=2)
