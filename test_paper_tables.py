# -*- coding: utf-8 -*-
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import paper_tables  # noqa: E402


def _w(path, obj, bom=False):
    enc = "utf-8-sig" if bom else "utf-8"
    with io.open(path, "w", encoding=enc, newline="\n") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False))


class PaperTablesTest(unittest.TestCase):
    def _spec(self, datafile):
        return {"tables": [{
            "title": "acc_table", "file": datafile, "fmt": ".4f",
            "columns": ["M", "acc", "95%CI", "d", "note"],
            "rows": [
                ["g330", "m/acc", {"ci": ["m/lo", "m/hi"]}, {"ptr": "d/p", "fmt": "%+.2f"}, {"lit": "n/a"}],
            ]}]}

    def test_resolves_and_formats(self):
        d = tempfile.mkdtemp()
        _w(os.path.join(d, "r.json"), {"m": {"acc": 0.8671, "lo": 0.8543, "hi": 0.8796}, "d": {"p": 2.29}})
        md = paper_tables.render_markdown(self._spec("r.json"), d)
        self.assertIn("0.8671", md)
        self.assertIn("[0.8543, 0.8796]", md)
        self.assertIn("+2.29", md)
        self.assertIn("n/a", md)
        self.assertIn("### acc_table", md)

    def test_bom_tolerant(self):
        d = tempfile.mkdtemp()
        _w(os.path.join(d, "r.json"), {"m": {"acc": 0.5, "lo": 0.4, "hi": 0.6}, "d": {"p": 0.0}}, bom=True)
        md = paper_tables.render_markdown(self._spec("r.json"), d)
        self.assertIn("0.5000", md)

    def test_check_mode_detects_drift(self):
        d = tempfile.mkdtemp()
        jp = os.path.join(d, "r.json")
        sp = os.path.join(d, "spec.json")
        md = os.path.join(d, "out.md")
        _w(jp, {"m": {"acc": 0.8671, "lo": 0.8543, "hi": 0.8796}, "d": {"p": 2.29}})
        _w(sp, self._spec("r.json"))
        self.assertEqual(paper_tables.main(["--spec", sp, "--root", d, "--out-md", md]), 0)
        # same data -> check passes
        self.assertEqual(paper_tables.main(["--spec", sp, "--root", d, "--check", md]), 0)
        # mutate data -> regenerated differs from committed md -> drift -> exit 1
        _w(jp, {"m": {"acc": 0.9, "lo": 0.8, "hi": 0.95}, "d": {"p": 1.0}})
        self.assertEqual(paper_tables.main(["--spec", sp, "--root", d, "--check", md]), 1)

    def test_latex_escapes_underscore(self):
        d = tempfile.mkdtemp()
        _w(os.path.join(d, "r.json"), {"m": {"acc": 0.8671, "lo": 0.8543, "hi": 0.8796}, "d": {"p": 2.29}})
        tex = paper_tables.render_latex(self._spec("r.json"), d)
        self.assertIn("\\begin{tabular}", tex)
        self.assertIn("acc\\_table", tex)


if __name__ == "__main__":
    unittest.main()
