"""Binary-mode prior adjustment: down-weight the `insufficient` class before argmax.

Motivated by V8 r102: a tristate model over-abstains on binary (supports/refutes) tasks;
multiplying p(insufficient) by w_ins (<1) recovers relation accuracy but destroys
truncated-evidence insuff detection. So this is a *scenario switch*, not a global fix.

Input is a probability dump jsonl: {"id","gold"(optional),"order":[3 labels],"probs":[3]}.

CLI:
  python tools/prior_adjust.py --probs p.jsonl --insuff-prior 0.05 [--out preds.jsonl]
"""
import argparse
import json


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


def run_all(rows, priors, tau):
    preds, gold = {}, {}
    for r in rows:
        preds[r["id"]] = adjust_all(r["order"], r["probs"], priors, tau)
        g = r.get("gold")
        if g in ("supports", "refutes", "insufficient"):
            gold[r["id"]] = g
    return preds, gold


def run(rows, insuff_prior):
    preds, gold = {}, {}
    for r in rows:
        preds[r["id"]] = adjust_one(r["order"], r["probs"], insuff_prior)
        g = r.get("gold")
        if g in ("supports", "refutes", "insufficient"):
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
    ap = argparse.ArgumentParser(description="Scale p(insufficient) for binary-mode inference.")
    ap.add_argument("--probs", required=True)
    ap.add_argument("--insuff-prior", type=float, help="multiplier for p(insufficient), e.g. 0.05")
    ap.add_argument("--priors", help="full prior correction: supports,refutes,insufficient (positive), e.g. 0.333,0.231,0.435")
    ap.add_argument("--tau", type=float, default=1.0, help="prior-correction strength for --priors (0=off)")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    if not args.insuff_prior and not args.priors:
        ap.error("pass either --insuff-prior or --priors")
    rows = [json.loads(l) for l in open(args.probs, encoding="utf-8-sig") if l.strip()]
    if args.priors:
        labels = ["supports", "refutes", "insufficient"]
        vals = [float(x) for x in args.priors.split(",")]
        if len(vals) != 3 or any(v <= 0 for v in vals):
            ap.error("--priors needs three positive values")
        preds, gold = run_all(rows, dict(zip(labels, vals)), args.tau)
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
