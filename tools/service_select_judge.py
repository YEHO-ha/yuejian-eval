"""Two-stage "select-then-judge" service evaluation + offline visual report.

Combines the two evidence-stress tools into one runnable service view and renders a self-contained
HTML (inline SVG, no external assets) so the measured service principle is demo/competition-ready:
"select the best-covering evidence first, THEN judge" — because feeding ALL evidence collapses both
relation accuracy and char localization once any distractor is present (SELECTION_PREREQ_20261225).

It reuses:
  rel_evid_stress.run(rows, K)  -> relation K-curve (oracle/all_mean/all_maxcf/selected)
  span_evid_stress.run(rows, K) -> localization K-curve (oracle_AP/all_AP/sel_AP)
Optional: plug one or more EXTERNAL relation selectors (e.g. the trained cross-encoder reranker, via
`--rel_scores name=path.jsonl` of {id,scores[]}) and they appear as extra arms/series next to the
training-free coverage baseline — turning the v1/v2 reranker finding (RERANKER2_20261225) into a
shareable figure. External selection is computed by rerank_select.evaluate (same metric).
Pure stdlib. The output HTML contains only curve NUMBERS (no raw corpus text), so it is safe to share.

CLI:
  python tools/service_select_judge.py --rel_dump rel.jsonl --span_dump span.jsonl --out report.html
  python tools/service_select_judge.py --rel_dump rel.jsonl --rel_scores rerank2=s.jsonl --out cmp.html
  python tools/service_select_judge.py --demo --out report.html
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rel_evid_stress as R  # noqa: E402
import span_evid_stress as S  # noqa: E402
try:
    import rerank_select as RR  # noqa: E402
except Exception:  # pragma: no cover
    RR = None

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
        "columns": [("oracle", "oracle"), ("all", "all_AP"), ("selected", "sel_AP"),
                    ("selector_acc", "selector_acc")],
        "series": [("oracle", "oracle"), ("all", "all_AP"), ("selected", "sel_AP")],
        "collapse_arm": "all_AP",
    },
}
COLORS = {"oracle": "#2563eb", "all_mean": "#dc2626", "all": "#dc2626", "selected": "#16a34a"}
EXTRA_COLORS = ["#9333ea", "#ea580c", "#0891b2", "#be123c", "#4d7c0f"]


def _color(label):
    if label in COLORS:
        return COLORS[label]
    if label.startswith("sel:"):
        name = label[4:]
        # stable color by name hash into palette
        idx = sum(ord(c) for c in name) % len(EXTRA_COLORS)
        return EXTRA_COLORS[idx]
    return "#666"


def _meta(task, report):
    base = dict(TASK_META[task])
    names = report.get("rel_extra") or []
    if task == "relation" and names:
        series = list(base["series"]) + [("sel:" + n, "ext_sel_" + n) for n in names]
        columns = list(base["columns"]) + \
                  [("sel_" + n, "ext_sel_" + n) for n in names] + \
                  [("selacc_" + n, "ext_selacc_" + n) for n in names]
        base["series"] = series
        base["columns"] = columns
    return base


def selector_summary(report):
    """Per-selector comparison at Kmax for the relation task: selacc, sel, and gain over coverage."""
    rel = report["tasks"].get("relation")
    if not rel:
        return None
    Kmax = str(report["K"][-1])
    ck = rel.get("curve", {}).get(Kmax, {})
    base_cov = ck.get("selector_acc")
    rows = [{"selector": "coverage", "selacc": ck.get("selector_acc"), "sel": ck.get("selected"),
             "gain_vs_coverage": 0.0 if ck.get("selector_acc") is not None else None}]
    for n in report.get("rel_extra") or []:
        sa = ck.get("ext_selacc_" + n)
        se = ck.get("ext_sel_" + n)
        gain = round(sa - base_cov, 4) if (sa is not None and base_cov is not None) else None
        rows.append({"selector": n, "selacc": sa, "sel": se, "gain_vs_coverage": gain})
    return {"K": int(Kmax), "oracle": ck.get("oracle"), "all_mean": ck.get("all_mean"), "rows": rows}


def _summary_html(report):
    s = selector_summary(report)
    if not s or len(s["rows"]) < 2:
        return ""
    best = max((r["selacc"] for r in s["rows"] if r.get("selacc") is not None), default=None)
    body = []
    for r in s["rows"]:
        g = r.get("gain_vs_coverage")
        gt = "" if g is None else ("+%.4f" % g if g > 0 else "%.4f" % g)
        mark = " <b>(best)</b>" if (best is not None and r.get("selacc") == best) else ""
        body.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s%s</td></tr>" % (
            r["selector"], r.get("selacc"), r.get("sel"), gt, mark))
    return ("<h3>选择器对比小结（K=%d）</h3><table border='1' cellspacing='0' cellpadding='4' "
            "style='border-collapse:collapse;font-family:monospace'><thead><tr><th>选择器</th>"
            "<th>selector_acc</th><th>selected_acc</th><th>Δselacc vs coverage</th></tr></thead><tbody>%s"
            "</tbody></table><p style='font-size:12px;color:#555'>oracle=%s，all_mean=%s。</p>" % (
                s["K"], "".join(body), s["oracle"], s["all_mean"]))


def build_report(rel_rows=None, span_rows=None, K_list=(1, 2, 3, 4, 5), rel_selectors=None):
    """rel_selectors: optional list of (name, {id: [scores...]}) external relation selectors."""
    K_list = list(K_list)
    tasks = {}
    rel_extra = []
    if rel_rows:
        rep = R.run(rel_rows, K_list)
        if rel_selectors and RR is not None:
            for name, table in rel_selectors:
                ext = RR.evaluate(rel_rows, K_list, ("__table__", table, None), "scores")
                for K in K_list:
                    ck = rep["curve"].get(str(K))
                    ec = ext["curve"].get(str(K))
                    if ck is None or ec is None:
                        continue
                    ck["ext_sel_" + name] = ec.get("ext_selected")
                    ck["ext_selacc_" + name] = ec.get("ext_selector_acc")
                rel_extra.append(name)
        tasks["relation"] = rep
    if span_rows:
        tasks["localization"] = S.run(span_rows, K_list)
    out = {"tasks": tasks, "K": K_list}
    if rel_extra:
        out["rel_extra"] = rel_extra
    return out


def _svg_curve(meta, curve, K_list, w=560, h=200, pad=36):
    n = len(K_list)

    def xf(i):
        return pad + (w - 2 * pad) * (i / max(1, n - 1))

    def yf(v):
        v = max(0.0, min(1.0, v))
        return h - pad - (h - 2 * pad) * v

    parts = ['<svg viewBox="0 0 %d %d" width="%d" height="%d" style="background:#fafafa;border:1px solid #ddd">' % (w, h, w, h)]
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
            parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2"%s/>' % (d, _color(label), dash))
        for (px, py) in pts:
            parts.append('<circle cx="%.1f" cy="%.1f" r="3" fill="%s"/>' % (px, py, _color(label)))
    for i, K in enumerate(K_list):
        parts.append('<text x="%.1f" y="%d" font-size="10" fill="#666" text-anchor="middle">%d</text>' % (xf(i), h - 12, K))
    parts.append("</svg>")
    return "".join(parts)


def _legend(meta):
    items = []
    for label, _ in meta["series"]:
        items.append('<span style="color:%s;font-weight:bold">&#9632; %s</span>' % (_color(label), label))
    return " &nbsp; ".join(items)


def render_html(report):
    K_list = report["K"]
    rows_html = []
    for task, rep in report["tasks"].items():
        meta = _meta(task, report)
        curve = rep.get("curve", {})
        th = "".join("<th>%s</th>" % c[0] for c in meta["columns"])
        body = []
        for K in K_list:
            c = curve.get(str(K), {})
            body.append("<tr><td>%d</td>%s</tr>" % (K, "".join("<td>%s</td>" % c.get(k, "-") for _, k in meta["columns"])))
        kmax = K_list[-1]
        ck = curve.get(str(kmax), {})
        coll = ck.get(meta["collapse_arm"])
        sel = ck.get("selected", ck.get("sel_AP"))
        orc = ck.get("oracle", ck.get("oracle_AP"))
        verdict = ""
        if isinstance(coll, float) and isinstance(sel, float):
            verdict = ("在 K=%d 时：用全部证据 %s=%s，先选证据(selected/coverage)=%s，oracle=%s → "
                       "<b>%s</b>" % (kmax, meta["collapse_arm"], coll, sel, orc,
                                      "推荐“先选证据再判断/定位”（select-then-judge）" if sel > coll else "选择收益不显著"))
        for n in (report.get("rel_extra") or []) if task == "relation" else []:
            es = ck.get("ext_selacc_" + n)
            if es is not None:
                verdict += "；外部选择器 %s selacc=%s" % (n, es)
        summ = _summary_html(report) if task == "relation" else ""
        rows_html.append(
            "<section><h2>%s</h2>%s<p>%s</p>%s<table border='1' cellspacing='0' cellpadding='4' "
            "style='border-collapse:collapse;font-family:monospace'>%s<thead><tr><th>用K条证据</th>%s</tr></thead>"
            "<tbody>%s</tbody></table><p style='font-size:13px'>%s</p></section>" % (
                meta["title"], summ, _legend(meta), _svg_curve(meta, curve, K_list), "", th, "".join(body), verdict))
    extra_note = ""
    if report.get("rel_extra"):
        extra_note = ("外部关系选择器（%s）经工作台 model-adapter 注入，与训练无关覆盖度基线并列，"
                      "用于展示训练型重排器（如 v2 逐点 RERANKER2 / listwise LISTWISE）的选择收益。" % ", ".join(report["rel_extra"]))
    return ("<!DOCTYPE html>\n<html lang='zh'><head><meta charset='utf-8'>"
            "<title>YueJian · 选择→判断/定位 两阶段服务评估</title></head><body "
            "style='font-family:sans-serif;max-width:900px;margin:24px auto;color:#222'>"
            "<h1>两阶段服务：先选证据，再做关系/定位</h1>"
            "<p>研究依据 SELECTION_PREREQ_20261225：混入任意干扰证据后，“用全部证据”在关系判断与字符定位上都崩溃，"
            "而训练无关的<b>答案覆盖度 top-1 选择器</b>近无损恢复到 oracle。下图为两类任务的 K-证据压力曲线。%s</p>"
            "%s<hr><p style='color:#888;font-size:12px'>YueJian Eval 离线工作台 · 图仅含曲线数值，不含原文。</p>"
            "</body></html>" % (extra_note, "".join(rows_html)))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Two-stage select-then-judge service evaluation + HTML report")
    ap.add_argument("--rel_dump", default=None)
    ap.add_argument("--span_dump", default=None)
    ap.add_argument("--rel_scores", action="append", default=None,
                    help="external relation selector as name=path.jsonl ({id,scores[]}); repeatable")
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
    rel_selectors = None
    if args.rel_scores:
        rel_selectors = []
        for spec in args.rel_scores:
            name, _, path = spec.partition("=")
            table = {}
            for line in open(path, encoding="utf-8-sig"):
                if not line.strip():
                    continue
                o = json.loads(line)
                table[str(o.get("id"))] = [float(x) for x in (o.get("scores") or [])]
            rel_selectors.append((name.strip(), table))
    rep = build_report(rel_rows, span_rows, K_list, rel_selectors=rel_selectors)
    summ = selector_summary(rep)
    if summ is not None:
        rep["selector_summary"] = summ
    html_doc = render_html(rep)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(html_doc)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
    print(json.dumps({"tasks": list(rep["tasks"].keys()), "K": K_list, "rel_extra": rep.get("rel_extra") or [],
                      "out": args.out, "bytes": len(html_doc)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
