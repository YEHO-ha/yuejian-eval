"""Align multiple prediction branches on the SAME gold/reference and the SAME denominator, and give a
paired McNemar net-fix / net-harm verdict. This is the "three-branch same-protocol alignment" piece:
relation / evidence-select / span branches all emit {id, pred}; this tool puts them on one table.

Inputs:
  --gold   gold.jsonl   each line {"id":..., "relation": <label>}   (or "gold"/"label"/"expected")
  --branch NAME=preds.jsonl  (repeatable) each line {"id":..., "pred": <label>}

Same denominator = the intersection of ids present in gold and in EVERY branch (so cross-branch numbers
are comparable; nothing is scored on a subset only one branch happened to cover).

CLI:
  python tools/branch_align.py --gold gold.jsonl --branch base=preds_base.jsonl --branch sel=preds_sel.jsonl
"""
import argparse
import json
import math
import sys


def _rel(row):
    for k in ("relation", "gold", "label", "expected"):
        if row.get(k) is not None:
            return row[k]
    return None


def load_gold(path):
    out = {}
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            out[r["id"]] = _rel(r)
    return out


def load_preds(path):
    out = {}
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            out[r["id"]] = r.get("pred", r.get("relation"))
    return out


def mcnemar(b, c):
    """Exact two-sided binomial McNemar on discordant counts b, c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = 2.0 * sum(math.comb(n, j) for j in range(k + 1)) / (2 ** n)
    return min(1.0, p)


def align(gold, branches):
    ids = [i for i, g in gold.items() if g is not None and all(i in p for p in branches.values())]
    n = len(ids)
    metrics = {}
    for name, pred in branches.items():
        correct = {i: (pred[i] == gold[i]) for i in ids}
        acc = sum(correct.values()) / n if n else None
        metrics[name] = {"acc": round(acc, 4) if acc is not None else None, "correct": correct}
    pairs = []
    names = list(branches)
    for x in range(len(names)):
        for y in range(x + 1, len(names)):
            A, B = names[x], names[y]
            ca, cb = metrics[A]["correct"], metrics[B]["correct"]
            only_b = sum(1 for i in ids if cb[i] and not ca[i])   # B fixes, A wrong
            only_a = sum(1 for i in ids if ca[i] and not cb[i])   # A fixes, B wrong
            p = mcnemar(only_b, only_a)
            d = (metrics[B]["acc"] or 0) - (metrics[A]["acc"] or 0)
            if only_b > only_a and p < 0.05:
                verdict = "net_fix(%s>%s)" % (B, A)
            elif only_a > only_b and p < 0.05:
                verdict = "net_harm(%s<%s)" % (B, A)
            else:
                verdict = "inconclusive"
            pairs.append({"A": A, "B": B, "accA": metrics[A]["acc"], "accB": metrics[B]["acc"],
                          "delta_pp": round(d * 100, 2), "onlyB_correct": only_b,
                          "onlyA_correct": only_a, "p": round(p, 5), "verdict": verdict})
    return {"n": n, "metrics": {k: v["acc"] for k, v in metrics.items()}, "pairs": pairs}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Branch alignment + paired net-fix/harm verdict")
    ap.add_argument("--gold", required=True)
    ap.add_argument("--branch", action="append", required=True, help="NAME=preds.jsonl (repeatable)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    branches = {}
    for spec in args.branch:
        name, _, path = spec.partition("=")
        branches[name] = load_preds(path)
    report = align(load_gold(args.gold), branches)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
