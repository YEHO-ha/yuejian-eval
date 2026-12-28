# -*- coding: utf-8 -*-
import unittest

from agent.contracts import AgentError, validate_task_spec


class AgentContractsTest(unittest.TestCase):
    def test_relation_spec_defaults(self):
        spec = validate_task_spec({"task": "relation_eval", "model_path": "/data/x", "dataset": "/tmp/d.jsonl"})
        self.assertEqual(spec["labels"], ["supports", "refutes", "insufficient"])
        self.assertTrue(spec["constraints"]["no_training"])
        self.assertEqual(spec["max_length"], 384)

    def test_reject_unsafe_constraint(self):
        with self.assertRaises(AgentError):
            validate_task_spec({"task": "relation_eval", "model_path": "/data/x", "dataset": "/tmp/d.jsonl",
                                "constraints": {"no_training": False}})

    def test_reject_missing_dataset(self):
        with self.assertRaises(AgentError):
            validate_task_spec({"task": "relation_eval", "model_path": "/data/x"})


if __name__ == "__main__":
    unittest.main()
