"""Stratified reliability evaluation: accuracy and auto-archive behaviour per evidence stratum.

Why: a single global accuracy hides where a model is safe to auto-archive. Operationally we need to know
"for short evidence / for single-evidence rows, what accuracy and what auto-archive coverage/accuracy do
we get at the chosen gate?" This builds the strata from the *data* file (evidence text/length, number of
evidence items) and joins the *probs* dump by id — no ML dependency.

Stratify keys (numeric, bucketed):
  len   — total evidence characters, bucketed (default bins 0,50,100,200,400,800,1e9)
  count — number of evidence items when `evidence` is a list (else 1)
  sent  — sentence count of the evidence passage
Any OTHER `--by` value is treated as a **categorical field** taken from the data row (e.g. domain,
lang, source, scenario), grouping rows by its raw value — this is what enables cross-language /
cross-scenario evaluation. Unknown/missing field values are skipped.

Usage:
  python tools/stratified_eval.py --probs g25_dev2.jsonl --data dev2.jsonl --by len \
         --mode argmax --conf 0.9 --margin 0.5 --out strat.json
  python tools/stratified_eval.py --probs g25_test.jsonl --data test.jsonl --by domain --mode binary
"""
import argparse
import json
import re

LABELS = ("supports", "refutes", "insufficient")
NUMERIC = ("len", "count", "sent")


def _load(path):
    out = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def evidence_text(ev):
    if isinstance(ev, list):
        return " ".join((e.get("text", "") if isinstance(e, dict) else str(e)) for e in ev)
    return ev or ""


def evidence_count(ev):
    if isinstance(ev, list):
        return max(1, len(ev))
    return 1 if (ev or "").strip() else 0


_SPLIT = r"[。！？!?；;]"


def sentence_count(ev):
    """Number of sentences in the evidence passage (proxy for how much context is available)."""
    t = evidence_text(ev)
    return len([s for s in re.split(_SPLIT, t) if s.strip()])


def decode(order, probs, mode="argmax"):
    pairs = sorted(zip(order, probs), key=lambda kv: kv[1], reverse=True)
    if mode == "binary":
        d = dict(zip(order, probs))
        s, r = d.get("supports", 0.0), d.get("refutes", 0.0)
        if s + r <= 0:
            return None, 0.0, 0.0
        return ("supports" if s >= r else "refutes"), max(s, r) / (s + r), abs(s - r) / (s + r)
    return pairs[0][0], pairs[0][1], pairs[0][1] - pairs[1][1]


def bucket_of(x, bins):
    for i in range(len(bins) - 1):
        if bins[i] <= x < bins[i + 1]:
            return "%g-%g" % (bins[i], bins[i + 1])
    return "%g+" % bins[-2]


DEFAULT_BINS = [0, 50, 100, 200, 400, 800, 10 ** 9]


def evaluate(probs_rows, data_rows, by="len", bins=None, mode="argmax", conf=0.9, margin=0.5, min_n=0):
    numeric = by in NUMERIC
    if numeric and bins is None:
        bins = {"len": DEFAULT_BINS, "count": [0, 1, 2, 3, 4, 10 ** 9],
                "sent": [0, 1, 2, 3, 5, 10 ** 9]}.get(by, DEFAULT_BINS)
    dmap = {r.get("id"): r for r in data_rows}
    strata = {}
    for p in probs_rows:
        d = dmap.get(p.get("id"))
        if not d:
            continue
        if numeric:
            if by == "len":
                val = len(evidence_text(d.get("evidence")))
            elif by == "count":
                val = evidence_count(d.get("evidence"))
            else:
                val = sentence_count(d.get("evidence"))
            b = bucket_of(val, bins)
        else:
            # categorical field from the data row (fallback to probs row); skip if absent
            v = d.get(by, p.get(by))
            if v is None:
                continue
            b = str(v)
        pred, c, m = decode(p["order"], p["probs"], mode)
        if pred is None:
            continue
        gold = p.get("gold") or d.get("gold")
        s = strata.setdefault(b, {"n": 0, "correct": 0, "auto_n": 0, "auto_correct": 0, "conf_sum": 0.0})
        s["n"] += 1; s["conf_sum"] += c
        ok = (gold is None) or (pred == gold)
        if ok and gold is not None:
            s["correct"] += 1
        if c >= conf and m >= margin:
            s["auto_n"] += 1
            if ok:
                s["auto_correct"] += 1

    def order_key(k):
        a = k.rstrip("+").split("-")
        return float(a[0])

    out = {"by": by, "mode": mode, "conf": conf, "margin": margin, "strata": {}}
    keys = sorted(strata, key=order_key) if numeric else sorted(strata)
    for b in keys:
        s = strata[b]
        if s["n"] < min_n:
            continue
        out["strata"][b] = {
            "n": s["n"],
            "accuracy": round(s["correct"] / s["n"], 4) if s["n"] else None,
            "mean_conf": round(s["conf_sum"] / s["n"], 4) if s["n"] else None,
            "auto_n": s["auto_n"],
            "auto_coverage": round(s["auto_n"] / s["n"], 4) if s["n"] else None,
            "auto_accuracy": round(s["auto_correct"] / s["auto_n"], 4) if s["auto_n"] else None,
        }
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Stratified reliability evaluation.")
    ap.add_argument("--probs", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--by", default="len",
                    help="len|count|sent (numeric buckets) or any categorical data field (domain/lang/source/scenario)")
    ap.add_argument("--mode", default="argmax", choices=["argmax", "binary"])
    ap.add_argument("--conf", type=float, default=0.9)
    ap.add_argument("--margin", type=float, default=0.5)
    ap.add_argument("--bins", help="comma separated ascending edges, e.g. 0,50,100,200")
    ap.add_argument("--min_n", type=int, default=0, help="drop strata with fewer than N rows")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    bins = [float(x) for x in a.bins.split(",")] if a.bins else None
    rep = evaluate(_load(a.probs), _load(a.data), a.by, bins, a.mode, a.conf, a.margin, a.min_n)
    print(json.dumps(rep, ensure_ascii=False, indent=2)[:4000])
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
