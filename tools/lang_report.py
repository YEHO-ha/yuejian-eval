"""lang_report: one-command cross-language (or cross-condition) diagnostic with a self-contained offline HTML.

Compares two arms over the SAME item set (e.g. zh-claim model vs yue-claim model, or two checkpoints):
  - per-arm calibration: accuracy, ECE(10), AURC, and the declared-rule ship/hold decision + chosen band,
  - the A->B shift: accuracy delta, 4-way transition (both_right / a_right_b_wrong / a_wrong_b_right / both_wrong)
    and asymmetry (reused from tools/xling_probe.compare_conditions — no re-implementation),
  - a single offline HTML file (no external refs) you can open without any server.

Answers a workbench question directly: "if I change the language/condition of the same items, how do the two
systems move — in accuracy AND in how trustworthy their confidence is?"

Usage:
  python -m yuejian_tools.lang_report --a zh=zh_probs.jsonl --b yue=yue_probs.jsonl \
      --min-acc 0.85 --min-coverage 0.2 --html report.html --out report.json
"""
import argparse
import html
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import calib_check as cc  # noqa: E402
import xling_probe as xp  # noqa: E402


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _pct(x):
    return "—" if x is None else ("%.2f%%" % (100.0 * x))


def build(a_name, a_rows, b_name, b_rows, min_acc=0.85, min_coverage=0.2):
    ea = cc.evaluate(a_rows, min_acc=min_acc, min_coverage=min_coverage)
    eb = cc.evaluate(b_rows, min_acc=min_acc, min_coverage=min_coverage)
    shift = xp.compare_conditions(a_rows, b_rows)
    rep = {
        "rule": {"min_acc": min_acc, "min_coverage": min_coverage},
        "a": {"name": a_name, "n": ea["n"], "acc": ea["acc"], "ece10": ea["ece10"], "aurc": ea["aurc"],
              "ship": ea["ship"], "chosen": ea.get("chosen"), "verdict": ea["verdict"]},
        "b": {"name": b_name, "n": eb["n"], "acc": eb["acc"], "ece10": eb["ece10"], "aurc": eb["aurc"],
              "ship": eb["ship"], "chosen": eb.get("chosen"), "verdict": eb["verdict"]},
        "shift": shift,
    }
    return rep


def render_html(rep, title="跨语言 / 跨条件诊断"):
    def row(name, d):
        ch = d.get("chosen")
        band = "—" if not ch else ("τ=%.2f · cov %s · acc %s" % (ch["tau"], _pct(ch["coverage"]), _pct(ch["auto_acc"])))
        return ("<tr><td>%s</td><td>%d</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            html.escape(name), d["n"], _pct(d["acc"]), "%.4f" % d["ece10"], "%.4f" % d["aurc"],
            "SHIP" if d["ship"] else "HOLD", band))
    s = rep["shift"]
    tr = s.get("transitions", {})
    a_name = rep["a"]["name"]; b_name = rep["b"]["name"]
    parts = [
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<title>%s</title>" % html.escape(title),
        "<style>body{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;margin:24px;color:#1c2530;background:#fbfcfd}",
        "h1{font-size:20px}h2{font-size:16px;margin-top:28px}table{border-collapse:collapse;margin-top:8px}",
        "th,td{border:1px solid #d5dbe2;padding:6px 10px;font-size:13px;text-align:right}th{background:#eef2f6}",
        "td:first-child,th:first-child{text-align:left}.note{color:#5b6676;font-size:12px;margin-top:18px}",
        ".kpi{display:inline-block;margin:6px 14px 6px 0;padding:8px 12px;background:#fff;border:1px solid #e2e7ee;border-radius:8px}",
        "</style></head><body>",
        "<h1>%s</h1>" % html.escape(title),
        "<p class='note'>规则：min_acc=%s · min_coverage=%s；阈值/校准为声明式，非能力结论。</p>" % (
            _pct(rep["rule"]["min_acc"]), _pct(rep["rule"]["min_coverage"])),
        "<h2>① 两臂校准与选择性</h2>",
        "<table><tr><th>臂</th><th>n</th><th>acc</th><th>ECE(10)</th><th>AURC</th><th>判定</th><th>选定带</th></tr>",
        row(a_name, rep["a"]), row(b_name, rep["b"]), "</table>",
        "<h2>② A→B 位移（同批 items）</h2>",
        "<div class='kpi'>Δacc = %s</div>" % ("%+.2f pp" % s["delta_pp"] if s.get("delta_pp") is not None else "—"),
        "<div class='kpi'>agreement = %s</div>" % _pct(s.get("agreement")),
        "<table><tr><th>转移</th><th>计数</th></tr>",
        "<tr><td>both_right</td><td>%d</td></tr>" % tr.get("both_right", 0),
        "<tr><td>%s 对 / %s 错</td><td>%d</td></tr>" % (html.escape(a_name), html.escape(b_name), tr.get("a_right_b_wrong", 0)),
        "<tr><td>%s 错 / %s 对</td><td>%d</td></tr>" % (html.escape(a_name), html.escape(b_name), tr.get("a_wrong_b_right", 0)),
        "<tr><td>both_wrong</td><td>%d</td></tr>" % tr.get("both_wrong", 0),
        "</table>",
        "<p class='note'>解读：AURC 越低=置信越能隔离自身错误；ECE 只反映概率是否准，温度校准可降 ECE 但不保证降 AURC。"
        "跨语言/跨条件演示，非能力结论、不晋级。</p>",
        "</body></html>",
    ]
    return "\n".join(parts)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Cross-language/condition diagnostic (calibration + selective + shift) -> offline HTML.")
    ap.add_argument("--a", required=True, help="name=path (baseline, e.g. zh)")
    ap.add_argument("--b", required=True, help="name=path (shifted, e.g. yue)")
    ap.add_argument("--min-acc", type=float, default=0.85)
    ap.add_argument("--min-coverage", type=float, default=0.20)
    ap.add_argument("--html", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--title", default="跨语言 / 跨条件诊断")
    ns = ap.parse_args(argv)
    if "=" not in ns.a or "=" not in ns.b:
        raise SystemExit("--a/--b must be name=path")
    an, apth = ns.a.split("=", 1); bn, bpth = ns.b.split("=", 1)
    rep = build(an, _load(apth), bn, _load(bpth), ns.min_acc, ns.min_coverage)
    if ns.out:
        with open(ns.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if ns.html:
        with open(ns.html, "w", encoding="utf-8") as fh:
            fh.write(render_html(rep, ns.title))
    print(json.dumps({"a": {k: rep["a"][k] for k in ("name", "acc", "ece10", "aurc", "ship")},
                      "b": {k: rep["b"][k] for k in ("name", "acc", "ece10", "aurc", "ship")},
                      "delta_pp": rep["shift"].get("delta_pp"), "agreement": rep["shift"].get("agreement")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
