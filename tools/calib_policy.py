"""calib_policy: enforce the temperature-scaling rule that our experiments actually support (r319-r325).

The rule, in full:
  1. A scalar temperature T fitted on an INDEPENDENT same-domain calibration set transfers to a never-used
     test set: ECE .074 -> .049 (-34%), NLL -4.1%, while AP / ranking is bit-identical. So T is a
     *reporting* fix (scores become usable probabilities and alert budgets become meaningful) - never an
     accuracy claim.
  2. T must NOT be transferred across languages or domains: on Cantonese the fitted T is 1.35 and the
     Chinese thresholds do NOT carry (coverage 35% -> 4.4%). Cross-domain requires a refit on target data.

This module turns that into a checkable verdict for a prob dump ({id,gold,order,probs}):
    python tools/calib_policy.py --probs p.jsonl --temp 0.70 --domain en
Outputs SHIP / HOLD plus the ECE and NLL before/after, the T that a 5-fold CV would pick, and the reason.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lang_calib as lc  # noqa: E402

# Domains where a fixed T has been verified to transfer (L18: English RAGTruth-derived splits).
FIXED_DOMAIN_OK = ("en",)


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    for i, r in enumerate(rows):
        for k in ("gold", "order", "probs"):
            if k not in r:
                raise ValueError("row %d missing field %r" % (i, k))
        if len(r["probs"]) != len(r["order"]) or r["gold"] not in r["order"]:
            raise ValueError("row %d: probs/order mismatch or gold not in order" % i)
    return rows


def evaluate(rows, declared_temp, domain, fitted_domain="en", bins=10,
             min_ece_gain=0.10, ece_ok=0.05, tol=0.15):
    """Return a dict with ship/hold verdict + evidence. Pure function, no I/O."""
    if not rows:
        raise ValueError("no rows")
    temp = float(declared_temp)
    domain = str(domain).lower()
    ece_before = lc.ece(rows, bins, 1.0)
    ece_after = lc.ece(rows, bins, temp)
    nll_before = lc.nll(rows, 1.0)
    nll_after = lc.nll(rows, temp)
    fit = lc.temperature_fit(rows)
    reasons = []
    if domain not in FIXED_DOMAIN_OK and domain != str(fitted_domain).lower():
        reasons.append("cross-domain: T=%s was fitted on %r; on %r a refit is required "
                       "(Cantonese fitted T*=1.35 and Chinese thresholds do not carry)" % (temp, fitted_domain, domain))
    if abs(temp - fit["best_T"]) > tol:
        reasons.append("declared T=%s differs from this dump's CV T*=%.2f by >%.2f" % (temp, fit["best_T"], tol))
    gained = (ece_before is not None and ece_after is not None
              and (ece_after <= ece_ok or ece_after <= ece_before * (1.0 - min_ece_gain)))
    if not gained:
        reasons.append("declared T does not reduce ECE by >=%.0f%% and ECE_after %.4f > %.4f"
                       % (min_ece_gain * 100, ece_after if ece_after is not None else -1, ece_ok))
    ship = not reasons
    rep = {
        "n": len(rows),
        "domain": domain,
        "declared_temp": temp,
        "cv_fit": {"best_T": fit["best_T"], "best_nll": fit["best_nll"], "nll_at_1": fit["nll_at_1"]},
        "ece_before": ece_before, "ece_after": ece_after,
        "ece_rel_gain": round((ece_before - ece_after) / ece_before, 4) if ece_before else None,
        "nll_before": nll_before, "nll_after": nll_after,
        "nll_rel_gain": round((nll_before - nll_after) / nll_before, 4) if nll_before else None,
        "ship": ship,
        "verdict": ("SHIP fixed T=%s for domain %r: ECE %.4f -> %.4f (%.0f%%), NLL %.4f -> %.4f"
                    % (temp, domain, ece_before, ece_after,
                      100.0 * (ece_before - ece_after) / ece_before if ece_before else 0.0,
                       nll_before, nll_after)) if ship else ("HOLD: " + " | ".join(reasons)),
    }
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check a fixed temperature against a real prob dump (L18 rule).")
    ap.add_argument("--probs", required=True)
    ap.add_argument("--temp", type=float, required=True)
    ap.add_argument("--domain", default="en")
    ap.add_argument("--fitted-domain", default="en")
    ap.add_argument("--bins", type=int, default=10)
    ap.add_argument("--min-ece-gain", type=float, default=0.10)
    ap.add_argument("--ece-ok", type=float, default=0.05)
    ap.add_argument("--tol", type=float, default=0.15)
    ap.add_argument("--out", default=None)
    ns = ap.parse_args(argv)
    rep = evaluate(_load(ns.probs), ns.temp, ns.domain, ns.fitted_domain, ns.bins,
                   ns.min_ece_gain, ns.ece_ok, ns.tol)
    if ns.out:
        with open(ns.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ship"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
