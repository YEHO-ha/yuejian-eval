"""Label-order resolution tests (r59 mismatch guard)."""
import json
import tempfile
import unittest
from pathlib import Path

from labels import POSITIONAL, resolve, resolve_order


class LabelOrderTest(unittest.TestCase):
    def test_mnli_names_mapped(self):
        self.assertEqual(resolve({0: "entailment", 1: "neutral", 2: "contradiction"}),
                         ("supports", "insufficient", "refutes"))

    def test_none_is_positional(self):
        self.assertEqual(resolve(None), POSITIONAL)
        self.assertEqual(resolve({}), POSITIONAL)

    def test_unrecognized_falls_back_positional(self):
        self.assertEqual(resolve({0: "a", 1: "b", 2: "c"}), POSITIONAL)

    def test_explicit_override(self):
        self.assertEqual(resolve_order("supports,refutes,insufficient"), POSITIONAL)
        self.assertEqual(resolve_order("insufficient,supports,refutes"),
                         ("insufficient", "supports", "refutes"))

    def test_auto_reads_config(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "config.json").write_text(
                json.dumps({"id2label": {"0": "entailment", "1": "neutral", "2": "contradiction"}}),
                encoding="utf-8")
            self.assertEqual(resolve_order("auto", d), ("supports", "insufficient", "refutes"))

    def test_auto_requires_dir(self):
        with self.assertRaises(ValueError):
            resolve_order("auto", None)


if __name__ == "__main__":
    unittest.main()
