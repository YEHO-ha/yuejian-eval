"""Multi-evidence aggregation: combine per-evidence class probabilities into one decision per claim.

Motivation: a claim usually comes with several candidate evidences (one relevant, several irrelevant).
The tristate model scores claim+evidence pairs only; something must pool them. This module provides the
standard pooling rules *and* keeps the per-item detail so a caller can audit which item drove the call.

Strategies:
  mean     — arithmetic mean of probabilities (renormalised)
  max      — per-label maximum probability, then renormalise (an "any evidence supports" rule)
  noisy_or — 1 - prod(1 - p_l) per label, renormalised (independent-evidence OR)
  top1     — take the single most confident item (no pooling; control condition)
  weighted — confidence-weighted mean using each item's max prob as weight

Rows: each item {"id": ..., "label_group": <claim id>, "order": [...], "probs": [...]}

Usage:
  python tools/aggregate.py --probs items.jsonl --strategy mean --out agg.jsonl
"""
import argparse
import json
import math


def _norm(d):
    s = sum(d.values())
    if s <= 0:
        return None
    return {k: v / s for k, v in d.items()}


def pool(items, strategy="mean", renormalise=True):
    """items: list of dicts with order/probs. Returns (order, probs) or None."""
    if not items:
        return None
    order = list(items[0]["order"])
    vecs = []
    for it in items:
        if list(it["order"]) != order:
            raise ValueError("inconsistent label order across items")
        d = dict(zip(it["order"], it["probs"]))
        vecs.append(d)
    if strategy == "mean":
        agg = {l: sum(v[l] for v in vecs) / len(vecs) for l in order}
    elif strategy == "max":
        agg = {l: max(v[l] for v in vecs) for l in order}
    elif strategy == "noisy_or":
        agg = {}
        for l in order:
            prod = 1.0
            for v in vecs:
                prod *= max(0.0, 1.0 - v[l])
            agg[l] = 1.0 - prod
    elif strategy == "top1":
        best = max(vecs, key=lambda v: max(v.values()))
        agg = dict(best)
    elif strategy == "weighted":
        tot = 0.0
        agg = {l: 0.0 for l in order}
        for v in vecs:
            w = max(v.values())
            tot += w
            for l in order:
                agg[l] += w * v[l]
        if tot > 0:
            agg = {l: agg[l] / tot for l in order}
    else:
        raise ValueError("unknown strategy: %s" % strategy)
    if not renormalise:
        return order, [agg[l] for l in order]
    n = _norm(agg)
    if n is None:
        return None
    return order, [n[l] for l in order]


STRATEGIES = ("mean", "max", "noisy_or", "top1", "weighted")


def group_by(items, key="label_group"):
    groups = {}
    for it in items:
        groups.setdefault(it.get(key), []).append(it)
    return groups


def select_by(items, order, label="insufficient"):
    """Return the single item with the LOWEST probability of `label` (a relevance proxy).

    Empirically the max-probability ranking is useless for picking the relevant evidence, while
    p(insufficient) is informative (see docs/CASE_STUDIES.md §15): irrelevant evidence is scored as
    "does not address the claim" with high probability.
    """
    if not items:
        return None
    best, best_v = None, None
    for it in items:
        d = dict(zip(it["order"], it["probs"]))
        v = d.get(label, 1.0)
        if best_v is None or v < best_v:
            best, best_v = it, v
    return best


def aggregate_file(items, strategy="mean", key="label_group", drop_prefix=None):
    out = []
    for gid, group in group_by(items, key).items():
        res = pool(group, strategy)
        if res is None:
            continue
        order, probs = res
        gold = next((it.get("gold") for it in group if it.get("gold")), None)
        out.append({"id": gid, "order": order, "probs": probs, "n_items": len(group), "gold": gold})
    return out


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="Aggregate per-evidence probabilities per claim.")
    ap.add_argument("--probs", required=True)
    ap.add_argument("--strategy", default="mean", choices=STRATEGIES)
    ap.add_argument("--key", default="label_group")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rows = _load(a.probs)
    agg = aggregate_file(rows, a.strategy, a.key)
    print(json.dumps({"n_groups": len(agg), "strategy": a.strategy, "sample": agg[:2]}, ensure_ascii=False)[:2000])
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            for r in agg:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
