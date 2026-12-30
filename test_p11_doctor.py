# -*- coding: utf-8 -*-
import os
import unittest

from agent.doctor import run_doctor


class DoctorTest(unittest.TestCase):
    def test_doctor_checks_frozen_hashes_without_model_or_network(self):
        result = run_doctor()
        self.assertTrue(result["ok"])
        codes = {c["code"]: c for c in result["checks"]}
        for key in ("ENGINE_YUEJIAN_EVAL_PY", "ENGINE_BACKENDS_PY", "ENGINE_SPAN_BACKEND_PY"):
            self.assertTrue(codes[key]["ok"])
        self.assertTrue(codes["WRITE_TEMP"]["ok"])
        self.assertIn("OPTIONAL_TORCH", codes)


if __name__ == "__main__":
    unittest.main()
