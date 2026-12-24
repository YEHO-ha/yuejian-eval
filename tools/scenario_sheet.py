"""Scenario sheet: one offline HTML that shows where a model actually stands, per scenario shape.

Why another view when we already print numbers: a single accuracy hides the two things a reviewer asks next -
*which* scenario is weak, and *how much of the work can be auto-filed versus sent to a human*. This renders those
in one page from a probability dump:

  headline   n / accuracy / auto-file coverage at the confidence band / human queue size
  scenarios  per-shape accuracy and auto-file coverage (bars, not adjectives)
  reliability  a reliability diagram with ECE (a model can be right and still lie about how sure it is)
  confusion  predicted-vs-gold counts, so "insufficient" misuse is visible
  queue      the most uncertain items by id, with shape and both labels, for a human to look at first

Everything is inline SVG/CSS: no scripts, no external assets, opens on an offline laptop.

Usage:
  python tools/scenario_sheet.py --probs examples/stress_tasks/probs600.jsonl \\
      --meta examples/stress_tasks/task_pairs_600.jsonl --conf 0.90 --out sheet/
"""
import argparse
import json
import os

LABELS = ("supports", "refutes", "insufficient")
SHORT = {"supports": "sup", "refutes": "ref", "insufficient": "insuff"}
COLORS = {"supports": "#2f7d4f", "refutes": "#a33", "insufficient": "#888"}


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _top(probs):
    i = max(range(len(probs)), key=lambda k: probs[k])
    s = sorted(probs, reverse=True)
    return i, s[0], s[0] - s[1]


def _esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def analyse(rows, shapes=None, conf=0.90, margin=0.50, abstain="insufficient"):
    """Return the whole sheet's data as plain dicts, so it can be tested without touching HTML."""
    shapes = shapes or {}
    recs = []
    for r in rows:
        order, probs = r["order"], r["probs"]
        i, c, mg = _top(probs)
        recs.append({"id": str(r["id"]), "gold": r.get("gold"), "pred": order[i], "conf": c, "margin": mg,
                     "shape": shapes.get(str(r["id"]), r.get("shape") or "-")})
    n = len(recs)
    ok = sum(1 for x in recs if x["pred"] == x["gold"])
    auto = [x for x in recs if x["conf"] >= conf and x["margin"] >= margin and x["pred"] != abstain]
    auto_ok = sum(1 for x in auto if x["pred"] == x["gold"])
    per = {}
    for x in recs:
        s = per.setdefault(x["shape"], {"n": 0, "ok": 0, "auto": 0, "auto_ok": 0, "abstain": 0})
        s["n"] += 1
        s["ok"] += 1 if x["pred"] == x["gold"] else 0
        s["abstain"] += 1 if x["pred"] == abstain else 0
        if x["conf"] >= conf and x["margin"] >= margin and x["pred"] != abstain:
            s["auto"] += 1
            s["auto_ok"] += 1 if x["pred"] == x["gold"] else 0
    for s in per.values():
        s["acc"] = round(s["ok"] / s["n"], 4) if s["n"] else None
        s["coverage"] = round(s["auto"] / s["n"], 4) if s["n"] else None
        s["auto_acc"] = round(s["auto_ok"] / s["auto"], 4) if s["auto"] else None
    conf_mat = {g: {p: 0 for p in LABELS} for g in LABELS}
    for x in recs:
        if x["gold"] in conf_mat and x["pred"] in conf_mat[x["gold"]]:
            conf_mat[x["gold"]][x["pred"]] += 1
    bins = [[] for _ in range(10)]
    for x in recs:
        b = min(9, int(x["conf"] * 10))
        bins[b].append((x["conf"], 1 if x["pred"] == x["gold"] else 0))
    reliability = [{"lo": b / 10, "n": len(v),
                    "conf": round(sum(c for c, _ in v) / len(v), 4) if v else None,
                    "acc": round(sum(a for _, a in v) / len(v), 4) if v else None} for b, v in enumerate(bins)]
    ece = sum(abs(r["conf"] - r["acc"]) * r["n"] for r in reliability if r["n"]) / n if n else None
    queue = sorted(recs, key=lambda x: (x["conf"], x["margin"]))[:20]
    return {"n": n, "accuracy": round(ok / n, 4) if n else None, "conf_min": conf, "margin_min": margin,
            "auto_n": len(auto), "coverage": round(len(auto) / n, 4) if n else None,
            "auto_acc": round(auto_ok / len(auto), 4) if auto else None, "human_n": n - len(auto),
            "per_shape": per, "confusion": conf_mat, "reliability": reliability,
            "ece": round(ece, 4) if ece is not None else None, "queue": queue}


def _bars(per):
    out = []
    for name in sorted(per, key=lambda k: -(per[k]["acc"] or 0)):
        s = per[name]
        w = int((s["acc"] or 0) * 260)
        cw = int((s["coverage"] or 0) * 260)
        out.append(
            '<tr><td>%s</td><td>%d</td><td>%.4f</td>'
            '<td><svg width="270" height="14"><rect width="%d" height="14" fill="#2f7d4f"/></svg></td>'
            '<td>%.4f</td>'
            '<td><svg width="270" height="14"><rect width="%d" height="14" fill="#4a6fa5"/></svg></td>'
            '<td>%.4f</td></tr>'
            % (_esc(name), s["n"], s["acc"] or 0, w, s["coverage"] or 0, cw, s["auto_acc"] or 0))
    return "".join(out)


def _reliability_svg(rel, size=300):
    pad = 34
    pts = [(r["conf"], r["acc"]) for r in rel if r["n"]]
    poly = " ".join("%.1f,%.1f" % (pad + c * size, pad + (1 - a) * size) for c, a in pts)
    dots = "".join('<circle cx="%.1f" cy="%.1f" r="3" fill="#a33"/>' % (pad + c * size, pad + (1 - a) * size)
                   for c, a in pts)
    return ('<svg width="%d" height="%d">'
            '<rect x="%d" y="%d" width="%d" height="%d" fill="#fafafa" stroke="#ccc"/>'
            '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#999" stroke-dasharray="4 3"/>'
            '<polyline points="%s" fill="none" stroke="#333" stroke-width="2"/>%s'
            '<text x="%d" y="%d" font-size="11" fill="#555">confidence →</text>'
            '<text x="2" y="%d" font-size="11" fill="#555">acc</text></svg>'
            % (size + 2 * pad, size + 2 * pad, pad, pad, size, size,
               pad, pad + size, pad + size, pad, poly, dots,
               pad + size // 3, size + 2 * pad - 8, pad - 6))


def to_html(res, title="场景可视化", extra_notes=None):
    head = ('<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>%s</title>'
            '<style>body{font-family:system-ui,sans-serif;margin:24px;max-width:1040px}'
            'table{border-collapse:collapse;margin:8px 0 18px}td,th{border:1px solid #bbb;padding:5px 8px;font-size:13px}'
            'th{background:#f2f4f7}h2{margin-top:24px;border-bottom:2px solid #dde}'
            '.card{display:inline-block;border:1px solid #ddd;border-radius:6px;padding:10px 14px;margin:0 10px 10px 0}'
            '.k{font-size:12px;color:#666}.v{font-size:20px;font-weight:600}'
            '.note{background:#fff4e5;border-left:4px solid #e68a00;padding:8px 12px}</style></head><body>' % _esc(title))
    h = [head, "<h1>%s</h1>" % _esc(title)]
    h.append('<div class="note">所有数字来自本次概率文件；弃权(insufficient)不计入自动归档。'
             '本页无外链、无脚本，可离线打开。</div>')
    h.append("<h2>1. 总体</h2>")
    for k, v in (("样本", res["n"]), ("准确率", "%.4f" % (res["accuracy"] or 0)),
                 ("自动归档条数", res["auto_n"]), ("自动归档覆盖", "%.1f%%" % ((res["coverage"] or 0) * 100)),
                 ("自动归档准确率", "%.4f" % (res["auto_acc"] or 0)), ("人工队列", res["human_n"]),
                 ("ECE", "%.4f" % (res["ece"] or 0))):
        h.append('<div class="card"><div class="k">%s</div><div class="v">%s</div></div>' % (_esc(k), _esc(v)))
    h.append("<h2>2. 各场景（形状）</h2>")
    h.append("<table><tr><th>场景</th><th>n</th><th>准确率</th><th>准确率条</th><th>自动归档覆盖</th>"
             "<th>覆盖条</th><th>归档准确率</th></tr>%s</table>" % _bars(res["per_shape"]))
    h.append("<h2>3. 可靠度曲线</h2><p>点越贴近虚线越可信；ECE = %.4f。</p>%s"
             % (res["ece"] or 0, _reliability_svg(res["reliability"])))
    h.append("<h2>4. 混淆（金标 → 预测）</h2><table><tr><th>gold \\ pred</th>%s</tr>%s</table>"
             % ("".join("<th>%s</th>" % SHORT[p] for p in LABELS),
                "".join("<tr><th>%s</th>%s</tr>" % (SHORT[g], "".join("<td>%d</td>" % res["confusion"][g][p]
                                                                    for p in LABELS)) for g in LABELS)))
    h.append("<h2>5. 人工队列预览（最不确定 20 条）</h2><table><tr><th>id</th><th>场景</th><th>预测</th>"
             "<th>金标</th><th>置信度</th><th>margin</th></tr>%s</table>"
             % "".join('<tr><td>%s</td><td>%s</td><td style="color:%s">%s</td><td>%s</td><td>%.4f</td><td>%.4f</td></tr>'
                       % (_esc(x["id"]), _esc(x["shape"]), COLORS.get(x["pred"], "#000"), SHORT.get(x["pred"], x["pred"]),
                          SHORT.get(x["gold"], x["gold"]), x["conf"], x["margin"]) for x in res["queue"]))
    if extra_notes:
        h.append("<h2>6. 说明</h2><ul>" + "".join("<li>%s</li>" % _esc(n) for n in extra_notes) + "</ul>")
    h.append("</body></html>")
    return "\n".join(h)


def run(probs_path, meta_path=None, conf=0.90, margin=0.50, out_dir="sheet", title="场景可视化"):
    rows = _load(probs_path)
    shapes = {}
    if meta_path:
        for r in _load(meta_path):
            shapes[str(r.get("id"))] = r.get("shape") or r.get("task") or "-"
    res = analyse(rows, shapes, conf, margin)
    os.makedirs(out_dir, exist_ok=True)
    jp = os.path.join(out_dir, "scenario_sheet.json")
    hp = os.path.join(out_dir, "scenario_sheet.html")
    with open(jp, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    with open(hp, "w", encoding="utf-8") as fh:
        fh.write(to_html(res, title))
    return {"json": jp, "html": hp, "n": res["n"], "accuracy": res["accuracy"],
            "coverage": res["coverage"], "auto_acc": res["auto_acc"], "ece": res["ece"],
            "per_shape": {k: {"n": v["n"], "acc": v["acc"], "coverage": v["coverage"]} for k, v in res["per_shape"].items()}}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render an offline scenario sheet from a probability dump.")
    ap.add_argument("--probs", required=True)
    ap.add_argument("--meta", default=None, help="jsonl carrying id->shape (e.g. the task pairs file)")
    ap.add_argument("--conf", type=float, default=0.90)
    ap.add_argument("--margin", type=float, default=0.50)
    ap.add_argument("--out", default="sheet")
    ap.add_argument("--title", default="场景可视化")
    ns = ap.parse_args(argv)
    print(json.dumps(run(ns.probs, ns.meta, ns.conf, ns.margin, ns.out, ns.title), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
