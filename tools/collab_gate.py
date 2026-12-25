# -*- coding: utf-8 -*-
"""Model-agnostic cross-model conditional collaboration gate (agreement -> auto-accept,
disagreement -> human handoff), with optional high-confidence primary overrule.

Ported from the validated §3 research arm (r391/r392): on two models' per-item relation
probabilities, if the two argmax agree accept automatically; if they disagree send the item to
human review; optionally, when the PRIMARY model (A) is very confident (>= --conf-accept) accept
A's label even on disagreement. This trades coverage for safety and is what protected Cantonese
where naive probability fusion collapsed (fusion only safe for Chinese).

Input: two JSONL probability files (model A = primary, model B = secondary). A row may be either
  {"id": str, "gold"?: "supports|refutes|insufficient", "order"?:[3 labels], "probs":[3 floats]}
  or a relation-preds row {"id": str, "scores":[3 floats]}  (positional supports/refutes/insufficient)
-> multi-model / multi-API reusable (feed outputs from ANY two backends).

Usage:
  python -m yuejian_tools.collab_gate --probs-a a.jsonl --probs-b b.jsonl [--conf-accept 0.9] [--out r.json] [--html r.html]
"""
import argparse
import json

CLASSES = ["supports", "refutes", "insufficient"]


def _probs(row):
    """Normalize a row to positional probs [supports, refutes, insufficient]."""
    if "probs" in row and len(row["probs"]) == 3:
        if "order" in row and row["order"]:
            p = [0.0, 0.0, 0.0]
            for lab, v in zip(row["order"], row["probs"]):
                p[CLASSES.index(lab)] = float(v)
            return p
        return [float(x) for x in row["probs"]]
    if "scores" in row and len(row["scores"]) == 3:
        return [float(x) for x in row["scores"]]
    raise ValueError("row needs probs[3] (+optional order) or scores[3]: %r" % (row,))


def _argmax(p):
    return max(range(3), key=lambda i: p[i])


def _load(path):
    """Return (dict id->probs, dict id->gold_str_or_None) preserving first-seen order via list."""
    probs, gold, order = {}, {}, []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            i = r.get("id")
            if i in probs:
                raise ValueError("duplicate id %r in %s" % (i, path))
            probs[i] = _probs(r)
            g = r.get("gold")
            gold[i] = g if g in CLASSES else None
            order.append(i)
    return probs, gold, order


def run(pa, gold_a, order_a, pb, conf_accept=None):
    """Decide each id present in BOTH models. Returns {'summary':...,'trace':[...]}."""
    trace = []
    missing_b = [i for i in order_a if i not in pb]
    for i in order_a:
        if i not in pb:
            continue
        a = pa[i]
        b = pb[i]
        la, lb = _argmax(a), _argmax(b)
        conf_a = round(max(a), 6)
        g = gold_a.get(i)
        if la == lb:
            decision, label, reason = "auto", CLASSES[la], "agree"
        elif conf_accept is not None and max(a) >= conf_accept:
            decision, label, reason = "auto", CLASSES[la], "conf_accept_A(>=%.3f)" % conf_accept
        else:
            decision, label, reason = "handoff", None, "disagree"
        trace.append({"id": i, "gold": g, "a_label": CLASSES[la], "b_label": CLASSES[lb],
                      "conf_a": conf_a, "decision": decision, "label": label, "reason": reason})
    n = len(trace)
    auto = [t for t in trace if t["decision"] == "auto"]
    hand = [t for t in trace if t["decision"] == "handoff"]
    summary = {"n": n, "auto_cov": round(len(auto) / n, 4) if n else None,
               "handoff_rate": round(len(hand) / n, 4) if n else None,
               "handoff_n": len(hand), "conf_accept": conf_accept}
    graded = [t for t in trace if t["gold"] in CLASSES]
    if graded:
        summary["a_acc"] = round(sum(1 for t in graded if t["a_label"] == t["gold"]) / len(graded), 4)
        summary["b_acc"] = round(sum(1 for t in graded if t["b_label"] == t["gold"]) / len(graded), 4)
        auto_g = [t for t in auto if t["gold"] in CLASSES]
        if auto_g:
            summary["auto_acc"] = round(sum(1 for t in auto_g if t["label"] == t["gold"]) / len(auto_g), 4)
            summary["auto_n"] = len(auto_g)
        hand_g = [t for t in hand if t["gold"] in CLASSES]
        if hand_g:
            summary["handoff_acc_ifA"] = round(sum(1 for t in hand_g if t["a_label"] == t["gold"]) / len(hand_g), 4)
            summary["handoff_acc_ifB"] = round(sum(1 for t in hand_g if t["b_label"] == t["gold"]) / len(hand_g), 4)
        summary["graded"] = len(graded)
    if missing_b:
        summary["warn_missing_in_b"] = len(missing_b)
    return {"summary": summary, "trace": trace}


def render_html(result, path):
    s = result["summary"]
    trace = result["trace"]
    rows = []
    for i, t in enumerate(trace):
        if t["gold"] is None:
            cls = "na"
        elif t["decision"] == "auto":
            cls = "ok" if t["label"] == t["gold"] else "bad"
        else:
            cls = "rev"
        lab = t["label"] if t["label"] is not None else "→人工复核"
        rows.append(f"<tr><td>{i}</td><td>{_h(str(t['id'])[:22])}</td><td>{_h(str(t['gold']))}</td>"
                    f"<td>{_h(t['a_label'])}</td><td>{_h(t['b_label'])}</td><td>{t['conf_a']}</td>"
                    f"<td class='{cls}'>{_h(lab)}<span class='rs'>/{_h(t['reason'])}</span></td></tr>")
    keys = ("n", "auto_cov", "handoff_rate", "a_acc", "b_acc", "auto_acc", "handoff_acc_ifA", "handoff_acc_ifB")
    kpi = "".join(f"<div>{k} <b>{s[k]}</b></div>" for k in keys if k in s)
    doc = f"""<!doctype html><html lang='zh'><head><meta charset='utf-8'><title>条件协作门控（一致自动 / 冲突送审）</title>
<style>body{{font:14px/1.5 -apple-system,Segoe UI,Arial;margin:24px;background:#fbfbfd;color:#1d1d1f}}
main{{max-width:1080px;margin:0 auto;background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:24px}}
h1{{font-size:20px}}table{{border-collapse:collapse;width:100%;font-size:12px}}th,td{{border:1px solid #e5e7eb;padding:4px 6px;text-align:left}}th{{background:#f3f5f7}}
.ok{{background:#e7f6ee}}.bad{{background:#fdecec}}.rev{{background:#fff7e6}}.na{{color:#9ca3af}}.rs{{color:#9ca3af;font-size:11px}}
.kpi{{display:flex;flex-wrap:wrap;gap:14px;margin:10px 0 16px}}.kpi div{{background:#f3f5f7;border-radius:8px;padding:6px 12px}}</style></head>
<body><main><h1>条件协作门控（两模型一致→自动采纳 / 冲突→人工复核）</h1>
<div class='kpi'>{kpi}</div>
<p>A=主模型，B=次模型。绿=自动且对，红=自动但错，黄=送人工复核。此门控只聚合给定概率，不调用模型；支持任意两后端/API 输出。</p>
<table><thead><tr><th>#</th><th>id</th><th>gold</th><th>A</th><th>B</th><th>confA</th><th>决策/理由</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<footer style='margin-top:16px;color:#6b7280;font-size:12px'>Offline report by YUEJIAN Eval workbench. Controlled evaluation; not an automated truth adjudicator.</footer>
</main></body></html>"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(doc)


def _h(x):
    return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Cross-model conditional collaboration gate (agreement->auto, disagreement->human handoff).")
    ap.add_argument("--probs-a", required=True, help="primary model JSONL (id + probs/scores)")
    ap.add_argument("--probs-b", required=True, help="secondary model JSONL (id + probs/scores)")
    ap.add_argument("--conf-accept", type=float, default=None,
                    help="optional: accept primary A on disagreement when max(A)>=this; else handoff")
    ap.add_argument("--out", help="write result JSON here")
    ap.add_argument("--html", help="write offline HTML trace here")
    a = ap.parse_args(argv)
    pa, gold_a, order_a = _load(a.probs_a)
    pb, _, _ = _load(a.probs_b)
    result = run(pa, gold_a, order_a, pb, a.conf_accept)
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
    if a.html:
        render_html(result, a.html)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
