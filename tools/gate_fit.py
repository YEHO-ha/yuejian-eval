"""gate_fit: fit the auto-archive gate (conf>= / margin>=) to a *specific* model artifact, and prove why
that gate must not be reused across artifacts.

Why this exists (L47, measured): a better-trained artifact is more confident, so dropping it into an
existing gate auto-archives far more rows while the accuracy *inside* the archived set falls
(dev2: 48.3% -> 67.0% archived, archived accuracy .9632 -> .9284). Nothing in the pipeline errors -
the operating point silently moved. So the gate is a per-artifact calibration, exactly like temperature
(L19). This tool makes that step explicit:

  fit      per artifact: pick the gate that maximises coverage subject to archived accuracy >= target
  check    score one artifact under one explicit gate (exit 1 if it misses the target -> usable in CI)
  compare  the drop-in fallacy, quantified: B under A's gate vs each artifact under its own fitted gate

Row contract in: {"id", "gold", "order", "probs"} (eval_probs / span_dump style rows work as-is).
Rows without gold are counted and skipped (the gate can only be fitted where correctness is observable).

Usage:
  python tools/gate_fit.py fit probs_s17.jsonl probs_s29.jsonl --target-acc .95 --out gate.json
  python tools/gate_fit.py check probs.jsonl --conf .95 --margin 0
  python tools/gate_fit.py compare --a old_probs.jsonl --b new_probs.jsonl --target-acc .95

Stdlib only.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from annotate_kit import auto_archive  # noqa: E402

DEFAULT_CONF = tuple(round(x / 100.0, 2) for x in range(60, 100))
DEFAULT_MARGIN = tuple(round(x / 100.0, 2) for x in range(0, 100, 5))


def load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def labeled(rows):
    """Rows we can score: need a gold label and at least two probabilities."""
    out = []
    for r in rows:
        g = r.get("gold")
        p = r.get("probs") or []
        if g in (None, "", "unknown") or len(p) < 2:
            continue
        out.append(r)
    return out


def score(rows, conf, margin):
    """Archived-set size/accuracy for one gate, via the same auto_archive used by the service pipeline."""
    rows = labeled(rows)
    if not rows:
        raise ValueError("no labeled rows (need 'gold' + 'probs'); the gate cannot be fitted blind")
    st = auto_archive(rows, conf_min=conf, margin_min=margin)["stats"]
    return {
        "n": st["n"],
        "auto_n": st["auto_n"],
        "human_n": st["human_n"],
        "coverage": st["coverage"],
        "auto_acc": st["auto_acc"],
        "conf": conf,
        "margin": margin,
    }


def fit(rows, target_acc=0.95, min_coverage=0.2, confs=DEFAULT_CONF, margins=DEFAULT_MARGIN):
    """Maximise coverage subject to archived accuracy >= target.

    Tie-break (measured preference, not taste): more coverage, then higher archived accuracy, then a
    *confidence-led* gate (higher conf / lower margin) - a single confidence threshold is what an owner can
    explain to a reviewer, and stacking a high margin on a low conf silently re-implements one.
    """
    rows = labeled(rows)
    if not rows:
        raise ValueError("no labeled rows (need 'gold' + 'probs'); the gate cannot be fitted blind")
    feasible = []
    for c in confs:
        for m in margins:
            s = auto_archive(rows, conf_min=c, margin_min=m)["stats"]
            if s["coverage"] >= min_coverage and s["auto_acc"] >= target_acc:
                feasible.append((s["coverage"], s["auto_acc"], c, -m, s))
    if not feasible:
        return {"ok": False, "reason": "no gate reaches archived accuracy %.3f at coverage >= %.3f"
                                       % (target_acc, min_coverage),
                "target_acc": target_acc, "min_coverage": min_coverage, "n": len(rows)}
    feasible.sort(reverse=True)
    best = feasible[0][-1]
    return {"ok": True, "gate": {"conf": best["conf_min"], "margin": best["margin_min"]},
            "coverage": best["coverage"], "auto_acc": best["auto_acc"], "auto_n": best["auto_n"],
            "n": len(rows), "target_acc": target_acc, "min_coverage": min_coverage}


def compare(a_rows, b_rows, target_acc=0.95, min_coverage=0.2, names=("A", "B")):
    """Quantify the drop-in fallacy: B under A's gate vs each artifact under its own fitted gate."""
    fa = fit(a_rows, target_acc, min_coverage)
    fb = fit(b_rows, target_acc, min_coverage)
    out = {"target_acc": target_acc, "min_coverage": min_coverage,
           "fit": {names[0]: fa, names[1]: fb}}
    if fa.get("ok") and fb.get("ok"):
        gate_a, gate_b = fa["gate"], fb["gate"]
        b_under_a = score(b_rows, gate_a["conf"], gate_a["margin"])
        a_under_a = score(a_rows, gate_a["conf"], gate_a["margin"])
        a_under_b = score(a_rows, gate_b["conf"], gate_b["margin"])
        b_under_b = score(b_rows, gate_b["conf"], gate_b["margin"])
        out["drop_in"] = {names[1]: b_under_a}
        out["own_gate"] = {names[0]: a_under_a, names[1]: b_under_b}
        out["cross"] = {names[0] + "_under_" + names[1]: a_under_b}
        warns = []
        if b_under_a["coverage"] > a_under_a["coverage"] + 0.05:
            warns.append("gate transfer raised coverage by %.1fpp" % (100 * (b_under_a["coverage"] - a_under_a["coverage"])))
        if b_under_a["auto_acc"] < a_under_a["auto_acc"] - 0.005:
            warns.append("gate transfer dropped archived accuracy by %.1fpp"
                         % (100 * (a_under_a["auto_acc"] - b_under_a["auto_acc"])))
        if b_under_b["auto_acc"] < target_acc:
            warns.append("%s cannot reach the target even with its own gate" % names[1])
        out["warnings"] = warns
        out["verdict"] = ("refit required" if warns else "gate transfers cleanly")
    else:
        out["verdict"] = "inconclusive: one artifact has no feasible gate"
    return out


def _out(obj, path):
    if path:
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=2, sort_keys=True)
    print(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fit", help="fit one gate per probabilities file")
    f.add_argument("probs", nargs="+")
    f.add_argument("--target-acc", type=float, default=0.95)
    f.add_argument("--min-coverage", type=float, default=0.2)
    f.add_argument("--out")

    c = sub.add_parser("check", help="score one file under an explicit gate (exit 1 on miss)")
    c.add_argument("probs")
    c.add_argument("--conf", type=float, required=True)
    c.add_argument("--margin", type=float, default=0.0)
    c.add_argument("--target-acc", type=float, default=0.95)
    c.add_argument("--out")

    p = sub.add_parser("compare", help="drop-in transfer vs per-artifact refit")
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--target-acc", type=float, default=0.95)
    p.add_argument("--min-coverage", type=float, default=0.2)
    p.add_argument("--names", default="A,B")
    p.add_argument("--out")

    args = ap.parse_args(argv)

    if args.cmd == "fit":
        res = {}
        for path in args.probs:
            res[os.path.basename(path)] = fit(load(path), args.target_acc, args.min_coverage)
        _out(res, args.out)
        return 0 if all(v.get("ok") for v in res.values()) else 2

    if args.cmd == "check":
        s = score(load(args.probs), args.conf, args.margin)
        s["target_acc"] = args.target_acc
        s["passes_target"] = s["auto_acc"] is not None and s["auto_acc"] >= args.target_acc
        _out(s, args.out)
        return 0 if s["passes_target"] else 1

    names = tuple(x.strip() for x in args.names.split(","))[:2]
    if len(names) != 2:
        ap.error("--names must be 'A,B'")
    res = compare(load(args.a), load(args.b), args.target_acc, args.min_coverage, names)
    _out(res, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
