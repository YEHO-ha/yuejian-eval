# -*- coding: utf-8 -*-
"""P12-03: explicit plugin authorization and worker boundary tests."""
import hashlib
import os
import tempfile
import unittest

from agent.plugins.external import ExternalPluginError, load_external_plugin


def _sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


class PluginTrustTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.dirname(os.path.abspath(__file__))
        self.example = os.path.join(self.root, "examples", "p11_plugins", "example_metric_plugin.py")
        self.allowed = [os.path.join(self.root, "examples", "p11_plugins")]

    def test_hash_and_directory_are_not_execution_by_themselves(self):
        with self.assertRaises(ExternalPluginError) as ctx:
            load_external_plugin(self.example, allowed_roots=self.allowed,
                                 approved_sha256=_sha(self.example))
        self.assertIn("EXPLICIT_AUTHORIZATION_REQUIRED", str(ctx.exception))

    def test_explicit_execution_uses_worker_and_returns_result(self):
        loaded = load_external_plugin(self.example, allowed_roots=self.allowed,
                                      approved_sha256=_sha(self.example),
                                      expected_kind="metric", allow_execution=True)
        self.assertTrue(loaded["policy"]["explicitly_authorized"])
        self.assertAlmostEqual(loaded["plugin"].compute([("a", "a"), ("a", "b")])["exact_match"], 0.5)

    def test_worker_timeout_is_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "slow_plugin.py")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("""from agent.plugins.base import MetricPlugin
MANIFEST = {"schema":"yuejian.plugin.v1","id":"slow","version":"1.0.0","kind":"metric",
 "contract":{"input":{},"output":{}},"capabilities":{"metrics":["loop"]},"permissions":["read_dataset"],
 "tests":["test_p12_plugin_security.py"]}
class Plugin(MetricPlugin):
    def compute(self, pairs, task=None):
        while True:
            pass
""")
            loaded = load_external_plugin(path, allowed_roots=[tmp], approved_sha256=_sha(path),
                                          expected_kind="metric", allow_execution=True,
                                          timeout_seconds=0.4)
            with self.assertRaises(ExternalPluginError) as ctx:
                loaded["plugin"].compute([("a", "a")])
            self.assertIn("timed out", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
