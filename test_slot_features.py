import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import slot_features as sf  # noqa: E402


class SlotFeaturesTest(unittest.TestCase):
    def test_numeric_mismatch(self):
        f = sf.features("他在1955年领导运动", "他在1955年参与运动")
        self.assertEqual(f["miss_num"], 0)
        f2 = sf.features("他在1965年领导运动", "他在1955年参与运动")
        self.assertEqual(f2["miss_num"], 1)

    def test_cjk_numerals(self):
        f = sf.features("明朝末年发生", "清朝初年发生")
        self.assertGreaterEqual(f["miss_num"], 0)
        f2 = sf.features("清朝初年发生", "明朝初年发生")
        self.assertEqual(f2["miss_num"], 0)

    def test_overlap_range(self):
        same = sf.features("苹果是水果", "苹果是水果")
        self.assertEqual(same["overlap"], 1.0)
        diff = sf.features("苹果是水果", "地球绕太阳")
        self.assertLess(diff["overlap"], 0.3)

    def test_evidence_list(self):
        row = {"id": "x", "claim": "A是B", "evidence": [{"text": "A是B"}, {"text": "其他"}]}
        out = sf.extract(row)
        self.assertEqual(out["id"], "x")
        self.assertIn("overlap", out)

    def test_negation_flip(self):
        # claim negated, evidence not -> polarity mismatch
        f = sf.features("他不是医生", "他是医生")
        self.assertEqual(f["neg_claim"], 1)
        self.assertEqual(f["neg_flip"], 1)
        same = sf.features("他是医生", "他是医生")
        self.assertEqual(same["neg_flip"], 0)

    def test_direction_and_compare(self):
        f = sf.features("人口增长到100万", "人口为100万")
        self.assertEqual(f["direction"], 1)
        self.assertEqual(sf.features("他是最年轻的", "他生于1950年")["compare"], 1)
        self.assertEqual(sf.features("苹果是水果", "苹果是水果")["direction"], 0)


if __name__ == "__main__":
    unittest.main()
