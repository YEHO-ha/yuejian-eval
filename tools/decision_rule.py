"""Post-hoc decision rules: sweep a rule on a fitting split, then demand real support on a held-out split.

Why this exists: a rule that rewrites ONE prediction can look like a gain. Two of our own experiments died
that way (a dev gain of +0.25pp that was a single row, and a numeric-margin rule whose holdout went the other
way). So this tool never reports only accuracy - it reports **fixed / broke / net** flips, and `audit()` will
refuse to bless a rule whose holdout net gain is smaller than `min_net` (default 3 rows).

Row contract in: {"id", "gold", "pred", "order", "probs", "claim"?, "evidence"?}
(eval_probs-style rows work as-is; claim/evidence are only needed for the numeric flag.)

Built-in rule: `revert_low_margin` - if the model's prediction is the rule's `target` label (default
`refutes`), the pair is numeric (a numeral appears in BOTH claim and evidence), and the top-1 margin over the
runner-up is below `tau`, use the runner-up instead.

Usage:
  python tools/decision_rule.py sweep ROWS.jsonl --fit dev --holdout test --taus .05,.1,.2,.3,.4
  python tools/decision_rule.py apply ROWS.jsonl --tau .3 --target refutes
"""
import argparse
import json
import re

NUM_RE = re.compile(r"[0-9]+(?:\.[0-9]+)?|[零一二三四五六七八九十百千萬万億亿]")
DEFAULT_TAUS = (0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.55, 0.70)
MIN_NET = 3


def _text(x):
    if isinstance(x, list):
        return "\n".join(e.get("text", "") if isinstance(e, dict) else str(e) for e in x)
    return x or ""


def numeric_flag(claim, evidence):
    """True when the claim and the evidence share at least one numeral (Arabic or Chinese)."""
    return bool(set(NUM_RE.findall(claim or "")) & set(NUM_RE.findall(_text(evidence))))


def _top_two(row):
    order = row.get("order") or ["supports", "refutes", "insufficient"]
    probs = row.get("probs")
    if not probs:
        pred = row.get("pred")
        return pred, None, None, order
    top = max(range(len(probs)), key=lambda i: probs[i])
    second = max((i for i in range(len(probs)) if i != top), key=lambda i: probs[i])
    return order[top], order[second], probs[top] - probs[second], order


def revert_low_margin(row, tau, target="refutes", require_numeric=True):
    """Return the rule's label for one row (unchanged when the rule does not fire)."""
    pred, runner_up, margin, _ = _top_two(row)
    if pred != target or runner_up is None or margin is None:
        return pred, False
    if require_numeric and not numeric_flag(row.get("claim"), row.get("evidence")):
        return pred, False
    if margin < tau:
        return runner_up, True
    return pred, False


def score(rows, pred_fn):
    out = []
    for r in rows:
        pred, fired = pred_fn(r)
        out.append((r, pred, fired))
    n = len(out)
    correct = sum(1 for r, p, _ in out if p == r.get("gold"))
    fired_rows = [(r, p) for r, p, f in out if f]
    fixed = sum(1 for r, p in fired_rows if p == r.get("gold") and r.get("pred") != r.get("gold"))
    broke = sum(1 for r, p in fired_rows if r.get("pred") == r.get("gold") and p != r.get("gold"))
    refutes = [r for r, _, _ in out if r.get("pred") == "refutes"]
    return {"n": n, "accuracy": round(correct / n, 4) if n else None,
            "fired": len(fired_rows), "fixed": fixed, "broke": broke, "net": fixed - broke}


def sweep(rows, taus=DEFAULT_TAUS, target="refutes"):
    """Evaluate the built-in rule at every tau. tau=0 is the untouched baseline."""
    base = score(rows, lambda r: (r.get("pred") or _top_two(r)[0], False))
    out = [{"tau": 0.0, "baseline": True, **base}]
    for t in taus:
        s = score(rows, lambda r, t=t: revert_low_margin(r, t, target))
        out.append({"tau": t, **s})
    return out


def audit(fit_table, holdout_table, min_net=MIN_NET):
    """Decide whether the selected tau survives the holdout. Accuracy alone is never enough."""
    best = max(fit_table, key=lambda x: (x["accuracy"] or 0, x["net"])) if fit_table else None
    if not best:
        return {"promote": False, "verdict": "no fit rows"}
    tau = best["tau"]
    hold = next((h for h in holdout_table if h["tau"] == tau), None)
    if hold is None:
        return {"promote": False, "verdict": "tau %.3f not evaluated on holdout" % tau, "tau": tau}
    base = holdout_table[0]
    gain = (hold["accuracy"] or 0) - (base["accuracy"] or 0)
    ok = hold["net"] >= min_net and gain > 0
    verdict = ("promote: tau=%.3f holdout net=%+d acc %+.2fpp" % (tau, hold["net"], gain * 100)
               if ok else
               "do not promote: tau=%.3f holdout net=%+d (needs >=%d) acc %+.2fpp on n=%d - too few flips to trust"
               % (tau, hold["net"], min_net, gain * 100, hold["n"]))
    return {"promote": ok, "tau": tau, "fit_accuracy": best["accuracy"], "fit_net": best["net"],
            "holdout_accuracy": hold["accuracy"], "holdout_net": hold["net"],
            "holdout_gain_pp": round(gain * 100, 2), "verdict": verdict}


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sweep a post-hoc decision rule on fit data, audit it on holdout.")
    ap.add_argument("cmd", choices=["sweep", "apply"])
    ap.add_argument("rows")
    ap.add_argument("--fit", default=None, help="field value or JSON filter selecting fitting rows, e.g. 'dev'")
    ap.add_argument("--holdout", default=None, help="field value selecting holdout rows, e.g. 'test'")
    ap.add_argument("--taus", default=",".join(str(t) for t in DEFAULT_TAUS))
    ap.add_argument("--target", default="refutes")
    ap.add_argument("--tau", type=float, default=None)
    ap.add_argument("--min-net", type=int, default=MIN_NET)
    ns = ap.parse_args(argv)
    rows = _load(ns.rows)
    if ns.cmd == "apply":
        if ns.tau is None:
            ap.error("apply needs --tau")
        out = []
        for r in rows:
            pred, fired = revert_low_margin(r, ns.tau, ns.target)
            out.append({**r, "pred_after": pred, "fired": fired})
        print(json.dumps({"n": len(out), "fired": sum(1 for o in out if o["fired"]),
                          "changed": sum(1 for o in out if o["pred_after"] != o.get("pred"))},
                         ensure_ascii=False))
        return 0
    taus = [float(t) for t in ns.taus.split(",") if t.strip()]
    if ns.fit and ns.holdout:
        fit = [r for r in rows if ns.fit in json.dumps(r.get("source") or r.get("split") or "")]
        hold = [r for r in rows if ns.holdout in json.dumps(r.get("source") or r.get("split") or "")]
        if not fit or not hold:
            ap.error("fit/holdout selection produced an empty split (%d/%d)" % (len(fit), len(hold)))
        ft, ht = sweep(fit, taus, ns.target), sweep(hold, taus, ns.target)
        print(json.dumps({"fit": ft, "holdout": ht, "audit": audit(ft, ht, ns.min_net)},
                         ensure_ascii=False, indent=2))
        return 0
    print(json.dumps({"table": sweep(rows, taus, ns.target)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
