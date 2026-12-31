# -*- coding: utf-8 -*-
"""P15 optional YueJian specialty plugin: status, fallback and label order."""
import json
import os
import tempfile
import unittest
from unittest import mock

from agent import yuejian_config, yuejian_pipeline
from agent.plugins.builtin.plugins import YueJianClaimPipelinePlugin, YueJianRelationModelPlugin


class YueJianPluginTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old = os.environ.get("YJ_YUEJIAN_CONFIG")
        self.old_ws = os.environ.get("YJ_WORKSPACE")
        os.environ["YJ_WORKSPACE"] = os.path.join(self.tmp.name, "ws")
        os.environ["YJ_YUEJIAN_CONFIG"] = os.path.join(self.tmp.name, "specialty.json")
        self.addCleanup(self._restore)

    def _restore(self):
        for key, val in (("YJ_YUEJIAN_CONFIG", self.old), ("YJ_WORKSPACE", self.old_ws)):
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val

    def _fake_model(self):
        path = os.path.join(self.tmp.name, "model")
        os.makedirs(path)
        with open(os.path.join(path, "config.json"), "w", encoding="utf-8") as fh:
            json.dump({"id2label": {"0": "entailment", "1": "neutral", "2": "contradiction"}}, fh)
        with open(os.path.join(path, "tokenizer_config.json"), "w", encoding="utf-8") as fh:
            fh.write("{}")
        with open(os.path.join(path, "model.safetensors"), "wb") as fh:
            fh.write(b"fake")
        return path

    def test_status_without_model_reports_rule_fallback(self):
        status = yuejian_pipeline.pipeline_status()
        self.assertEqual(status["overall_status"], "PARTIAL_RULE_ONLY")
        self.assertEqual(status["stages"]["relation_verifier"]["status"], "MISSING_MODEL")

    def test_relation_requires_explicit_label_order(self):
        path = self._fake_model()
        cfg = yuejian_config.default_config()
        cfg["stages"]["relation_verifier"] = {"type": "hf_local", "path": path}
        yuejian_config.save_config(cfg)
        status = yuejian_pipeline.pipeline_status()
        self.assertEqual(status["stages"]["relation_verifier"]["status"], "LABEL_ORDER_REQUIRED")

    def test_relation_status_with_explicit_order_is_not_run(self):
        path = self._fake_model()
        cfg = yuejian_config.default_config()
        cfg["stages"]["relation_verifier"] = {
            "type": "hf_local", "path": path,
            "label_order": ["supports", "refutes", "insufficient"],
        }
        yuejian_config.save_config(cfg)
        status = yuejian_pipeline.pipeline_status(compute_sha=True)
        rel = status["stages"]["relation_verifier"]
        self.assertEqual(rel["status"], "AVAILABLE_NOT_RUN")
        self.assertEqual(rel["actual_method"], "NOT_RUN")
        self.assertTrue(rel["model_sha256"])

    def test_pipeline_override_marks_fallback_when_model_fails(self):
        path = self._fake_model()
        with mock.patch("agent.yuejian_pipeline._predict_real_relation",
                        side_effect=RuntimeError("fake load failure")):
            out = yuejian_pipeline.run_pipeline(
                "某公司2023年营收增长10%。", "某公司2023年营收增长10%。",
                use_model=True, model_dir=path,
                label_order=["supports", "refutes", "insufficient"])
        self.assertEqual(out["actual_method"], "RULE_HEURISTIC_FALLBACK")
        self.assertEqual(out["model_status"], "FAILED")
        self.assertIn("fake load failure", out["fallback_reason"])
        self.assertEqual(out["stages"]["relation_verifier"]["actual_method"], "RULE_HEURISTIC_FALLBACK")

    def test_pipeline_plugin_contract(self):
        plugin = YueJianClaimPipelinePlugin()
        plugin.manifest.validate()
        self.assertTrue(plugin.supports({"task": "yuejian_claim_verification"}))
        out = plugin.run("某公司2023年营收增长10%。", "某公司2023年营收增长10%。", use_model=False)
        self.assertEqual(out["verdict"], "supports")
        self.assertEqual(out["actual_method"], "RULE_HEURISTIC")

    def test_relation_model_plugin_manifest(self):
        plugin = YueJianRelationModelPlugin()
        plugin.manifest.validate()
        self.assertEqual(plugin.manifest.kind, "model")
        self.assertTrue(plugin.manifest.capabilities.get("label_order_required"))


if __name__ == "__main__":
    unittest.main()
