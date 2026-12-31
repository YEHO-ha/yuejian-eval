# -*- coding: utf-8 -*-
import hashlib
import os
import unittest

from agent.frozen import FROZEN_ENGINE_SHA
from agent.plugins.external import ExternalPluginError, load_external_plugin
from agent.plugins.registry import default_registry

ROOT = os.path.dirname(os.path.abspath(__file__))


def _sha(name):
    h = hashlib.sha256()
    with open(os.path.join(ROOT, name), "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


class ExternalPluginTest(unittest.TestCase):
    def test_external_plugin_loads_without_engine_change(self):
        before = {name: _sha(name) for name in FROZEN_ENGINE_SHA}
        path = os.path.join(ROOT, "examples", "p11_plugins", "example_metric_plugin.py")
        loaded = load_external_plugin(
            path, allowed_roots=[os.path.join(ROOT, "examples", "p11_plugins")],
            approved_sha256=hashlib.sha256(open(path, "rb").read()).hexdigest(),
            expected_kind="metric", allow_execution=True)
        self.assertEqual(loaded["manifest"]["id"], "p11_demo_exact_match")
        result = loaded["plugin"].compute([("a", "a"), ("a", "b")])
        self.assertAlmostEqual(result["exact_match"], 0.5)
        after = {name: _sha(name) for name in FROZEN_ENGINE_SHA}
        self.assertEqual(before, after)

    def test_external_plugin_rejects_bad_hash_and_outside_root(self):
        path = os.path.join(ROOT, "examples", "p11_plugins", "example_metric_plugin.py")
        with self.assertRaises(ExternalPluginError):
            load_external_plugin(path, allowed_roots=[os.path.join(ROOT, "examples", "p11_plugins")],
                                 approved_sha256="0" * 64)
        with self.assertRaises(ExternalPluginError):
            load_external_plugin(path, allowed_roots=[os.path.join(ROOT, "agent")],
                                 approved_sha256=hashlib.sha256(open(path, "rb").read()).hexdigest())

    def test_external_plugin_registers_in_registry(self):
        path = os.path.join(ROOT, "examples", "p11_plugins", "example_metric_plugin.py")
        reg = default_registry()
        loaded = load_external_plugin(
            path, allowed_roots=[os.path.join(ROOT, "examples", "p11_plugins")],
            approved_sha256=hashlib.sha256(open(path, "rb").read()).hexdigest(),
            expected_kind="metric", register_into=reg, allow_execution=True)
        self.assertEqual(reg.get("p11_demo_exact_match", "metric"), loaded["plugin"])
        self.assertIn("p11_demo_exact_match", [x["id"] for x in reg.list("metric")])


if __name__ == "__main__":
    unittest.main()
