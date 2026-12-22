import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import compose  # noqa: E402


class ComposeTest(unittest.TestCase):
    def test_routes_by_lang(self):
        preds = {"zh": {"a": "supports", "b": "refutes"}, "yue": {"c": "insufficient"}}
        lang = {"a": "zh", "b": "zh", "c": "yue"}
        composed, missing = compose.compose(preds, lang, {"zh": "zh", "yue": "yue"})
        self.assertEqual(composed, {"a": "supports", "b": "refutes", "c": "insufficient"})
        self.assertEqual(missing, [])

    def test_missing_model_key(self):
        preds = {"zh": {"a": "supports"}}
        lang = {"a": "zh", "z": "fr"}
        composed, missing = compose.compose(preds, lang, {"zh": "zh"})
        self.assertEqual(composed, {"a": "supports"})
        self.assertEqual(len(missing), 1)

    def test_metrics_macro(self):
        gold = {"a": "supports", "b": "refutes", "c": "insufficient"}
        preds = {"a": "supports", "b": "supports", "c": "insufficient"}
        m = compose.metrics(preds, gold)
        self.assertEqual(m["n"], 3)
        self.assertAlmostEqual(m["accuracy"], 2 / 3, places=4)
        self.assertIn("macro_F1", m)

    def test_default_fallback(self):
        preds = {"zh": {"a": "supports", "b": "refutes"}}
        lang = {"a": "zh", "b": "fr", "c": "ja"}
        composed, missing = compose.compose(preds, lang, {"zh": "zh"}, default_model="zh")
        self.assertEqual(composed, {"a": "supports", "b": "refutes"})
        self.assertEqual(missing, [("c", "ja")])  # b fell back to zh; c has no pred anywhere

    def test_cli_lang_key(self):
        with tempfile.TemporaryDirectory() as d:
            samples = os.path.join(d, "s.jsonl")
            with open(samples, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "a", "locale": "yue", "reference": {"relation": "supports"}})+"\n")
            yue = os.path.join(d, "yue.jsonl")
            open(yue, "w", encoding="utf-8").write(json.dumps({"id": "a", "pred": "supports"})+"\n")
            rc = compose.main(["--samples", samples, "--pred", "yue="+yue,
                               "--lang-map", "yue=yue", "--lang-key", "locale"])
            self.assertEqual(rc, 0)

    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            samples = os.path.join(d, "s.jsonl")
            with open(samples, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "a", "lang": "zh", "reference": {"relation": "supports"}})+"\n")
                fh.write(json.dumps({"id": "c", "lang": "yue", "reference": {"relation": "insufficient"}})+"\n")
            zh = os.path.join(d, "zh.jsonl")
            yue = os.path.join(d, "yue.jsonl")
            open(zh, "w", encoding="utf-8").write(json.dumps({"id": "a", "pred": "supports"})+"\n")
            open(yue, "w", encoding="utf-8").write(json.dumps({"id": "c", "pred": "insufficient"})+"\n")
            out = os.path.join(d, "comp.jsonl")
            rc = compose.main(["--samples", samples, "--pred", "zh="+zh, "--pred", "yue="+yue,
                               "--lang-map", "zh=zh,yue=yue", "--out", out])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(out))
            self.assertEqual(open(out, encoding="utf-8").read().count("\n"), 2)


if __name__ == "__main__":
    unittest.main()
