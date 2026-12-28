# -*- coding: utf-8 -*-
import unittest

from agent.contracts import AgentError
from agent.task_parser import parse_task


class AgentParserTest(unittest.TestCase):
    def test_parse_chinese_relation_task(self):
        spec = parse_task("用 g330 在 dev2 上做三态评测，并诊断 supports 错误")
        self.assertEqual(spec["task"], "relation_eval")
        self.assertEqual(spec["model_id"], "g330")
        self.assertTrue(spec["model_path"].endswith("g330_45_s17"))
        self.assertTrue(spec["dataset"].endswith("nat_tristate_dev2_softfull.jsonl"))
        self.assertEqual(spec["labels"], ["supports", "refutes", "insufficient"])
        self.assertEqual(spec["plan"], ["relation_eval", "diagnose", "report"])

    def test_parse_span_task(self):
        spec = parse_task("用 H0 对 /tmp/span_dev.jsonl 做字符级定位评测")
        self.assertEqual(spec["task"], "span_eval")
        self.assertEqual(spec["model_id"], "h0")
        self.assertEqual(spec["dataset"], "/tmp/span_dev.jsonl")
        self.assertEqual(spec["plan"][0], "span_infer")

    def test_missing_dataset_is_rejected(self):
        with self.assertRaises(AgentError):
            parse_task("用 g330 做评测")

    def test_unknown_model_is_rejected(self):
        with self.assertRaises(AgentError):
            parse_task("用 g999 在 dev2 上做评测")


if __name__ == "__main__":
    unittest.main()
