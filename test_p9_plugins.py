# -*- coding: utf-8 -*-
"""Independent tests for the six P9 plugin categories."""
import os
import tempfile
import unittest

from agent.contracts import AgentError
from agent.plugins import (PluginRegistry, default_registry, PLUGIN_KINDS,
                           PluginManifest, TaskAdapter)


def _manifest(pid="x", kind="task", version="1.0.0"):
    return PluginManifest(
        id=pid, version=version, kind=kind,
        contract={"input": {"x": "string"}, "output": {"y": "string"}},
        capabilities={"x": True}, dependencies=[], permissions=["read_dataset"],
        tests=["test_p9_plugins.py::P9PluginTest"])


class _Dummy(TaskAdapter):
    def __init__(self, manifest):
        self.manifest = manifest

    def supports(self, task_spec):
        return True


class P9PluginTest(unittest.TestCase):
    def test_registry_has_all_six_kinds_and_manifests(self):
        reg = default_registry()
        status = reg.validate()
        self.assertTrue(status["ok"], status)
        self.assertEqual(status["kinds"], sorted(PLUGIN_KINDS))
        for item in reg.list():
            for field in ("id", "version", "kind", "contract", "capabilities", "permissions", "tests"):
                self.assertTrue(item[field], field)

    def test_manifest_rejects_missing_or_unknown(self):
        with self.assertRaises(AgentError):
            _manifest().to_dict().pop("version") and PluginManifest(**{"id": "x", "version": "",
                                                                       "kind": "task", "contract": {}, "capabilities": {}}).validate()
        m = _manifest()
        m.kind = "bogus"
        with self.assertRaises(AgentError):
            m.validate()
        m = _manifest()
        m.permissions = ["root"]
        with self.assertRaises(AgentError):
            m.validate()

    def test_registry_rejects_duplicate_and_version_conflict(self):
        reg = PluginRegistry()
        reg.register(_Dummy(_manifest()))
        with self.assertRaises(AgentError):
            reg.register(_Dummy(_manifest()))
        with self.assertRaises(AgentError):
            reg.register(_Dummy(_manifest(version="2.0.0")))

    def test_task_adapter_contracts(self):
        reg = default_registry()
        self.assertTrue(reg.get("relation_eval", "task").supports({"task": "relation_eval"}))
        self.assertTrue(reg.get("compare", "task").supports({"task": "compare"}))
        self.assertFalse(reg.get("relation_eval", "task").supports({"task": "compare"}))

    def test_metric_contracts(self):
        reg = default_registry()
        cls = reg.get("classification_metrics", "metric")
        out = cls.compute([("a", "a"), ("b", "b"), ("a", "b")])
        self.assertEqual(out["scored"], 3)
        span = reg.get("character_span_metrics", "metric")
        span_out = span.compute([([{"start": 0, "end": 2}], [{"start": 0, "end": 2}])])
        self.assertIn("char_f1", span_out)

    def test_image_and_pointcloud_metrics(self):
        reg = default_registry()
        img = reg.get("image_classification_metrics", "metric").compute([("cat", "cat"), ("dog", "cat")])
        self.assertEqual(img["accuracy"], 0.5)
        anomaly = reg.get("anomaly_detection_metrics", "metric").compute(
            [{"score": 0.9, "label": 1}, {"score": 0.1, "label": 0},
             {"score": 0.8, "label": 1}, {"score": 0.2, "label": 0}])
        self.assertEqual(anomaly["image_auroc"], 1.0)
        pc = reg.get("pointcloud_registration_metrics", "metric").compute(
            [{"rmse": 0.1, "inlier_ratio": 0.9, "registered": True},
             {"rmse": 0.3, "inlier_ratio": 0.5, "registered": False}])
        self.assertAlmostEqual(pc["rmse"], 0.2)
        self.assertEqual(pc["registration_recall"], 0.5)

    def test_diagnostic_contract(self):
        reg = default_registry()
        plugin = reg.get("image_classification_diagnostics", "diagnostic")
        out = plugin.diagnose([{"id": "1", "gold": "cat", "prediction": "dog"}], {})
        self.assertEqual(out["findings"][0]["kind"], "misclassified")
        self.assertIn("note", out)

    def test_report_contract(self):
        reg = default_registry()
        tmp = tempfile.mkdtemp()
        path = os.path.join(tmp, "r.md")
        text = reg.get("markdown_report", "report").render({"ok": True}, path)
        self.assertTrue(os.path.isfile(path))
        self.assertIn("YueJian", text)


if __name__ == "__main__":
    unittest.main()
