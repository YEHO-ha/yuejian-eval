# -*- coding: utf-8 -*-
"""P14 security boundaries: import aliases, size/type checks, plugin env allowlist."""
import json
import os
import tempfile
import unittest

from agent import p14_workspace
from agent.contracts import AgentError
from agent.plugins import external


class SecurityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self._old = os.environ.get("YJ_WORKSPACE")
        os.environ["YJ_WORKSPACE"] = os.path.join(self.tmp.name, "ws")

    def tearDown(self):
        if self._old is None:
            os.environ.pop("YJ_WORKSPACE", None)
        else:
            os.environ["YJ_WORKSPACE"] = self._old

    def test_alias_cannot_escape_workspace(self):
        with self.assertRaises(AgentError):
            p14_workspace.register_dataset("../evil", data=b'{"id":"1"}\n', filename="a.jsonl")
        with self.assertRaises(AgentError):
            p14_workspace.register_dataset("a/b", data=b'{"id":"1"}\n', filename="a.jsonl")

    def test_unsupported_extension_and_bad_json_are_rejected(self):
        with self.assertRaises(AgentError):
            p14_workspace.register_dataset("bad", data=b"abc", filename="a.exe")
        with self.assertRaises(AgentError):
            p14_workspace.register_dataset("badjson", data=b"not-json\n", filename="a.jsonl")

    def test_plugin_worker_env_drops_credentials_and_proxies(self):
        old = dict(os.environ)
        try:
            os.environ["SECRET_TOKEN"] = "should-not-leak"
            os.environ["HTTPS_PROXY"] = "http://proxy.example"
            os.environ["AWS_SECRET_ACCESS_KEY"] = "nope"
            env = external._worker_env(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), False)
            self.assertNotIn("SECRET_TOKEN", env)
            self.assertNotIn("HTTPS_PROXY", env)
            self.assertNotIn("AWS_SECRET_ACCESS_KEY", env)
            self.assertEqual(env["YJ_PLUGIN_ALLOW_NETWORK"], "0")
            self.assertIn("PYTHONPATH", env)
        finally:
            os.environ.clear()
            os.environ.update(old)

    def test_model_directory_requires_weights_and_config(self):
        d = os.path.join(self.tmp.name, "empty_model")
        os.makedirs(d)
        with self.assertRaises(AgentError):
            p14_workspace.register_model("m", d)


if __name__ == "__main__":
    unittest.main()
