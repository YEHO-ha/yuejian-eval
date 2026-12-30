# -*- coding: utf-8 -*-
import inspect
import unittest

from agent.contracts import AgentError
from agent.generic_eval import LocalHFAdapter
from agent.model_adapters import HFClassificationAdapter


class LocalModelAdapterTest(unittest.TestCase):
    def test_missing_model_is_explicit(self):
        with self.assertRaises(AgentError):
            LocalHFAdapter({"type": "hf_local", "name": "x"}, {"model": {"path": "/no/such/model"}})

    def test_predict_accepts_explicit_cpu_device(self):
        sig = inspect.signature(HFClassificationAdapter.predict)
        self.assertIn("device", sig.parameters)

    def test_local_adapter_is_not_precomputed(self):
        self.assertTrue(LocalHFAdapter.uses_model)


if __name__ == "__main__":
    unittest.main()
