"""Paired comparison of two prediction dumps on the same items - the significance part of unified evaluation.

Two accuracies side by side can differ by noise; a paired design on the same items is far more sensitive. This tool
takes two probability files keyed by `id`, aligns them, and reports:

  * accuracy per side and the paired difference,
  * a McNemar discordant-pair test (exact binomial, two-sided) - correct for paired binary outcomes,
  * a paired bootstrap CI over items for the accuracy difference (resampling items, both sides together),
  * the label-level shift (which class each side predicts differently) so a "gap" can be located, not just counted.

Usage:
  python tools/paired_test.py --a zh_probs.jsonl --b yue_probs.jsonl
  python tools/paired_test.py --a a.jsonl --b b.jsonl --boot 5000 --seed 7
"""
import argparse
import json
import math
import random


def _load(path):
    with open(path, encoding="utf-8") as fh:
        out = {}
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line)
            rid = str(r.get("id"))
            if "order" in r and "probs" in r and r["order"]:
                out[rid] = r
        return out


def pred(rec):
    order, probs = rec["order"], rec["probs"]
    return order[max(range(len(probs)), key=lambda i: probs[i])]


def align(a, b):
    ids = [i for i in a if i in b]
    ids.sort()
    return ids


def mcnemar(correct_a, correct_b):
    """Exact two-sided McNemar on discordant pairs."""
    b = sum(1 for x, y in zip(correct_a, correct_b) if x and not y)   # a right, b wrong
    c = sum(1 for x, y in zip(correct_a, correct_b) if y and not x)   # b right, a wrong
    n = b + c
    if n == 0:
        return {"b": 0, "c": 0, "p": 1.0}
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return {"b": b, "c": c, "p": round(min(1.0, 2 * tail), 6)}


def paired_bootstrap(correct_a, correct_b, boot=5000, seed=7):
    n = len(correct_a)
    if not n:
        return {"mean_diff": None, "ci": None}
    diffs = [1.0 * a - 1.0 * b for a, b in zip(correct_a, correct_b)]
    mean = sum(diffs) / n
    rng = random.Random(seed)
    samples = []
    for _ in range(boot):
        s = 0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        samples.append(s / n)
    samples.sort()
    lo = samples[int(0.025 * boot)]
    hi = samples[int(0.975 * boot) - 1]
    return {"mean_diff": round(mean, 4), "ci": [round(lo, 4), round(hi, 4)], "boot": boot, "seed": seed}


def compare(a, b, boot=5000, seed=7, name_a="A", name_b="B"):
    ids = align(a, b)
    if not ids:
        return {"error": "no shared ids", "n": 0}
    ca, cb, golds, pa, pb = [], [], [], [], []
    for i in ids:
        g = a[i]["gold"]
        pa_, pb_ = pred(a[i]), pred(b[i])
        golds.append(g)
        pa.append(pa_)
        pb.append(pb_)
        ca.append(1 if pa_ == g else 0)
        cb.append(1 if pb_ == g else 0)
    n = len(ids)
    acc_a, acc_b = sum(ca) / n, sum(cb) / n
    shifts = {}
    for x, y in zip(pa, pb):
        if x != y:
            shifts["%s->%s" % (x, y)] = shifts.get("%s->%s" % (x, y), 0) + 1
    return {"n": n, "names": [name_a, name_b],
            "acc": {name_a: round(acc_a, 4), name_b: round(acc_b, 4)},
            "diff": round(acc_a - acc_b, 4),
            "mcnemar": mcnemar(ca, cb),
            "bootstrap": paired_bootstrap(ca, cb, boot, seed),
            "prediction_shifts": dict(sorted(shifts.items(), key=lambda kv: -kv[1])),
            "both_right": sum(1 for x, y in zip(ca, cb) if x and y),
            "both_wrong": sum(1 for x, y in zip(ca, cb) if not x and not y)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Paired significance test for two prediction dumps on the same items.")
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--name-a", default="A")
    ap.add_argument("--name-b", default="B")
    ap.add_argument("--boot", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default=None)
    ns = ap.parse_args(argv)
    rep = compare(_load(ns.a), _load(ns.b), ns.boot, ns.seed, ns.name_a, ns.name_b)
    if ns.out:
        with open(ns.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
