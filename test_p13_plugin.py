# -*- coding: utf-8 -*-
"""P13-03: optional plugin, enable state and provenance."""
import json
import os
import tempfile
import unittest

from agent import provenance
from agent.plugins import state


class ProvenanceTest(unittest.TestCase):
    def test_vocabulary_and_default(self):
        self.assertEqual(provenance.normalize(None)["prediction_source"], "unverified")
        self.assertEqual(provenance.normalize("human_gold")["prediction_source"], "human_gold")
        self.assertFalse(provenance.normalize("unverified")["verified"])
        self.assertTrue(provenance.normalize("real_model_prediction")["verified"])
        self.assertEqual(provenance.normalize("made_up")["prediction_source"], "unverified")


class PluginStateTest(unittest.TestCase):
    def test_enable_disable_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(state.is_enabled("yuejian-specialty", tmp))
            state.set_enabled("yuejian-specialty", True, tmp)
            self.assertTrue(state.is_enabled("yuejian-specialty", tmp))
            state.set_enabled("yuejian-specialty", False, tmp)
            self.assertFalse(state.is_enabled("yuejian-specialty", tmp))


class OptionalPluginTest(unittest.TestCase):
    def test_manifest_is_optional_and_has_no_internal_paths(self):
        root = os.path.join(os.getcwd(), "examples", "yuejian_plugin")
        with open(os.path.join(root, "manifest.json"), encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertFalse(data["default_enabled"])
        text = json.dumps(data, ensure_ascii=False)
        for forbidden in ("120.77.", "v84work", "C:\\Users", "/data/audio", "yehaochuan"):
            self.assertNotIn(forbidden, text)

    def test_not_configured_is_explicit(self):
        import importlib.util
        path = os.path.join(os.getcwd(), "examples", "yuejian_plugin", "yuejian_plugin.py")
        spec = importlib.util.spec_from_file_location("yj_optional_plugin", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        old = {k: os.environ.pop(k, None) for k in
               ("YJ_YUEJIAN_MODEL_PATH", "YJ_YUEJIAN_DATA_CONTRACT", "YJ_YUEJIAN_LABEL_MAP")}
        try:
            self.assertEqual(mod.health()["status"], "NOT_CONFIGURED")
            with self.assertRaises(RuntimeError):
                mod.build_task_spec("data", "model")
        finally:
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
