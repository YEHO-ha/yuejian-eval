"""Selective-selection RISK-COVERAGE tool (AI-reliability workbench, ML-free).

Given a relation evidence dump (candidates carry g25 probs + correctness) and one or more external
selector score files ({id,scores[]}), quantify how a selector's own confidence (top1-top2 margin)
supports "auto-accept confident evidence, route uncertain to human":
  - coverage curve: accept the highest-margin c% rows -> selection precision (picked candidate truly
    correct) and end-to-end relation accuracy (argmax g25 on picked == gold)
  - trust gate: at a target precision (default .95), the LARGEST auto-coverage that still meets it
This packages the RISKCOVERAGE_20261226 research into the workbench. Default offline/deterministic.

CLI:
  python tools/select_riskcov.py --dump rel_bigpool_dump.jsonl --scores listwise=s.jsonl --out r.json --html r.html
  python tools/select_riskcov.py --demo
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rel_evid_stress as R  # noqa: E402

POS = ["supports", "refutes", "insufficient"]
COV_DEFAULT = [100, 95, 90, 80, 70, 60, 50, 40, 30, 20, 10]
COLORS = ["#16a34a", "#9333ea", "#ea580c", "#0891b2", "#be123c"]


def _am(pv):
    return POS[max(range(3), key=lambda k: pv[k])]


def _records(rows, table):
    """Return list of (margin, sel_correct, rel_correct) for rows with usable scores; count errors."""
    recs = []
    err = 0
    for r in rows:
        rid = str(r.get("id"))
        cands = r.get("candidates") or []
        if rid not in table or len(table[rid]) != len(cands) or not cands:
            err += 1
            continue
        sc = table[rid]
        order = sorted(range(len(sc)), key=lambda i: -sc[i])
        top = order[0]
        margin = sc[order[0]] - (sc[order[1]] if len(order) > 1 else -1e9)
        sel_correct = (cands[top].get("correct") is True)
        pv = (list(cands[top].get("probs") or []) + [0, 0, 0])[:3]
        recs.append((margin, sel_correct, (_am(pv) == r.get("gold"))))
    return recs, err


def riskcov(rows, table, coverages=COV_DEFAULT, target=0.95):
    recs, err = _records(rows, table)
    recs.sort(key=lambda x: -x[0])
    N = len(recs)
    out = {"n": N, "errors": err, "by_coverage": {}, "gate": None}
    if N == 0:
        return out
    for c in coverages:
        k = max(1, int(round(N * c / 100.0)))
        sub = recs[:k]
        out["by_coverage"][c] = {"accept_n": k,
                                 "precision": round(sum(x[1] for x in sub) / k, 4),
                                 "rel_acc": round(sum(x[2] for x in sub) / k, 4)}
    out["overall"] = {"precision": round(sum(x[1] for x in recs) / N, 4),
                      "rel_acc": round(sum(x[2] for x in recs) / N, 4)}
    # trust gate: largest coverage (most auto) whose precision >= target
    best = None
    for c in sorted(out["by_coverage"], reverse=True):
        if out["by_coverage"][c]["precision"] >= target:
            best = c
            break
    if best is not None:
        bc = out["by_coverage"][best]
        out["gate"] = {"target": target, "coverage": best, "precision": bc["precision"], "rel_acc": bc["rel_acc"]}
    return out


def _svg_curves(results, coverages, w=560, h=220, pad=40):
    xs = sorted(coverages)  # 10..100
    def xf(c):
        lo, hi = xs[0], xs[-1]
        return pad + (w - 2 * pad) * ((c - lo) / max(1, (hi - lo)))
    def yf(v):
        return h - pad - (h - 2 * pad) * max(0.0, min(1.0, v))
    parts = ['<svg viewBox="0 0 %d %d" width="%d" height="%d" style="background:#fafafa;border:1px solid #ddd">' % (w, h, w, h)]
    for gv in (0, 0.25, 0.5, 0.75, 1.0):
        y = yf(gv)
        parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#eee"/>' % (pad, y, w - pad, y))
        parts.append('<text x="4" y="%.1f" font-size="10" fill="#888">%.2f</text>' % (y + 3, gv))
    for i, (name, res) in enumerate(results.items()):
        col = COLORS[i % len(COLORS)]
        pts = [(xf(c), yf(res["by_coverage"][c]["precision"])) for c in xs if c in res["by_coverage"]]
        if len(pts) >= 2:
            d = " ".join("%.1f,%.1f" % p for p in pts)
            parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2"/>' % (d, col))
        for (px, py) in pts:
            parts.append('<circle cx="%.1f" cy="%.1f" r="3" fill="%s"/>' % (px, py, col))
    for c in xs:
        parts.append('<text x="%.1f" y="%d" font-size="10" fill="#666" text-anchor="middle">%d</text>' % (xf(c), h - 12, c))
    parts.append("</svg>")
    return "".join(parts)


def render_html(results, coverages):
    legend = " &nbsp; ".join('<span style="color:%s;font-weight:bold">&#9632; %s 精度</span>' % (COLORS[i % len(COLORS)], n)
                             for i, n in enumerate(results))
    secs = []
    for name, res in results.items():
        th = "<th>自动覆盖率</th><th>accept_n</th><th>选择精度</th><th>关系准确率</th>"
        rows = "".join("<tr><td>%d%%</td><td>%d</td><td>%.4f</td><td>%.4f</td></tr>" % (
            c, res["by_coverage"][c]["accept_n"], res["by_coverage"][c]["precision"], res["by_coverage"][c]["rel_acc"])
            for c in sorted(res["by_coverage"], reverse=True))
        g = res.get("gate")
        gt = ("达到目标精度 %.2f 时最大自动覆盖率 = %d%%（精度 %.4f，关系准确率 %.4f）" % (
            g["target"], g["coverage"], g["precision"], g["rel_acc"])) if g else "在给定覆盖率档内未达到目标精度（应降低自动覆盖率或送人工）"
        secs.append("<h3>%s</h3><p style='font-size:13px'>%s</p><table border='1' cellspacing='0' cellpadding='4' "
                    "style='border-collapse:collapse;font-family:monospace'><thead><tr>%s</tr></thead><tbody>%s</tbody></table>"
                    % (name, gt, th, rows))
    return ("<!DOCTYPE html>\n<html lang='zh'><head><meta charset='utf-8'><title>YueJian · 选择器风险-覆盖（选择性弃权）</title>"
            "</head><body style='font-family:sans-serif;max-width:900px;margin:24px auto;color:#222'>"
            "<h1>选择器风险-覆盖：自动判断 vs 疑点送人工</h1>"
            "<p>按选择器自身置信（top1−top2 分差）从高到低接受，越高置信的自动档选择精度越高。"
            "据此设闸：高置信自动、低置信送人工。%s</p>%s%s<hr>"
            "<p style='color:#888;font-size:12px'>YueJian Eval 离线工作台 · 仅含聚合数值，不含原文。</p></body></html>"
            % (legend, _svg_curves(results, coverages), "".join(secs)))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Selector risk-coverage (selective abstention) on a relation dump")
    ap.add_argument("--dump", default=None)
    ap.add_argument("--scores", action="append", default=None, help="name=path.jsonl of {id,scores[]}; repeatable")
    ap.add_argument("--coverage", default="100,95,90,80,70,60,50,40,30,20,10")
    ap.add_argument("--target", type=float, default=0.95)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--out", default=None, help="write JSON")
    ap.add_argument("--html", default=None, help="write HTML")
    args = ap.parse_args(argv)
    covs = [int(x) for x in args.coverage.split(",") if x.strip()]
    if args.demo:
        rows = R.synthetic_demo(n=40, seed=7, n_distract=4)
        tables = [("coverage", {str(r["id"]): [R.coverage(r["claim"], c["text"]) for c in r["candidates"]] for r in rows})]
    else:
        if not args.dump or not args.scores:
            print("provide --dump and --scores name=path, or --demo", file=sys.stderr)
            return 2
        rows = [json.loads(l) for l in open(args.dump, encoding="utf-8-sig") if l.strip()]
        tables = []
        for spec in args.scores:
            name, _, path = spec.partition("=")
            tab = {}
            for line in open(path, encoding="utf-8-sig"):
                if not line.strip():
                    continue
                o = json.loads(line)
                tab[str(o.get("id"))] = [float(x) for x in (o.get("scores") or [])]
            tables.append((name.strip(), tab))
    results = {name: riskcov(rows, tab, covs, args.target) for name, tab in tables}
    payload = {"target": args.target, "coverage_levels": covs, "selectors": results}
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    if args.html:
        with open(args.html, "w", encoding="utf-8") as f:
            f.write(render_html(results, covs))
    print(json.dumps({"selectors": {n: {"overall": r.get("overall"), "gate": r.get("gate")} for n, r in results.items()}},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
