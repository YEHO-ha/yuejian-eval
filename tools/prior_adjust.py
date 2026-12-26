"""Binary/tristate prior & class-bias adjustment for probability dumps.

Motivated by V8 r102: a tristate model over-abstains on binary (supports/refutes) tasks;
multiplying p(insufficient) by w_ins (<1) recovers relation accuracy but destroys
truncated-evidence insuff detection. So this is a *scenario switch*, not a global fix.

Modes:
  * --insuff-prior w      : scale p(insufficient) by w (<1) then argmax (binary switch).
  * --priors a,b,c [--tau] : logit prior-correction p_y / prior_y**tau then argmax.
  * --class-bias bs,br,bi : additive per-class score offset in log space, argmax(log p + b).
                            (raises a class recall, e.g. boost supports to fix under-abstention.)
  * --cv K [--cv-grid]    : K-fold OUT-OF-SAMPLE evaluation of the class-bias knob; on each
                            fold the bias is fit (macro-F1 grid) on train, applied to held-out
                            test, aggregated -> honest OOS accuracy / macro-F1 / per-class.

Input is a probability dump jsonl: {"id","gold"(optional),"order":[labels],"probs":[...]}.

CLI:
  python tools/prior_adjust.py --probs p.jsonl --insuff-prior 0.05 [--out preds.jsonl]
  python tools/prior_adjust.py --probs p.jsonl --class-bias 1.2,0,0
  python tools/prior_adjust.py --probs p.jsonl --cv 5
"""
import argparse
import json
import math
import random

LABELS3 = ["supports", "refutes", "insufficient"]


def adjust_one(order, probs, insuff_prior):
    """Return predicted label after scaling the insufficient-class probability."""
    adj = []
    for lab, p in zip(order, probs):
        adj.append(p * insuff_prior if lab == "insufficient" else p)
    best = max(range(len(adj)), key=lambda i: adj[i])
    return order[best]


def adjust_all(order, probs, priors, tau=1.0):
    """Logit-style prior correction: p_y / prior_y**tau, then argmax.

    `priors` maps every label in `order` to its training prior (need not sum to 1 here, but
    must be positive). tau=0 is a no-op; tau=1 fully removes the training prior.
    """
    adj = []
    for lab, p in zip(order, probs):
        pri = priors.get(lab)
        if not pri or pri <= 0:
            raise ValueError("missing/non-positive prior for label %r" % lab)
        adj.append(p / (pri ** tau))
    best = max(range(len(adj)), key=lambda i: adj[i])
    return order[best]


def bias_adjust(order, probs, bias):
    """Additive class-bias in log space: argmax(log p_y + b_y). b default 0 per class."""
    best = 0
    best_v = None
    for i, (lab, p) in enumerate(zip(order, probs)):
        v = math.log(max(p, 1e-12)) + float(bias.get(lab, 0.0))
        if best_v is None or v > best_v:
            best_v = v
            best = i
    return order[best]


def _gold_ok(g):
    return g in ("supports", "refutes", "insufficient")


def run_bias(rows, bias):
    preds, gold = {}, {}
    for r in rows:
        preds[r["id"]] = bias_adjust(r["order"], r["probs"], bias)
        g = r.get("gold")
        if _gold_ok(g):
            gold[r["id"]] = g
    return preds, gold


def _macro_f1_on(rows, idxs, guess):
    labels = LABELS3
    conf = {c: {d: 0 for d in labels} for c in labels}
    for i in idxs:
        conf[rows[i]["gold"]][guess[i]] += 1
    mf = 0.0
    for c in labels:
        tp = conf[c][c]
        fp = sum(conf[g][c] for g in labels) - tp
        fn = sum(conf[c].values()) - tp
        P = tp / (tp + fp) if tp + fp else 0.0
        R = tp / (tp + fn) if tp + fn else 0.0
        mf += (2 * P * R / (P + R)) if (P + R) else 0.0
    return mf / 3.0


def cv_bias(rows, k=5, grid=None, seed=42):
    """K-fold OOS evaluation of the per-class bias knob (fit on train, score on held-out)."""
    rows = [r for r in rows if _gold_ok(r.get("gold"))]
    n = len(rows)
    if n == 0:
        return {"n": 0}, []
    if grid is None:
        grid = [(bs, br, 0.0) for bs in (0.0, 0.3, 0.6, 0.9, 1.2, 1.5) for br in (0.0, 0.3, 0.6)]
    idx = list(range(n))
    random.Random(seed).shuffle(idx)
    folds = [idx[f::k] for f in range(k)]
    oos = {}
    chosen = []
    for f in range(k):
        test = set(folds[f])
        train = [i for i in range(n) if i not in test]
        best_mf = None
        bb = (0.0, 0.0, 0.0)
        for b in grid:
            bias = dict(zip(LABELS3, b))
            guess = {i: bias_adjust(rows[i]["order"], rows[i]["probs"], bias) for i in train}
            mf = _macro_f1_on(rows, train, guess)
            if best_mf is None or mf > best_mf:
                best_mf = mf
                bb = b
        chosen.append(list(bb))
        bias = dict(zip(LABELS3, bb))
        for i in folds[f]:
            oos[rows[i]["id"]] = bias_adjust(rows[i]["order"], rows[i]["probs"], bias)
    gold = {rows[i]["id"]: rows[i]["gold"] for i in range(n)}
    return metrics(oos, gold), chosen


def run_all(rows, priors, tau):
    preds, gold = {}, {}
    for r in rows:
        preds[r["id"]] = adjust_all(r["order"], r["probs"], priors, tau)
        g = r.get("gold")
        if _gold_ok(g):
            gold[r["id"]] = g
    return preds, gold


def run(rows, insuff_prior):
    preds, gold = {}, {}
    for r in rows:
        preds[r["id"]] = adjust_one(r["order"], r["probs"], insuff_prior)
        g = r.get("gold")
        if _gold_ok(g):
            gold[r["id"]] = g
    return preds, gold


def metrics(preds, gold):
    n = len(gold)
    if n == 0:
        return {"n": 0}
    correct = sum(preds[i] == g for i, g in gold.items())
    per = {}
    for c in ("supports", "refutes", "insufficient"):
        tp = sum(gold[i] == c and preds[i] == c for i in gold)
        fp = sum(gold[i] != c and preds[i] == c for i in gold)
        fn = sum(gold[i] == c and preds[i] != c for i in gold)
        P = tp / (tp + fp) if tp + fp else 0.0
        R = tp / (tp + fn) if tp + fn else 0.0
        per[c] = {"precision": round(P, 4), "recall": round(R, 4), "f1": round(2 * P * R / (P + R), 4) if P + R else 0.0}
    return {"n": n, "accuracy": round(correct / n, 4),
            "macro_f1": round(sum(v["f1"] for v in per.values()) / 3, 4), "per_class": per}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Prior / class-bias adjustment for probability dumps.")
    ap.add_argument("--probs", required=True)
    ap.add_argument("--insuff-prior", type=float, help="multiplier for p(insufficient), e.g. 0.05")
    ap.add_argument("--priors", help="full prior correction: supports,refutes,insufficient (positive), e.g. 0.333,0.231,0.435")
    ap.add_argument("--tau", type=float, default=1.0, help="prior-correction strength for --priors (0=off)")
    ap.add_argument("--class-bias", help="additive per-class log-space bias: supports,refutes,insufficient e.g. 1.2,0,0")
    ap.add_argument("--cv", type=int, help="K-fold OUT-OF-SAMPLE eval of the class-bias knob (e.g. 5)")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    if not args.insuff_prior and not args.priors and not args.class_bias and not args.cv:
        ap.error("pass one of --insuff-prior / --priors / --class-bias / --cv")
    rows = [json.loads(l) for l in open(args.probs, encoding="utf-8-sig") if l.strip()]
    if args.cv:
        res, chosen = cv_bias(rows, k=args.cv)
        out_obj = {"mode": "cv_class_bias", "k": args.cv, "oos": res, "chosen_bias_per_fold": chosen}
        print(json.dumps(out_obj, ensure_ascii=False, indent=2))
        return 0 if rows else 1
    if args.class_bias:
        vals = [float(x) for x in args.class_bias.split(",")]
        if len(vals) != 3:
            ap.error("--class-bias needs three values supports,refutes,insufficient")
        preds, gold = run_bias(rows, dict(zip(LABELS3, vals)))
    elif args.priors:
        vals = [float(x) for x in args.priors.split(",")]
        if len(vals) != 3 or any(v <= 0 for v in vals):
            ap.error("--priors needs three positive values")
        preds, gold = run_all(rows, dict(zip(LABELS3, vals)), args.tau)
    else:
        if not (0 < args.insuff_prior <= 1):
            ap.error("--insuff-prior must be in (0, 1]")
        preds, gold = run(rows, args.insuff_prior)
    print(json.dumps(metrics(preds, gold), ensure_ascii=False, indent=2))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            for rid, p in preds.items():
                fh.write(json.dumps({"id": rid, "pred": p}, ensure_ascii=False) + "\n")
    return 0 if rows else 1


if __name__ == "__main__":
    raise SystemExit(main())
