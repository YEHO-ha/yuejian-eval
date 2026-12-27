"""Tests for tools/redact.py -- masking sensitive values before sharing."""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import redact  # noqa: E402


class RedactTextTest(unittest.TestCase):
    def test_masks_each_kind(self):
        f = {}
        s = ("C:\\Users\\bob\\x.txt sk-AbCdEf0123456789xyz bob@x.com 13812345678 "
             "10.1.2.3 https://u:p@host/a " + "a" * 40)
        r = redact.redact_text(s, f)
        for original in ("C:\\Users", "sk-AbCdEf", "bob@x.com", "13812345678", "10.1.2.3", "u:p@"):
            self.assertNotIn(original, r)
        for kind in ("win_path", "api_key", "email", "phone_cn", "ipv4", "url_userinfo", "long_hex"):
            self.assertIn(kind, f)

    def test_plain_text_unchanged(self):
        f = {}
        self.assertEqual(redact.redact_text("nothing sensitive here", f), "nothing sensitive here")
        self.assertEqual(f, {})

    def test_obj_recurses(self):
        f = {}
        out = redact.redact_obj({"a": ["see /home/alice/x.txt", 3], "b": {"c": "bob@x.com"}}, f)
        self.assertNotIn("/home/alice", out["a"][0])
        self.assertEqual(out["a"][1], 3)
        self.assertNotIn("bob@x.com", out["b"]["c"])


class RedactFileTest(unittest.TestCase):
    def test_jsonl_roundtrip(self):
        rows = [{"id": 1, "ev": "C:\\Users\\bob\\y.txt"}, {"id": 2, "note": "bob@x.com"}]
        d = tempfile.mkdtemp()
        inp = os.path.join(d, "in.jsonl")
        out = os.path.join(d, "out.jsonl")
        io.open(inp, "w", encoding="utf-8", newline="\n").write(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
        f = redact.redact_file(inp, out)
        got = [json.loads(x) for x in io.open(out, encoding="utf-8") if x.strip()]
        self.assertEqual(len(got), 2)
        self.assertNotIn("C:\\Users", got[0]["ev"])
        self.assertNotIn("bob@x.com", got[1]["note"])
        self.assertEqual(sum(f.values()), 2)

    def test_json_file_and_report(self):
        d = tempfile.mkdtemp()
        inp = os.path.join(d, "in.json")
        out = os.path.join(d, "out.json")
        rep = os.path.join(d, "rep.json")
        io.open(inp, "w", encoding="utf-8", newline="\n").write(json.dumps({"p": "10.1.2.3"}))
        redact.redact_file(inp, out, rep)
        self.assertNotIn("10.1.2.3", io.open(out, encoding="utf-8").read())
        report = json.load(io.open(rep, encoding="utf-8"))
        self.assertEqual(report["total_masked"], 1)
        self.assertEqual(report["by_kind"].get("ipv4"), 1)


if __name__ == "__main__":
    unittest.main()
