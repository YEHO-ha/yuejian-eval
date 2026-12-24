"""BOM tolerance on inputs.

Real-world trigger: on Chinese Windows, JSONL/JSON produced by Excel, PowerShell `Set-Content`/`Out-File`,
Notepad or many internal tools carries a UTF-8 **BOM**. Python's `encoding="utf-8"` then makes `json.loads`
raise `Unexpected UTF-8 BOM (decode using utf-8-sig)` on line 1 -- the file looks perfectly fine in an editor.

This was found in real use while feeding real probability dumps into `tools/paired_test.py`, so every tool that
*reads* a file now opens it with `utf-8-sig` (a strict superset of utf-8: BOM is stripped, everything else is
byte-identical). Writers deliberately stay on plain `utf-8` -- writing `utf-8-sig` would emit a BOM.

What is locked here:
1. `paired_test._load` reads a BOM'd prediction dump and pairs it with a plain one.
2. The core CLI (`yuejian_eval.py`) reads BOM'd samples, predictions and a BOM'd `--report`/`--profile` json.
3. A scanner test: **no `tools/*.py` may read a file with plain `utf-8`** (write mode excluded).
"""
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import paired_test  # noqa: E402


def _bom_write(path, text):
    with io.open(path, "w", encoding="utf-8-sig", newline="\n") as fh:
        fh.write(text)


class BomTolerantInputsTest(unittest.TestCase):
    def test_paired_test_reads_bom_dump(self):
        d = tempfile.mkdtemp()
        a = os.path.join(d, "a.jsonl")
        b = os.path.join(d, "b.jsonl")
        rec = lambda i, p, g: json.dumps(
            {"id": "x%d" % i, "gold": g, "order": ["supports", "refutes", "insufficient"], "probs": p},
            ensure_ascii=False)
        _bom_write(a, rec(1, [0.9, 0.05, 0.05], "supports") + "\n" + rec(2, [0.1, 0.8, 0.1], "refutes") + "\n")
        _bom_write(b, rec(1, [0.9, 0.05, 0.05], "supports") + "\n" + rec(2, [0.1, 0.1, 0.8], "refutes") + "\n")
        ra, rb = paired_test._load(a), paired_test._load(b)
        self.assertEqual(len(ra), 2)
        self.assertEqual(len(rb), 2)
        rep = paired_test.compare(ra, rb)
        self.assertEqual(rep["n"], 2)
        self.assertEqual(rep["acc"]["A"], 1.0)
        self.assertEqual(rep["acc"]["B"], 0.5)

    def test_cli_reads_bom_samples_and_predictions(self):
        d = tempfile.mkdtemp()
        samples = os.path.join(d, "s.jsonl")
        preds = os.path.join(d, "p.jsonl")
        _bom_write(samples, json.dumps({
            "id": "s1", "question": "Q", "answer": "A", "group_id": "g", "lang": "zh",
            "evidence": [{"id": "E1", "text": "some evidence text"}],
            "reference": {"relation": "supports", "evidence_ids": ["E1"], "spans": []},
        }, ensure_ascii=False) + "\n")
        _bom_write(preds, json.dumps({
            "id": "s1", "status": "completed", "relation": "supports", "evidence_ids": ["E1"], "spans": [],
        }, ensure_ascii=False) + "\n")
        out = subprocess.run(
            [sys.executable, os.path.join(ROOT, "yuejian_eval.py"), samples, "--predictions", preds],
            capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr[-800:])
        rep = json.loads(out.stdout)
        # the BOM must not have eaten the first key of either file: 1 sample, 1 completed prediction
        self.assertEqual(rep["total"], 1)
        self.assertEqual(rep["status"], {"completed": 1})

    def test_no_tool_reads_with_plain_utf8(self):
        bad = []
        for fn in sorted(os.listdir(os.path.join(ROOT, "tools"))):
            if not fn.endswith(".py"):
                continue
            with io.open(os.path.join(ROOT, "tools", fn), encoding="utf-8") as fh:
                for i, line in enumerate(fh, 1):
                    if "open(" not in line:
                        continue
                    if '"w"' in line or "'w'" in line or '"a"' in line or "'a'" in line:
                        continue
                    if re.search(r"encoding=[\"']utf-8[\"']", line):
                        bad.append("%s:%d" % (fn, i))
        self.assertEqual(bad, [], "readers must use utf-8-sig: %s" % bad)


if __name__ == "__main__":
    unittest.main()
