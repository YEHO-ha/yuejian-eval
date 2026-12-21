"""Rule-based evidence selector tests. python -m unittest test_rule_select"""
import unittest

from tools.rule_select import parse_rule, select_index, select_by_question, filter_samples


class RuleSelectTest(unittest.TestCase):
    def test_parse_rule(self):
        self.assertEqual(parse_rule('只採納修訂次數較多嘅一份'), 'revision')
        self.assertEqual(parse_rule('以區外居民嘅適用條款為準'), 'region')
        self.assertEqual(parse_rule('忽略過期嘅內容'), 'expiry')
        self.assertIsNone(parse_rule('something else'))

    def test_revision_higher_count(self):
        texts = ['修訂次數13｜A', '修訂次數9｜B']
        self.assertEqual(select_index(texts, 'revision'), 0)
        self.assertEqual(select_index(['修訂次數2｜A', '修訂次數7｜B'], 'revision'), 1)

    def test_region_other_region(self):
        texts = ['其他地區適用｜X', '本區適用｜Y']
        self.assertEqual(select_index(texts, 'region'), 0)
        self.assertEqual(select_index(['本區適用｜Y', '其他地區適用｜X'], 'region'), 1)

    def test_expiry_still_valid(self):
        texts = ['已經失效｜A', '仍然有效｜B']
        self.assertEqual(select_index(texts, 'expiry'), 1)

    def test_select_by_question(self):
        texts = ['本區適用｜Y', '其他地區適用｜X']
        self.assertEqual(select_by_question('以區外居民嘅適用條款為準', texts), 1)

    def test_filter_samples_keeps_applicable_only(self):
        samples = [
            {"id": "a", "question": "只採納修訂次數較多嘅一份",
             "evidence": [{"id": "x", "text": "修訂次數9｜A"}, {"id": "y", "text": "修訂次數13｜B"}]},
            {"id": "b", "question": "以區外居民嘅適用條款為準",
             "evidence": [{"id": "x", "text": "本區適用｜A"}, {"id": "y", "text": "其他地區適用｜B"}]},
        ]
        out, kept = filter_samples(samples)
        self.assertEqual(kept, 2)
        self.assertEqual(out[0]["evidence"], [{"id": "y", "text": "修訂次數13｜B"}])
        self.assertEqual(out[1]["evidence"], [{"id": "y", "text": "其他地區適用｜B"}])


if __name__ == '__main__':
    unittest.main()
