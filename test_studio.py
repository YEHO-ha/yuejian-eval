"""Studio (render) tests: dashboard additions + escaping/share-safety. Run: python -m unittest test_studio."""
import unittest

import yuejian_eval as y


def fixtures():
    samples = {
        "a": {"id": "a", "question": "问题一", "answer": "苹果SECRET_ANSWER_XYZ<script>alert(1)</script>",
              "group_id": "g1", "lang": "zh",
              "evidence": [{"id": "E1", "text": "苹果属于水果"}],
              "reference": {"relation": "supports", "evidence_ids": ["E1"],
                            "spans": [{"start": 0, "end": 2, "text": "苹果"}]}},
        "b": {"id": "b", "question": "问题二", "answer": "下午三点开会", "group_id": "g1", "lang": "yue",
              "evidence": [{"id": "E1", "text": "会议改到四点"}],
              "reference": {"relation": "refutes", "evidence_ids": ["E1"], "spans": []}},
        "c": {"id": "c", "question": "问题三", "answer": "计划明年上线", "group_id": "g2", "lang": "en",
              "evidence": [{"id": "E1", "text": "证据未提及计划"}],
              "reference": {"relation": "insufficient", "evidence_ids": [], "spans": []}},
    }
    preds = {
        "a": {"status": "completed", "relation": "supports", "evidence_ids": ["E1"],
              "spans": [{"start": 0, "end": 2, "text": "苹果"}]},
        "b": {"status": "completed", "relation": "refutes", "evidence_ids": ["E1"], "spans": []},
        "c": {"status": "completed", "relation": "insufficient", "evidence_ids": [], "spans": []},
    }
    return samples, preds


class StudioTests(unittest.TestCase):
    def _render(self, include_text):
        samples, preds = fixtures()
        result = y.summary(samples, preds)
        return y.render(result, samples, preds, include_text=include_text)

    def test_dashboard_sections_present(self):
        out = self._render(False)
        self.assertIn("分类别指标（三态）", out)
        self.assertIn("最坏情况正常误报率", out)
        self.assertIn("状态分布", out)
        for label in ("支持", "反驳", "证据不足"):
            self.assertIn(label, out)

    def test_per_language_rows(self):
        out = self._render(False)
        for lang in ("zh", "yue", "en"):
            self.assertIn(lang, out)

    def test_share_safe_hides_text(self):
        self.assertNotIn("SECRET_ANSWER_XYZ", self._render(False))

    def test_include_text_and_escaped(self):
        out = self._render(True)
        self.assertIn("SECRET_ANSWER_XYZ", out)
        self.assertIn("&lt;script&gt;alert(1)", out)          # answer fully escaped
        self.assertNotIn("<script>alert(1)", out)             # no raw injection


if __name__ == "__main__":
    unittest.main()
