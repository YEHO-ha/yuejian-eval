#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""domain_breakdown.py — per-domain accuracy / uncertainty for a probability dump, with optional cross-split
rank-stability. Generalizes the r604/r605 CFEVER dev-vs-test per-domain analysis into a reusable workbench
capability (find where a model is weak, and whether that weakness is stable across splits).

  * per-domain: n, accuracy, Wilson 95% CI, insufficient-argmax rate (diagnostic before projection).
  * binary mode projects each row to {supports, refutes} (insufficient dropped, renormalised) — same convention as
    calib_service/service_pipeline.
  * optional cross-split stability: give a second dump (+ its id->domain map); reports persist rank Spearman,
    per-domain delta, and each split's lowest domain + bottom-k overlap.

Honest by construction: this is DESCRIPTIVE. It never computes per-domain significance; small domains carry wide
Wilson CIs and those are printed so a single-split "weakest domain" is not over-read.

CLI:
  python -m yuejian_tools.domain_breakdown --probs dev.jsonl --map dev_domain.jsonl --mode binary --out dom.json
  python -m yuejian_tools.domain_breakdown --probs dev.jsonl --map dev_domain.jsonl \
      --probs2 test.jsonl --map2 test_domain.jsonl --mode binary --out dom.json
"""
import argparse
import io
import json
import math
import os
import sys


def _load_probs(path):
    rows = []
    for l in io.open(path, encoding="utf-8-sig"):
        l = l.strip()
        if l:
            rows.append(json.loads(l))
    return rows


def _load_map(path):
    text = io.open(path, encoding="utf-8-sig").read()
    if path.endswith(".json") and not path.endswith(".jsonl"):
        obj = json.loads(text)
        if isinstance(obj, dict) and all(isinstance(v, str) for v in obj.values()):
            return dict(obj)  # {"id": "domain"} map
        recs = obj if isinstance(obj, list) else []
        return {r.get("id", r.get("uid")): r.get("domain") for r in recs}
    m = {}
    for l in text.splitlines():
        if not l.strip():
            continue
        o = json.loads(l)
        k = o.get("id", o.get("uid"))
        if k is not None:
            m[k] = o.get("domain")
    return m


def _project_binary(r):
    order = list(r["order"]); p = list(r["probs"])
    if "insufficient" in order:
        di = order.index("insufficient"); p[di] = 0.0; s = sum(p)
        if s <= 0:
            p = [1.0 if k != "insufficient" else 0.0 for k in order]
        else:
            p = [x / s for x in p]
    return {"id": r.get("id"), "gold": r.get("gold"), "order": order, "probs": p}


def _pred(r, mode):
    order, p = r["order"], r["probs"]
    if mode == "binary":
        ps, prf = p[order.index("supports")], p[order.index("refutes")]
        return "supports" if ps >= prf else "refutes"
    return order[max(range(len(p)), key=lambda k: p[k])]


def _wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n; denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def _per_domain(rows, dom, mode):
    agg = {}
    for r in rows:
        d = dom.get(r.get("id"))
        if d is None:
            continue
        a = agg.setdefault(d, {"n": 0, "correct": 0, "insuff": 0})
        a["n"] += 1
        a["correct"] += (_pred(r, mode) == r.get("gold"))
        if _pred(r, "argmax") == "insufficient":
            a["insuff"] += 1
    per = []
    for d, a in agg.items():
        lo, hi = _wilson(a["correct"], a["n"])
        per.append({"domain": d, "n": a["n"], "acc": round(a["correct"] / a["n"], 4),
                    "wilson95": [lo, hi], "insuff_argmax_rate": round(a["insuff"] / a["n"], 4)})
    per.sort(key=lambda x: -x["n"])
    tot_n = sum(x["n"] for x in per)
    return per, tot_n


def _spearman(rankpairs):
    d2 = sum((a - b) ** 2 for a, b in rankpairs.values())
    n = len(rankpairs)
    return round(1 - 6 * d2 / (n * (n * n - 1)), 4) if n > 1 else None


def build(probs, map_path, mode="binary", probs2=None, map2=None, bottom_k=4):
    rows = _load_probs(probs)
    dom = _load_map(map_path)
    per, tot_n = _per_domain(rows, dom, mode)
    accA = {x["domain"]: x["acc"] for x in per}
    out = {"split": "A", "n": tot_n, "mode": mode,
           "overall_acc": (round(sum(x["acc"] * x["n"] for x in per) / tot_n, 4) if tot_n else None),
           "per_domain": per}
    if probs2:
        rows2 = _load_probs(probs2)
        dom2 = _load_map(map2 or map_path)
        per2, tot2 = _per_domain(rows2, dom2, mode)
        accB = {x["domain"]: x["acc"] for x in per2}
        common = sorted(set(accA) & set(accB))
        rd = {k: i + 1 for i, k in enumerate(sorted(common, key=lambda x: accA[x], reverse=True))}
        rb = {k: i + 1 for i, k in enumerate(sorted(common, key=lambda x: accB[x], reverse=True))}
        rho = _spearman({k: (rd[k], rb[k]) for k in common})
        lowA = sorted(common, key=lambda k: accA[k])[:bottom_k]
        lowB = sorted(common, key=lambda k: accB[k])[:bottom_k]
        out["stability"] = {
            "split2": "B", "n2": tot2, "overall_acc2": (round(sum(x["acc"] * x["n"] for x in per2) / tot2, 4) if tot2 else None),
            "common_domains": len(common), "spearman_rank": rho,
            "lowest_A": lowA[0] if lowA else None, "lowest_B": lowB[0] if lowB else None,
            "bottom_k_low_on_both": sorted(set(lowA) & set(lowB), key=lambda k: accA[k]),
            "per_domain": [{"domain": k, "acc_A": accA[k], "rank_A": rd[k], "acc_B": accB[k], "rank_B": rb[k],
                            "delta_B_minus_A": round(accB[k] - accA[k], 4), "rank_shift": abs(rd[k] - rb[k])}
                           for k in sorted(common, key=lambda k: -(accA[k]))],
        }
    out["boundary"] = ("descriptive per-domain accuracy with Wilson CI; NOT per-domain significance; "
                       "small domains unreliable; check boundary of the source task yourself")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Per-domain accuracy + Wilson CI (+ optional cross-split stability)")
    ap.add_argument("--probs", required=True, help="probability dump A (.jsonl id/gold/order/probs)")
    ap.add_argument("--map", required=True, help="id->domain map for A (.jsonl id/domain, or .json {id:domain})")
    ap.add_argument("--probs2", help="optional second dump B for cross-split stability")
    ap.add_argument("--map2", help="id->domain map for B (defaults to --map)")
    ap.add_argument("--mode", choices=["binary", "argmax"], default="binary")
    ap.add_argument("--bottom-k", type=int, default=4, dest="bottom_k")
    ap.add_argument("--out", help="write full result JSON here")
    args = ap.parse_args(argv)
    res = build(args.probs, args.map, mode=args.mode, probs2=args.probs2, map2=args.map2, bottom_k=args.bottom_k)
    summary = {"overall_acc": res["overall_acc"], "n": res["n"], "domains": len(res["per_domain"])}
    if "stability" in res:
        summary["spearman_rank"] = res["stability"]["spearman_rank"]
        summary["lowest_A"] = res["stability"]["lowest_A"]
        summary["lowest_B"] = res["stability"]["lowest_B"]
        summary["low_on_both"] = res["stability"]["bottom_k_low_on_both"]
    print(json.dumps(summary, ensure_ascii=False))
    if args.out:
        with io.open(args.out, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
