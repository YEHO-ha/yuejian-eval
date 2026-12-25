# -*- coding: utf-8 -*-
"""Model-agnostic multi-evidence aggregation & selection: MAX baseline vs EMC (Entail-Max vs
Contradict-Max), ported verbatim from the validated research plugin (service_emc.py, I09/I10).

Why: the shipped MAX aggregation takes the per-class maximum across evidence sentences, so an
unrelated high-neutral distractor can veto a genuine supporting/refuting sentence and flip the
decision to insufficient. EMC decides by max-entail vs max-contradict across sentences; neutral
(insufficient) only when BOTH are below threshold. The gain appears ONLY under distractors
(no-distractor behaviour is identical to MAX) -- see docs.

Input row (JSONL):
  {"id": str, "gold"?: "supports|refutes|insufficient",
   "evidences": [{"entail": f, "contradict": f, "neutral": f, "own"?: bool, "text"?: str}, ...]}
  (probs may come from ANY backend/API -> multi-model reusable. Optional "probs":[s,r,i] also accepted
   with order supports,refutes,insufficient.)

Usage:
  python -m yuejian_tools.emc_select --probs evprobs.jsonl [--thr 0.5] [--out trace.json] [--html r.html]
"""
import argparse
import json
import os

CLASSES = ["supports", "refutes", "insufficient"]
CK = {"supports": "entail", "refutes": "contradict", "insufficient": "neutral"}
DECIDED = ("supports", "refutes")


def _probs(ev):
    """Return {supports,refutes,insufficient} for one evidence dict."""
    if all(k in ev for k in ("entail", "contradict", "neutral")):
        return {"supports": float(ev["entail"]), "refutes": float(ev["contradict"]),
                "insufficient": float(ev["neutral"])}
    if "probs" in ev and len(ev["probs"]) == 3:
        return {"supports": float(ev["probs"][0]), "refutes": float(ev["probs"][1]),
                "insufficient": float(ev["probs"][2])}
    raise ValueError("evidence needs entail/contradict/neutral or probs[3]: %r" % (ev,))


def aggregate_max(evidences, thr=0.5):
    """MAX baseline: per-class max across evidence, then argmax of the three maxima; abstain if top<thr."""
    looks = [_probs(e) for e in evidences]
    n = len(looks)
    best = {c: (max(range(n), key=lambda j: looks[j][c]), max(looks[j][c] for j in range(n))) for c in CLASSES}
    # argmax over classes in canonical order
    label = max(CLASSES, key=lambda c: best[c][1])
    conf = best[label][1]
    if conf < thr:
        return {"label": "abstain", "cited": None, "confidence": round(conf, 6), "detail": "max_top_below_thr"}
    cited = best[label][0] if label in DECIDED else None
    return {"label": label, "cited": cited, "confidence": round(conf, 6), "detail": "max_argmax"}


def aggregate_emc(evidences, thr=0.5):
    """EMC: max-entail vs max-contradict across sentences (neutral only when both below thr)."""
    looks = [_probs(e) for e in evidences]
    n = len(looks)
    je = max(range(n), key=lambda j: looks[j]["supports"])
    jc = max(range(n), key=lambda j: looks[j]["refutes"])
    pe = looks[je]["supports"]
    pc = looks[jc]["refutes"]
    pn = max(looks[j]["insufficient"] for j in range(n))
    if pe >= thr and pe >= pc:
        return {"label": "supports", "cited": je, "confidence": round(pe, 6), "detail": "emc_max_entail>=thr"}
    if pc >= thr and pc > pe:
        return {"label": "refutes", "cited": jc, "confidence": round(pc, 6), "detail": "emc_max_contradict>=thr"}
    if pn >= thr:
        return {"label": "insufficient", "cited": None, "confidence": round(pn, 6), "detail": "emc_evidenced_insufficient(both_sr_below_thr)"}
    return {"label": "abstain", "cited": None, "confidence": round(max(pe, pc), 6), "detail": "emc_low_confidence_top<thr"}


def run(evidences_rows, thr=0.5):
    """Decide each row under MAX and EMC; return per-row trace + summary (if gold present)."""
    trace = []
    for r in evidences_rows:
        evs = r.get("evidences") or []
        if not evs:
            mx = {"label": "abstain", "cited": None, "confidence": 0.0, "detail": "no_evidence"}
            em = dict(mx)
        else:
            mx = aggregate_max(evs, thr)
            em = aggregate_emc(evs, thr)
        trace.append({"id": r.get("id"), "gold": r.get("gold"), "n_evidence": len(evs),
                      "max": mx, "emc": em})
    summary = {"n": len(trace), "thr": thr}
    graded = [t for t in trace if t["gold"] in CLASSES]
    if graded:
        summary["acc_max"] = round(sum(1 for t in graded if t["max"]["label"] == t["gold"]) / len(graded), 4)
        summary["acc_emc"] = round(sum(1 for t in graded if t["emc"]["label"] == t["gold"]) / len(graded), 4)
        summary["emc_fixed"] = sum(1 for t in graded if t["max"]["label"] != t["gold"] and t["emc"]["label"] == t["gold"])
        summary["emc_broke"] = sum(1 for t in graded if t["max"]["label"] == t["gold"] and t["emc"]["label"] != t["gold"])
        summary["graded"] = len(graded)
    return {"summary": summary, "trace": trace}


def _own_idx(r):
    for i, e in enumerate(r.get("evidences") or []):
        if e.get("own"):
            return i
    return 0


def render_html(result, path):
    s = result["summary"]; trace = result["trace"]
    rows = []
    for i, t in enumerate(trace):
        cm = "ok" if t["gold"] and t["max"]["label"] == t["gold"] else ("na" if not t["gold"] else "bad")
        ce = "ok" if t["gold"] and t["emc"]["label"] == t["gold"] else ("na" if not t["gold"] else "bad")
        rows.append(f"<tr><td>{i}</td><td>{_h(str(t['id'])[:22])}</td><td>{t['n_evidence']}</td>"
                    f"<td>{_h(str(t['gold']))}</td>"
                    f"<td class='{cm}'>{_h(t['max']['label'])}/{t['max']['cited']}</td>"
                    f"<td class='{ce}'>{_h(t['emc']['label'])}/{t['emc']['cited']}</td></tr>")
    kpi = "".join(f"<div>{k} <b>{s[k]}</b></div>" for k in ("n", "acc_max", "acc_emc", "emc_fixed", "emc_broke") if k in s)
    doc = f"""<!doctype html><html lang='zh'><head><meta charset='utf-8'><title>多证据聚合 trace（MAX vs EMC）</title>
<style>body{{font:14px/1.5 -apple-system,Segoe UI,Arial;margin:24px;background:#fbfbfd;color:#1d1d1f}}
main{{max-width:1000px;margin:0 auto;background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:24px}}
h1{{font-size:20px}}table{{border-collapse:collapse;width:100%;font-size:12px}}th,td{{border:1px solid #e5e7eb;padding:4px 6px;text-align:left}}th{{background:#f3f5f7}}
.ok{{background:#e7f6ee}}.bad{{background:#fdecec}}.na{{color:#9ca3af}}.kpi{{display:flex;gap:14px;margin:10px 0 16px}}.kpi div{{background:#f3f5f7;border-radius:8px;padding:6px 12px}}</style></head>
<body><main><h1>多证据聚合 / 选择 trace（MAX vs EMC）</h1>
<div class='kpi'>{kpi}</div>
<p>单元格=判定/引用证据索引(0=原句)。绿=对，红=错。EMC 收益仅在存在干扰证据时出现；无干扰时与 MAX 持平。</p>
<table><thead><tr><th>#</th><th>id</th><th>#ev</th><th>gold</th><th>MAX(label/cited)</th><th>EMC(label/cited)</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<footer style='margin-top:16px;color:#6b7280;font-size:12px'>Offline report by YUEJIAN Eval workbench. Controlled evaluation; not an automated truth adjudicator.</footer>
</main></body></html>"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(doc)


def _h(x):
    return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="MAX vs EMC multi-evidence aggregation trace (model-agnostic).")
    ap.add_argument("--probs", required=True, help="JSONL rows {id,gold?,evidences:[{entail,contradict,neutral,...}]}")
    ap.add_argument("--thr", type=float, default=0.5)
    ap.add_argument("--out", help="write result JSON here")
    ap.add_argument("--html", help="write offline HTML trace here")
    a = ap.parse_args(argv)
    rows = load(a.probs)
    result = run(rows, a.thr)
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
    if a.html:
        render_html(result, a.html)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
