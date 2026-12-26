#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""recipe_transfer.py — audit whether a service recipe (temperature + gate) fitted on one split/domain can be
BORROWED onto another probability dump, or must be REFIT.

Generalizes the r601 empirical finding (a temperature fitted on CFEVER dev, T=1.95, does NOT transfer to the
official test split where the model is already calibrated at its own refit T~=1.15) into a reusable workbench
capability. It is deliberately conservative and honest:

  * borrowed side: apply the borrowed temperature to the target and measure the target's ECE at that T (plus
    gate coverage/archived-accuracy at the borrowed (conf, margin) on the borrowed-temperature-scaled confidences).
  * refit side: call calib_service.build_recipe on the target to get the honest out-of-fold temperature and gate.
  * verdict: `refit_required` if borrowing the temperature WORSENS the target's ECE versus T=1 (beyond ``tol``),
    OR the borrowed temperature is far from the target's own refit temperature (beyond ``temp_gap``); else
    `transfer_ok`.

CLI:
  python -m yuejian_tools.recipe_transfer --target test_probs.jsonl \
      --recipe dev_recipe.json --mode binary --target-acc 0.90 --out transfer.json
  # or specify the borrowed knobs directly:
  python -m yuejian_tools.recipe_transfer --target test_probs.jsonl --temp 1.95 --gate-conf 0.6 --gate-margin 0.0
"""
import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lang_calib as lc  # noqa: E402
import calib_service as CS  # noqa: E402


def _scaled(rows, temp):
    """Rescale each row's probabilities by a temperature (returns new rows)."""
    return [{"id": r.get("id"), "gold": r.get("gold"), "order": r["order"],
             "probs": lc._softmax_t(r["probs"], temp)} for r in rows]


def _load_target(target_path, mode):
    rows = CS.load(target_path)
    if mode == "binary":
        rows = [CS._project_binary(r) for r in rows]
        rows = [r for r in rows if r.get("gold") in ("supports", "refutes")]
    return rows


def _read_recipe(recipe):
    """Extract (temp, gate(conf,margin)|None) from a service recipe dict (service_config-compatible or flat)."""
    temp = recipe.get("temp")
    gate = None
    g = recipe.get("gate")
    if isinstance(g, dict):
        inner = g.get("gate") if isinstance(g.get("gate"), dict) else g
        if isinstance(inner, dict) and "conf" in inner:
            gate = (inner.get("conf"), inner.get("margin", 0.0))
    if gate is None and "conf" in recipe:
        gate = (recipe.get("conf"), recipe.get("margin", 0.0))
    return temp, gate


def build(target_path, borrowed_temp, borrowed_gate=None, mode="binary", target_acc=0.90,
          min_coverage=0.20, folds=5, bins=10, seed=7, tol=0.01, temp_gap=0.25):
    """Compare a borrowed recipe vs an honest refit on ``target_path``. Returns a JSON-able dict."""
    rows = _load_target(target_path, mode)
    n = len(rows)
    if n == 0:
        return {"error": "empty target after loading/filtering", "target": target_path, "mode": mode}

    ece_t1 = lc.ece(rows, bins=bins, temp=1.0)
    acc_t1 = lc.accuracy(rows, temp=1.0)
    ece_borrowed = lc.ece(rows, bins=bins, temp=borrowed_temp) if borrowed_temp else ece_t1
    gate_borrowed = None
    if borrowed_gate and borrowed_gate[0] is not None:
        gate_borrowed = CS._gate_apply(_scaled(rows, borrowed_temp or 1.0),
                                       borrowed_gate[0], borrowed_gate[1] or 0.0)

    refit = CS.build_recipe([target_path], mode=mode, target_acc=target_acc,
                            min_coverage=min_coverage, folds=folds, bins=bins, seed=seed)
    refit_temp = refit.get("temp")
    refit_ece = refit.get("ece_after")  # out-of-fold ECE at the refit temperature (honest)

    reasons = []
    harms = (ece_borrowed is not None and ece_t1 is not None and ece_borrowed > ece_t1 + tol)
    temp_far = (refit_temp is not None and borrowed_temp is not None
                and abs(borrowed_temp - refit_temp) > temp_gap)
    if harms:
        reasons.append("borrowed T=%.3f worsens target ECE vs T=1 (%.4f > %.4f)" %
                       (borrowed_temp, ece_borrowed, ece_t1))
    if temp_far:
        reasons.append("borrowed T=%.3f is far from target refit T=%.3f (gap>%.2f)" %
                       (borrowed_temp, refit_temp, temp_gap))
    decision = "refit_required" if (harms or temp_far) else "transfer_ok"
    if decision == "transfer_ok" and not reasons:
        reasons.append("borrowed T within %.2f of refit and does not worsen target ECE" % temp_gap)

    delta_borrow_vs_refit = None
    if ece_borrowed is not None and refit_ece is not None:
        delta_borrow_vs_refit = round(ece_borrowed - refit_ece, 4)

    return {
        "target": target_path,
        "mode": mode,
        "n": n,
        "borrowed": {
            "temp": borrowed_temp,
            "gate": ({"conf": borrowed_gate[0], "margin": borrowed_gate[1]} if borrowed_gate else None),
            "ece_at_borrowed": ece_borrowed,
            "accuracy": acc_t1,
            "gate_applied": gate_borrowed,
        },
        "target_baseline": {"ece_T1": ece_t1, "accuracy": acc_t1},
        "refit_on_target": {
            "temp": refit_temp,
            "ece_before": refit.get("ece_before"),
            "ece_after": refit_ece,
            "gate": (refit.get("gate") or {}).get("gate"),
            "out_of_sample": refit.get("out_of_sample"),
        },
        "verdict": {
            "decision": decision,
            "delta_ece_borrowed_vs_refit": delta_borrow_vs_refit,
            "temp_gap": (round(abs(borrowed_temp - refit_temp), 4)
                         if (borrowed_temp is not None and refit_temp is not None) else None),
            "reasons": reasons,
        },
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit whether a service recipe transfers or must be refit")
    ap.add_argument("--target", required=True, help="target probability dump (.jsonl: id/gold/order/probs)")
    ap.add_argument("--recipe", help="service recipe/config JSON to borrow temp+gate from")
    ap.add_argument("--temp", type=float, help="borrowed temperature (if not using --recipe)")
    ap.add_argument("--gate-conf", type=float, default=None)
    ap.add_argument("--gate-margin", type=float, default=None)
    ap.add_argument("--mode", choices=["argmax", "binary"], default="binary")
    ap.add_argument("--target-acc", type=float, default=0.90)
    ap.add_argument("--min-coverage", type=float, default=0.20)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--bins", type=int, default=10)
    ap.add_argument("--tol", type=float, default=0.01)
    ap.add_argument("--temp-gap", type=float, default=0.25)
    ap.add_argument("--out", help="write full result JSON here")
    args = ap.parse_args(argv)

    temp, gate = args.temp, None
    if args.gate_conf is not None:
        gate = (args.gate_conf, args.gate_margin or 0.0)
    if args.recipe:
        with io.open(args.recipe, encoding="utf-8-sig") as f:
            rec = json.load(f)
        rtemp, rgate = _read_recipe(rec)
        if temp is None:
            temp = rtemp
        if gate is None:
            gate = rgate
        if rec.get("mode"):
            args.mode = rec["mode"]
    if temp is None:
        ap.error("provide --temp or --recipe with a temperature")

    res = build(args.target, temp, gate, mode=args.mode, target_acc=args.target_acc,
                min_coverage=args.min_coverage, folds=args.folds, bins=args.bins,
                tol=args.tol, temp_gap=args.temp_gap)
    print(json.dumps({"decision": res.get("verdict", {}).get("decision"),
                      "borrowed_temp": temp,
                      "target_ece_T1": res.get("target_baseline", {}).get("ece_T1"),
                      "ece_at_borrowed": res.get("borrowed", {}).get("ece_at_borrowed"),
                      "refit_temp": res.get("refit_on_target", {}).get("temp"),
                      "refit_ece": res.get("refit_on_target", {}).get("ece_after")}, ensure_ascii=False))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
