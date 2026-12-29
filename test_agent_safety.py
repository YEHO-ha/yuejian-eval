# -*- coding: utf-8 -*-
import unittest

from agent.contracts import AgentError
from agent.planner import guard_request
from agent.safety import (assert_metric_schema, metric_fingerprint, safety_manifest)


class SafetyTest(unittest.TestCase):
    def test_metric_fingerprint_is_stable(self):
        a = metric_fingerprint()
        b = metric_fingerprint()
        self.assertEqual(a, b)
        self.assertEqual(len(a), 64)

    def test_metric_schema_accepts_relation_and_rejects_missing(self):
        assert_metric_schema({"total": 1, "coverage": 1.0, "scored": 1, "macro_f1": 1.0, "per_class": {}}, "relation")
        with self.assertRaises(ValueError):
            assert_metric_schema({"total": 1}, "relation")
        assert_metric_schema({"total": 1, "scored": 1, "coverage": 1.0, "char_precision": 0,
                              "char_recall": 0, "char_f1": 0}, "generic_character_span")

    def test_manifest_has_rollback_and_policy(self):
        m = safety_manifest()
        self.assertEqual(m["metric_spec_version"], "0.3.0")
        self.assertIn("agent_v0_1_0rc1", m["rollback_baselines"])
        self.assertTrue(m["policy"]["no_training_without_authorization"])
        self.assertTrue(m["policy"]["no_auto_gold_change"])

    def test_guard_rejects_training_and_deletion(self):
        for text in ("开始训练", "删除金标", "把数据外发到外部服务器"):
            with self.assertRaises(AgentError):
                guard_request(text)


if __name__ == "__main__":
    unittest.main()
