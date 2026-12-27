# -*- coding: utf-8 -*-
"""redact: mask sensitive values in prediction/report files before sharing.

Pure stdlib. Masks absolute paths (Windows / typical Unix home|tmp|data), API keys /
bearer tokens / long hex secrets, emails, CN mobile phones, IPv4 addresses, and URL
userinfo. Works on JSON, JSONL and plain text/HTML (chosen by extension). Emits a
redacted copy plus an optional findings report (counts per kind, no original values).

CLI:
  python -m yuejian_tools.redact --in file.jsonl --out clean.jsonl [--report findings.json]
  python -m yuejian_tools.redact --selftest
  python -m yuejian_tools.redact --demo
"""
import argparse
import io
import json
import os
import re
import sys

__all__ = ["redact_text", "redact_obj", "main"]

_PATTERNS = [
    ("bearer", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-]{12,}")),
    ("api_key", re.compile(r"\b(?:sk|pk|ghp|gho|ghs|xox[baprs])[-_][A-Za-z0-9_\-]{12,}\b")),
    ("win_path", re.compile(r"[A-Za-z]:\\(?:[^\\\s\"'<>|:*?]+\\)*[^\\\s\"'<>|:*?]*")),
    ("unix_path", re.compile(r"(?<![\w.])/(?:home|Users|tmp|data|opt|root|var)(?:/[\w.\-]+)+/?")),
    ("url_userinfo", re.compile(r"(\w+://)[^/\s:@]+:[^/\s@]+@")),
    ("email", re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")),
    ("phone_cn", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("long_hex", re.compile(r"\b[A-Fa-f0-9]{32,}\b")),
    ("ipv4", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
]
_TOKEN = {
    "bearer": "[REDACTED_TOKEN]", "api_key": "[REDACTED_KEY]", "win_path": "[REDACTED_PATH]",
    "unix_path": "[REDACTED_PATH]", "url_userinfo": r"\1[REDACTED_USERINFO]@",
    "email": "[REDACTED_EMAIL]", "phone_cn": "[REDACTED_PHONE]", "long_hex": "[REDACTED_HEX]",
    "ipv4": "[REDACTED_IP]",
}


def redact_text(s, findings):
    if not isinstance(s, str):
        return s
    for kind, pat in _PATTERNS:
        def _rep(m):
            findings[kind] = findings.get(kind, 0) + 1
            tok = _TOKEN[kind]
            return m.expand(tok) if "\\" in tok else tok
        s = pat.sub(_rep, s)
    return s


def redact_obj(o, findings):
    if isinstance(o, str):
        return redact_text(o, findings)
    if isinstance(o, list):
        return [redact_obj(x, findings) for x in o]
    if isinstance(o, dict):
        return {k: redact_obj(v, findings) for k, v in o.items()}
    return o


def _read(p):
    return io.open(p, encoding="utf-8-sig").read()


def _redact_jsonl(text, findings):
    out = []
    for line in text.splitlines():
        if not line.strip():
            out.append(line)
            continue
        try:
            obj = json.loads(line)
        except Exception:
            out.append(redact_text(line, findings))
            continue
        out.append(json.dumps(redact_obj(obj, findings), ensure_ascii=False))
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def _redact_json(text, findings):
    try:
        return json.dumps(redact_obj(json.loads(text), findings), ensure_ascii=False, indent=2) + "\n"
    except Exception:
        return redact_text(text, findings)


def redact_file(inp, out, report=None):
    text = _read(inp)
    ext = os.path.splitext(inp)[1].lower()
    findings = {}
    if ext == ".jsonl":
        res = _redact_jsonl(text, findings)
    elif ext == ".json":
        res = _redact_json(text, findings)
    else:
        res = redact_text(text, findings)
    io.open(out, "w", encoding="utf-8", newline="\n").write(res)
    if report:
        io.open(report, "w", encoding="utf-8", newline="\n").write(
            json.dumps({"input": os.path.basename(inp), "output": os.path.basename(out),
                        "total_masked": sum(findings.values()), "by_kind": dict(sorted(findings.items()))},
                       ensure_ascii=False, indent=2) + "\n")
    return findings


def _selftest():
    sample = ('path C:\\Users\\bob\\secret\\data.jsonl key sk-AbCdEf0123456789xyz '
              'mail bob@example.com tel 13812345678 ip 10.1.2.3 url https://u:p@host/x '
              'hex ' + "a" * 40)
    f = {}
    r = redact_text(sample, f)
    assert "C:\\Users" not in r and "sk-AbCdEf" not in r and "bob@example.com" not in r
    assert "13812345678" not in r and "10.1.2.3" not in r and "u:p@" not in r
    for k in ("win_path", "api_key", "email", "phone_cn", "ipv4", "url_userinfo", "long_hex"):
        assert k in f, k
    assert redact_text("nothing sensitive here", {}) == "nothing sensitive here"
    obj = redact_obj({"claim": "ok", "ev": "see /home/alice/x.txt"}, {})
    assert "/home/alice" not in obj["ev"]
    print(json.dumps({"selftest": "ok", "kinds": sorted(f.keys())}, ensure_ascii=False))
    return 0


def _demo():
    f = {}
    print(redact_text("C:\\Users\\me\\a.txt bob@x.com 13900001111", f))
    print(json.dumps({"demo_kinds": sorted(f)}, ensure_ascii=False))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Mask sensitive values before sharing (offline, stdlib).")
    ap.add_argument("--in", dest="inp", help="input .json/.jsonl/.txt/.html")
    ap.add_argument("--out", dest="out", help="redacted output path")
    ap.add_argument("--report", help="optional findings JSON path")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()
    if a.demo:
        return _demo()
    if not a.inp or not a.out:
        ap.error("--in and --out are required (or use --selftest/--demo)")
    f = redact_file(a.inp, a.out, a.report)
    print(json.dumps({"ok": True, "total_masked": sum(f.values()), "by_kind": f}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
