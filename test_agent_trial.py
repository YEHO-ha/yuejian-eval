# -*- coding: utf-8 -*-
import unittest

from agent.contracts import AgentError
from agent.trial import score_responses, validate_packet


def packet():
    return {
        "cases": [
            {"case_id": "c1", "claim": "claim 1", "evidence": "evidence 1",
             "model_a": {"prediction": "supports"}, "model_b": {"prediction": "refutes"},
             "expected_relation": "supports", "review_fields": {}},
            {"case_id": "c2", "claim": "claim 2", "evidence": "evidence 2",
             "model_a": {"prediction": "insufficient"}, "model_b": {"prediction": "supports"},
             "expected_relation": "refutes", "review_fields": {}},
        ]
    }


class AgentTrialTest(unittest.TestCase):
    def test_validate_packet(self):
        self.assertTrue(validate_packet(packet()))

    def test_duplicate_case_is_rejected(self):
        p = packet()
        p["cases"].append(dict(p["cases"][0]))
        with self.assertRaises(AgentError):
            validate_packet(p)

    def test_score_responses(self):
        p = packet()
        responses = {
            "c1": {"review_fields": {"human_relation": "supports"}},
            "c2": {"review_fields": {"human_relation": "insufficient"}},
        }
        result = score_responses(p, responses)
        self.assertEqual(result["summary"]["n_scored"], 2)
        self.assertEqual(result["summary"]["human_accuracy"], 0.5)
        self.assertEqual(result["summary"]["model_a_accuracy"], 0.5)
        self.assertEqual(result["summary"]["model_b_accuracy"], 0.0)

    def test_missing_response_is_counted(self):
        result = score_responses(packet(), {"c1": {"review_fields": {"human_relation": "supports"}}})
        self.assertEqual(result["summary"]["n_scored"], 1)
        self.assertEqual(result["summary"]["n_missing"], 1)
        self.assertEqual(result["summary"]["missing_case_ids"], ["c2"])


if __name__ == "__main__":
    unittest.main()
