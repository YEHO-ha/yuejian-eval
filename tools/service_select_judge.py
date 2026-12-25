"""Two-stage "select-then-judge" service evaluation + offline visual report.

Combines the two evidence-stress tools into one runnable service view and renders a self-contained
HTML (inline SVG, no external assets) so the measured service principle is demo/competition-ready:
"select the best-covering evidence first, THEN judge" — because feeding ALL evidence collapses both
relation accuracy and char localization once any distractor is present (SELECTION_PREREQ_20261225).

It reuses:
  rel_evid_stress.run(rows, K)  -> relation K-curve (oracle/all_mean/all_maxcf/selected)
  span_evid_stress.run(rows, K) -> localization K-curve (oracle_AP/all_AP/sel_AP)
Pure stdlib. The output HTML contains only curve NUMBERS (no raw corpus text), so it is safe to share.

CLI:
  python tools/service_select_judge.py --rel_dump rel.jsonl --span_dump span.jsonl --out report.html
  python tools/service_select_judge.py --demo --out report.html
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rel_evid_stress as R  # noqa: E402
import span_evid_stress as S  # noqa: E402

TASK_META = {
    "relation": {
        "title": "关系判断 (relation)",
        "metric": "accuracy",
        "columns": [("oracle", "oracle"), ("all_mean", "all_mean"), ("all_maxcf", "all_maxcf"),
                    ("selected", "selected"), ("selector_acc", "selector_acc")],
        "series": [("oracle", "oracle"), ("all_mean", "all_mean"), ("selected", "selected")],
        "collapse_arm": "all_mean",
    },
    "localization": {
        "title": "字符定位 (localization char-AP)",
        "metric": "char AP",
        "columns": [("oracle", "oracle_AP"), ("all", "all_AP"), ("selected", "sel_AP"),
                    ("selector_acc", "selector_acc")],
        "series": [("oracle", "oracle_AP"), ("all", "all_AP"), ("selected", "sel_AP")],
        "collapse_arm": "all_AP",
    },
}
COLORS = {"oracle": "#2563eb", "all_mean": "#dc2626", "all": "#dc2626", "selected": "#16a34a"}


def build_report(rel_rows=None, span_rows=None, K_list=(1, 2, 3, 4, 5)):
    tasks = {}
    if rel_rows:
        tasks["relation"] = R.run(rel_rows, list(K_list))
    if span_rows:
        tasks["localization"] = S.run(span_rows, list(K_list))
    return {"tasks": tasks, "K": list(K_list)}


def _svg_curve(task, curve, K_list, w=560, h=200, pad=36):
    meta = TASK_META[task]
    n = len(K_list)
    def xf(i):
        return pad + (w - 2 * pad) * (i / max(1, n - 1))
    def yf(v):
        v = max(0.0, min(1.0, v))
        return h - pad - (h - 2 * pad) * v
    parts = ['<svg viewBox="0 0 %d %d" width="%d" height="%d" style="background:#fafafa;border:1px solid #ddd">' % (w, h, w, h)]
    # gridlines at 0,.25,.5,.75,1
    for gv in (0, 0.25, 0.5, 0.75, 1.0):
        y = yf(gv)
        parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#eee"/>' % (pad, y, w - pad, y))
        parts.append('<text x="4" y="%.1f" font-size="10" fill="#888">%.2f</text>' % (y + 3, gv))
    for label, key in meta["series"]:
        pts = []
        for i, K in enumerate(K_list):
            c = curve.get(str(K), {})
            v = c.get(key)
            if v is None:
                continue
            pts.append((xf(i), yf(v)))
        if len(pts) >= 2:
            d = " ".join("%.1f,%.1f" % p for p in pts)
            dash = ' stroke-dasharray="5,4"' if label == "oracle" else ""
            parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2"%s/>' % (d, COLORS[label], dash))
        for (px, py), K in zip(pts, [K for K in K_list][:len(pts)]):
            parts.append('<circle cx="%.1f" cy="%.1f" r="3" fill="%s"/>' % (px, py, COLORS[label]))
    # x labels
    for i, K in enumerate(K_list):
        parts.append('<text x="%.1f" y="%d" font-size="10" fill="#666" text-anchor="middle">%d</text>' % (xf(i), h - 12, K))
    parts.append("</svg>")
    return "".join(parts)


def _legend(task):
    meta = TASK_META[task]
    items = []
    for label, _ in meta["series"]:
        items.append('<span style="color:%s;font-weight:bold">&#9632; %s</span>' % (COLORS[label], label))
    return " &nbsp; ".join(items)


def render_html(report):
    K_list = report["K"]
    rows_html = []
    for task, rep in report["tasks"].items():
        meta = TASK_META[task]
        curve = rep.get("curve", {})
        th = "".join("<th>%s</th>" % c[0] for c in meta["columns"])
        body = []
        for K in K_list:
            c = curve.get(str(K), {})
            body.append("<tr><td>%d</td>%s</tr>" % (K, "".join("<td>%s</td>" % c.get(k, "-") for _, k in meta["columns"])))
        # service verdict at max K
        kmax = K_list[-1]
        ck = curve.get(str(kmax), {})
        coll = ck.get(meta["collapse_arm"])
        sel = ck.get("selected", ck.get("sel_AP"))
        orc = ck.get("oracle", ck.get("oracle_AP"))
        verdict = ""
        if isinstance(coll, float) and isinstance(sel, float):
            verdict = ("在 K=%d 时：用全部证据 %s=%s，先选证据(selected)=%s，oracle=%s → "
                       "<b>%s</b>" % (kmax, meta["collapse_arm"], coll, sel, orc,
                                      "推荐“先选证据再判断/定位”（select-then-judge）" if sel > coll else "选择收益不显著"))
        rows_html.append(
            "<section><h2>%s</h2><p>%s</p>%s<table border='1' cellspacing='0' cellpadding='4' "
            "style='border-collapse:collapse;font-family:monospace'>%s<thead><tr><th>用K条证据</th>%s</tr></thead>"
            "<tbody>%s</tbody></table><p style='font-size:13px'>%s</p></section>" % (
                meta["title"], _legend(task), _svg_curve(task, curve, K_list), "", th, "".join(body), verdict))
    return ("<!DOCTYPE html>\n<html lang='zh'><head><meta charset='utf-8'>"
            "<title>YueJian · 选择→判断/定位 两阶段服务评估</title></head><body "
            "style='font-family:sans-serif;max-width:900px;margin:24px auto;color:#222'>"
            "<h1>两阶段服务：先选证据，再做关系/定位</h1>"
            "<p>研究依据 SELECTION_PREREQ_20261225：混入任意干扰证据后，“用全部证据”在关系判断与字符定位上都崩溃，"
            "而训练无关的<b>答案覆盖度 top-1 选择器</b>近无损恢复到 oracle。下图为两类任务的 K-证据压力曲线。</p>"
            "%s<hr><p style='color:#888;font-size:12px'>YueJian Eval 离线工作台 · 图仅含曲线数值，不含原文。</p>"
            "</body></html>" % "".join(rows_html))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Two-stage select-then-judge service evaluation + HTML report")
    ap.add_argument("--rel_dump", default=None)
    ap.add_argument("--span_dump", default=None)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--K", default="1,2,3,4,5")
    ap.add_argument("--out", default=None, help="write HTML report")
    ap.add_argument("--json_out", default=None)
    args = ap.parse_args(argv)
    K_list = [int(x) for x in args.K.split(",") if x.strip()]
    if args.demo:
        rel_rows = R.synthetic_demo(n=12, seed=17, n_distract=4)
        span_rows = S.synthetic_demo(n=12, seed=17, n_distract=4)
    else:
        rel_rows = [json.loads(l) for l in open(args.rel_dump, encoding="utf-8-sig") if l.strip()] if args.rel_dump else None
        span_rows = [json.loads(l) for l in open(args.span_dump, encoding="utf-8-sig") if l.strip()] if args.span_dump else None
        if not rel_rows and not span_rows:
            print("provide --rel_dump and/or --span_dump, or --demo", file=sys.stderr)
            return 2
    rep = build_report(rel_rows, span_rows, K_list)
    html_doc = render_html(rep)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(html_doc)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
    print(json.dumps({"tasks": list(rep["tasks"].keys()), "K": K_list,
                      "out": args.out, "bytes": len(html_doc)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
