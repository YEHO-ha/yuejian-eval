# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from agent.contracts import AgentError
from agent.task_parser import parse_task


def _config(root):
    models = {}
    for alias, name, task in (("g330", "g330_45_s17", "relation_eval"),
                              ("h0", "h0_mmbert", "span_eval")):
        path = os.path.join(root, "models", name)
        os.makedirs(path)
        models[alias] = {"path": path, "task": task, "family": alias,
                         "weights": {"model.safetensors": "0" * 64},
                         "authorization": {"approved": True, "scope": "local_evaluation"}}
    data = os.path.join(root, "nat_tristate_dev2_softfull.jsonl")
    with open(data, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("{}\n")
    cfg = {"models": models, "datasets": {"dev2": data},
           "allowed_roots": [root], "data_roots": [root], "runs_root": os.path.join(root, "runs")}
    path = os.path.join(root, "local.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(cfg, fh)
    return path


class AgentParserTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["YJ_AGENT_CONFIG"] = _config(self._tmp.name)

    def tearDown(self):
        os.environ.pop("YJ_AGENT_CONFIG", None)
        self._tmp.cleanup()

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
