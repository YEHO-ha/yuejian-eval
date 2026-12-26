"""Tests for tools/source_screen.py (raw -> canonical annotation candidate pool)."""
import io
import json
import os
import tempfile
import unittest

import tools.source_screen as ss


def _recs(rows):
    return rows


class BuildTest(unittest.TestCase):
    def _base(self):
        return [
            {"record_id": "a1", "task": "FC-1", "license_recorded": "CC-BY-4.0",
             "payload": {"text": "喂遲啲去唔去旅行啊？"}, "quality_flags": []},
            {"record_id": "a2", "task": "FC-1", "license_recorded": "CC-BY-4.0",
             "payload": {"text": "短"}, "quality_flags": []},
            {"record_id": "a3", "task": "FC-2", "license_recorded": "", "payload": {"text": "好長嘅一句說話內容"},
             "quality_flags": ["low_quality"]},
        ]

    def test_dotted_mapping_and_canonical(self):
        m = ss.parse_map("id=record_id,claim=payload.text,group=task,license=license_recorded")
        out, rep = ss.build(self._base(), m, source_name="hkcancor", min_len=5,
                             drop_flags_field="quality_flags", require_license=True)
        self.assertEqual(len(out), 1)  # a2 short, a3 flagged+no license
        r = out[0]
        self.assertEqual(r["id"], "a1")
        self.assertEqual(r["source_id"], "hkcancor")
        self.assertEqual(r["group_id"], "hkcancor/FC-1")
        self.assertEqual(r["claim"], "喂遲啲去唔去旅行啊？")
        self.assertIsNone(r["relation"])
        self.assertIsNone(r["unknown"])
        self.assertIsNone(r["char_span"])
        self.assertEqual(r["license"], "CC-BY-4.0")
        self.assertEqual(rep["dropped"].get("short_claim"), 1)
        self.assertEqual(rep["dropped"].get("flagged"), 1)
        self.assertNotIn("no_license", rep["dropped"])  # a3 dropped at flagged check first

    def test_evidence_list_join_and_label(self):
        rows = [{"id": "n1", "premise": ["句子一。", {"text": "句子二。"}], "hypothesis": "說法。", "label": "entailment"}]
        m = ss.parse_map("id=id,claim=hypothesis,evidence=premise,label=label")
        out, _ = ss.build(rows, m, source_name="nli")
        self.assertEqual(out[0]["evidence"], "句子一。\n句子二。")
        self.assertEqual(out[0]["evidence_count"], 1)
        self.assertEqual(out[0]["source_label"], "entailment")
        self.assertEqual(out[0]["group_id"], "nli/nli")  # no group field -> source default

    def test_dedup_claim(self):
        rows = [{"c": "同一句"}, {"c": "同一句"}, {"c": "另一句內容"}]
        m = ss.parse_map("claim=c")
        out, rep = ss.build(rows, m, dedup_claim=True)
        self.assertEqual(len(out), 2)
        self.assertEqual(rep["dropped"].get("dup_claim"), 1)

    def test_empty_claim_dropped(self):
        rows = [{"c": ""}, {"c": "有內容的一句"}]
        m = ss.parse_map("claim=c")
        out, rep = ss.build(rows, m)
        self.assertEqual(len(out), 1)
        self.assertEqual(rep["dropped"].get("empty_claim"), 1)

    def test_license_default_and_report(self):
        rows = [{"c": "句子內容一"}, {"c": "句子內容二"}]
        m = ss.parse_map("claim=c")
        out, rep = ss.build(rows, m, source_name="s", license_default="CC0")
        self.assertEqual(out[0]["license"], "CC0")
        self.assertEqual(rep["licenses"], {"CC0": 2})
        self.assertEqual(rep["by_source"], {"s": 2})
        self.assertIn("median", rep["claim_len"])

    def test_require_license_drops(self):
        rows = [{"c": "有許可嘅句", "lic": "CC-BY"}, {"c": "冇許可嘅句", "lic": ""}]
        m = ss.parse_map("claim=c,license=lic")
        out, rep = ss.build(rows, m, require_license=True)
        self.assertEqual(len(out), 1)
        self.assertEqual(rep["dropped"].get("no_license"), 1)

    def test_bad_map_raises(self):
        with self.assertRaises(ValueError):
            ss.parse_map("claimonly")


class CliTest(unittest.TestCase):
    def _write(self, rows):
        fd, p = tempfile.mkstemp(suffix=".jsonl")
        with io.open(fd, "w", encoding="utf-8", newline="\n") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        return p

    def test_cli_end_to_end(self):
        src = self._write([{"record_id": "x1", "task": "T", "license_recorded": "CC-BY-4.0", "payload": {"text": "一句完整嘅說話"}, "quality_flags": []}])
        d = tempfile.mkdtemp()
        out = os.path.join(d, "cand.jsonl"); rep = os.path.join(d, "rep.json")
        rc = ss.main(["--src", src, "--map", "id=record_id,claim=payload.text,group=task,license=license_recorded",
                      "--source-name", "hkcancor", "--min-len", "5", "--drop-if-flags", "quality_flags",
                      "--require-license", "--out", out, "--report", rep])
        self.assertEqual(rc, 0)
        with io.open(out, encoding="utf-8") as fh:
            rows = [json.loads(l) for l in fh]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source_id"], "hkcancor")
        self.assertTrue(os.path.exists(rep))

    def test_cli_no_src_exit2(self):
        self.assertEqual(ss.main(["--out", "x.jsonl"]), 2)

    def test_cli_bad_map_exit2(self):
        src = self._write([{"c": "x"}])
        self.assertEqual(ss.main(["--src", src, "--map", "bogus", "--out", "x.jsonl"]), 2)


if __name__ == "__main__":
    unittest.main()
