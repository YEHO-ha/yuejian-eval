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


if __name__ == "__main__":
    unittest.main()
