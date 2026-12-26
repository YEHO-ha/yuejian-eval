"""Native-vs-trained baseline comparison: quantify how much task training exceeds a public
backbone model, with a paired McNemar significance test. Turns the one-off "exceed native"
analysis into an auditable, reusable workbench step.

Each side is a probability dump JSONL: {"id","order":[...],"probs":[...],"gold"?:...}.
The native side may carry arbitrary label names; pass --native-map to translate them into the
canonical set {supports,refutes,insufficient} (e.g. CONTRADICTION:refutes,NEUTRAL:insufficient,
ENTAILMENT:supports). Rows are paired by id; gold is taken from either side (must agree).

Usage:
  python tools/native_baseline.py --native native.jsonl --trained trained.jsonl \
      [--native-map a:b,c:d] [--out gap.json]
"""
import argparse
import json
import math

LABELS = ("supports", "refutes", "insufficient")


def load_rows(path):
    out = []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def parse_map(spec):
    """'CONTRADICTION:refutes,ENTAILMENT:supports' -> {'CONTRADICTION':'refutes',...}"""
    m = {}
    if not spec:
        return m
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            raise ValueError("bad map entry %r (want src:dst)" % part)
        src, dst = part.split(":", 1)
        m[src.strip()] = dst.strip()
    return m


def canonicalize(row, cmap):
    """Return (order, probs) in canonical label space, aggregated by label."""
    order = row.get("order") or []
    probs = row.get("probs") or []
    if len(order) != len(probs):
        raise ValueError("order/probs length mismatch for id=%r" % row.get("id"))
    acc = {}
    for lab, p in zip(order, probs):
        cl = cmap.get(lab, lab)
        if cl not in LABELS:
            raise ValueError("label %r maps to %r which is not canonical" % (lab, cl))
        acc[cl] = acc.get(cl, 0.0) + float(p)
    order2 = [l for l in LABELS if l in acc]
    probs2 = [acc[l] for l in order2]
    return order2, probs2


def _pred(order, probs):
    best = max(range(len(probs)), key=lambda i: probs[i])
    return order[best]


def _f1(preds, golds, label):
    tp = sum(1 for p, g in zip(preds, golds) if p == label and g == label)
    fp = sum(1 for p, g in zip(preds, golds) if p == label and g != label)
    fn = sum(1 for p, g in zip(preds, golds) if p != label and g == label)
    pr = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / (tp + fn) if tp + fn else 0.0
    return (2 * pr * rc / (pr + rc)) if pr + rc else 0.0


def score(pairs):
    """pairs: list of (order, probs, gold). Returns metrics dict."""
    preds = [_pred(o, p) for o, p, g in pairs]
    golds = [g for o, p, g in pairs]
    n = len(preds)
    correct = [1 if p == g else 0 for p, g in zip(preds, golds)]
    per = {lab: _f1(preds, golds, lab) for lab in LABELS}
    present = [lab for lab in LABELS if any(g == lab for g in golds)]
    macro = sum(per[l] for l in present) / len(present) if present else 0.0
    return {
        "n": n,
        "acc": sum(correct) / n if n else 0.0,
        "macroF1": macro,
        "per_class_F1": {k: round(v, 6) for k, v in per.items()},
        "correct": correct,
        "preds": preds,
        "golds": golds,
    }


def _lpmf(k, n):
    return (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) - n * math.log(2.0))


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p-value from discordant counts b, c (binomial n=b+c, p=0.5)."""
    n = b + c
    if n == 0:
        return 1.0
    m = min(b, c)
    tail = sum(math.exp(_lpmf(k, n)) for k in range(m + 1))
    return min(1.0, 2.0 * tail)


def compare(native_rows, trained_rows, cmap=None):
    cmap = cmap or {}
    nat = {}
    for r in native_rows:
        o, p = canonicalize(r, cmap)
        nat[str(r["id"])] = (o, p, r.get("gold"))
    tr = {str(r["id"]): r for r in trained_rows}
    ids = sorted(i for i in nat if i in tr)
    npairs, tpair, golds = [], [], []
    for i in ids:
        no, np_, ngold = nat[i]
        to, tp_ = canonicalize(tr[i], {})
        g = ngold if ngold is not None else tr[i].get("gold")
        tg = tr[i].get("gold")
        if g is not None and tg is not None and g != tg:
            raise ValueError("gold mismatch for id=%r: native=%r trained=%r" % (i, g, tg))
        golds.append(g)
        npairs.append((no, np_, g))
        tpair.append((to, tp_, g))
    nat_s = score(npairs)
    tr_s = score(tpair)
    b = sum(1 for nc, tc in zip(nat_s["correct"], tr_s["correct"]) if nc == 0 and tc == 1)
    c = sum(1 for nc, tc in zip(nat_s["correct"], tr_s["correct"]) if nc == 1 and tc == 0)
    p = mcnemar_exact(b, c)
    return {
        "n": len(ids),
        "native": {k: nat_s[k] for k in ("acc", "macroF1", "per_class_F1")},
        "trained": {k: tr_s[k] for k in ("acc", "macroF1", "per_class_F1")},
        "delta": {
            "acc_pp": round(100 * (tr_s["acc"] - nat_s["acc"]), 4),
            "macroF1_pp": round(100 * (tr_s["macroF1"] - nat_s["macroF1"]), 4),
        },
        "mcnemar": {"native_wrong_trained_right": b, "native_right_trained_wrong": c, "p_value": p},
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Native-vs-trained baseline gap + McNemar test.")
    ap.add_argument("--native", required=True, help="native (zero-shot) probs JSONL")
    ap.add_argument("--trained", required=True, help="trained model probs JSONL")
    ap.add_argument("--native-map", default="", help="src:dst,src:dst label translation for native")
    ap.add_argument("--out", help="write result JSON here")
    args = ap.parse_args(argv)
    res = compare(load_rows(args.native), load_rows(args.trained), parse_map(args.native_map))
    txt = json.dumps(res, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(txt)
    print(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
