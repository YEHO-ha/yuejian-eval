"""Expert agreement and gold-set assembly for 3-class evidence relation labels (G5).

The annotation kit already computes Cohen's kappa for two sheets. A real expert panel needs more than that:

  * `fleiss(sheets)`      - many raters, items rated by 2..k raters (variable n per item), plus per-class
                            agreement and a `disagreements()` triage list
  * `majority_gold()`     - adjudicated sheets -> a gold file, with everything unresolved listed instead of
                            silently outvoted
  * `plan()`              - how many items to annotate before kappa's 95% CI is narrow enough to conclude
                            anything (simulated, so the answer is honest about sampling noise)
  * `model_vs_gold()`     - kappa and per-class P/R/F1 between a model's predictions and expert gold

All stdlib-only, offline. Labels are the project's three: supports / refutes / insufficient.

Usage:
  python tools/agreement.py fleiss --sheet A=a.jsonl --sheet B=b.jsonl [--sheet C=c.jsonl]
  python tools/agreement.py gold  --sheet A=a.jsonl --sheet B=b.jsonl --out gold.jsonl [--min-agree 2]
  python tools/agreement.py plan  --kappa 0.7 --half-width 0.10
  python tools/agreement.py model --preds preds.jsonl --gold gold.jsonl
"""
import argparse
import json
import math
import random

LABELS = ("supports", "refutes", "insufficient")


# ---------------------------------------------------------------- loading
def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def sheet_of(rows, label_field="label"):
    """{id: label} for one annotator, skipping unlabelled rows."""
    out = {}
    for r in rows:
        lab = r.get(label_field) or r.get("gold")
        if lab in LABELS:
            out[str(r["id"])] = lab
    return out


# ---------------------------------------------------------------- agreement
def _cohen(a, b):
    """Cohen's kappa over the ids both annotators labelled."""
    ids = sorted(set(a) & set(b))
    if not ids:
        return None
    n = len(ids)
    po = sum(1 for i in ids if a[i] == b[i]) / n
    pa = {l: sum(1 for i in ids if a[i] == l) / n for l in LABELS}
    pb = {l: sum(1 for i in ids if b[i] == l) / n for l in LABELS}
    pe = sum(pa[l] * pb[l] for l in LABELS)
    if abs(1 - pe) < 1e-12:
        return 1.0 if po == 1 else 0.0
    return (po - pe) / (1 - pe)


def cohen(a, b):
    ids = sorted(set(a) & set(b))
    k = _cohen(a, b)
    return {"n_common": len(ids), "cohen_kappa": None if k is None else round(k, 4),
            "observed_agreement": round(sum(1 for i in ids if a[i] == b[i]) / len(ids), 4) if ids else None}


def fleiss(sheets):
    """Fleiss' kappa with variable raters per item (generalised form), plus per-class agreement.

    sheets: {name: {id: label}}. Items need at least 2 ratings to contribute.
    Per-class agreement = of the items at least one rater called that class, the share where all raters
    agreed on it. That is the number a protocol discussion actually needs ("where do we disagree?").
    """
    names = sorted(sheets)
    ids = sorted(set().union(*[set(s) for s in sheets.values()])) if sheets else []
    n_ij = {}
    total_ratings = 0
    for i in ids:
        counts = {l: 0 for l in LABELS}
        for nm in names:
            lab = sheets[nm].get(i)
            if lab in LABELS:
                counts[lab] += 1
                total_ratings += 1
        n_ij[i] = counts

    usable = [i for i in ids if sum(n_ij[i].values()) >= 2]
    if not usable:
        return {"n_items": 0, "n_raters": len(names), "fleiss_kappa": None, "note": "no item has >=2 ratings"}
    p_bar = 0.0
    for i in usable:
        ni = sum(n_ij[i].values())
        p_bar += (sum(v * v for v in n_ij[i].values()) - ni) / (ni * (ni - 1))
    p_bar /= len(usable)
    p_j = {l: sum(n_ij[i][l] for i in usable) / sum(sum(n_ij[i].values()) for i in usable) for l in LABELS}
    pe = sum(v * v for v in p_j.values())
    kappa = (p_bar - pe) / (1 - pe) if abs(1 - pe) > 1e-12 else (1.0 if p_bar == 1 else 0.0)

    per_class = {}
    for l in LABELS:
        touched = [i for i in usable if n_ij[i][l] > 0]
        unanimous = [i for i in touched if n_ij[i][l] == sum(n_ij[i].values())]
        per_class[l] = {"items_called": len(touched),
                        "unanimous_when_called": len(unanimous),
                        "agreement": round(len(unanimous) / len(touched), 4) if touched else None}
    return {"n_items": len(usable), "n_raters": len(names), "n_ratings": total_ratings,
            "fleiss_kappa": round(kappa, 4), "observed_agreement": round(p_bar, 4),
            "expected_agreement": round(pe, 4), "per_class": per_class,
            "interpretation": interpret(kappa)}


def interpret(k):
    if k is None:
        return "not computable"
    if k >= 0.8:
        return "good (>=0.80)"
    if k >= 0.6:
        return "acceptable (0.60-0.80)"
    if k >= 0.4:
        return "weak (0.40-0.60): revise the protocol before scaling up"
    return "poor (<0.40): do not scale up"


def disagreements(sheets, key=None):
    """Items where the raters do not all agree, most contested first (fewest agreeing raters, then ties)."""
    names = sorted(sheets)
    ids = sorted(set().union(*[set(s) for s in sheets.values()])) if sheets else []
    out = []
    for i in ids:
        labs = {nm: sheets[nm][i] for nm in names if i in sheets[nm]}
        if len(labs) < 2:
            continue
        counts = {}
        for v in labs.values():
            counts[v] = counts.get(v, 0) + 1
        if len(counts) == 1:
            continue
        top = max(counts.values())
        winners = sorted(k for k, v in counts.items() if v == top)
        out.append({"id": i, "labels": labs, "n_raters": len(labs), "mode": winners if len(winners) == 1 else winners,
                    "agreement": round(top / len(labs), 4),
                    "unresolved_tie": len(winners) > 1})
    out.sort(key=lambda r: (r["agreement"], r["unresolved_tie"]))
    return out


def majority_gold(sheets, min_agree=2, min_raters=2):
    """Adjudicated sheets -> gold rows. Anything below the threshold is returned as `unresolved`, not dropped."""
    names = sorted(sheets)
    ids = sorted(set().union(*[set(s) for s in sheets.values()])) if sheets else []
    gold, unresolved = [], []
    for i in ids:
        labs = {nm: sheets[nm][i] for nm in names if i in sheets[nm]}
        counts = {}
        for v in labs.values():
            counts[v] = counts.get(v, 0) + 1
        top = max(counts.values()) if counts else 0
        winners = [k for k, v in counts.items() if v == top]
        if len(labs) >= min_raters and top >= min_agree and len(winners) == 1:
            gold.append({"id": i, "gold": winners[0], "n_raters": len(labs),
                         "votes": counts, "agreement": round(top / len(labs), 4)})
        else:
            unresolved.append({"id": i, "votes": counts, "n_raters": len(labs),
                               "reason": "tie" if len(winners) > 1 else "below min_agree"})
    return gold, unresolved


# ---------------------------------------------------------------- planning
def _simulate_kappa(n, p_correct, prevalence, rng):
    """Two raters, latent true class, each correct with prob p_correct (else uniform over the other two)."""
    labs = list(prevalence)
    a, b = {}, {}
    for k in range(n):
        true = rng.choices(labs, weights=[prevalence[l] for l in labs])[0]
        others = [l for l in labs if l != true]
        a[k] = true if rng.random() < p_correct else rng.choice(others)
        b[k] = true if rng.random() < p_correct else rng.choice(others)
    return _cohen(a, b)


def plan(kappa=0.7, half_width=0.10, prevalence=None, sims=200, seed=17, grid=(30, 50, 80, 120, 200, 300, 500, 800, 1200)):
    """Item count needed for a 95% CI half-width on kappa no wider than `half_width`.

    Simulation, not a promise: it says what sampling noise looks like AT the agreement level you expect. If
    your annotators disagree more than assumed, you need more items - rerun plan() with your observed kappa.
    """
    prevalence = prevalence or {"supports": 0.34, "refutes": 0.33, "insufficient": 0.33}
    rng = random.Random(seed)
    # solve for p_correct that lands near the requested kappa on a large sample
    lo, hi, p = 0.34, 0.999, None
    for _ in range(40):
        mid = (lo + hi) / 2
        k = _simulate_kappa(4000, mid, prevalence, rng)
        if k is None:
            break
        if k < kappa:
            lo = mid
        else:
            hi = mid
        p = mid
    rows, recommended = [], None
    for n in grid:
        ks, hws = [], []
        for _ in range(sims):
            k = _simulate_kappa(n, p, prevalence, rng)
            if k is None:
                continue
            ks.append(k)
            hws.append(1.96 * (k * (1 - k) / n) ** 0.5)   # normal-approx SE for a proportion-like statistic
        if not ks:
            continue
        mean_k = sum(ks) / len(ks)
        mean_hw = sum(hws) / len(hws)
        rows.append({"n": n, "mean_kappa": round(mean_k, 4), "mean_half_width": round(mean_hw, 4)})
        if recommended is None and mean_hw <= half_width:
            recommended = n
    return {"target_kappa": kappa, "target_half_width": half_width, "assumed_p_correct": round(p, 4),
            "prevalence": prevalence, "sims": sims, "grid": rows,
            "recommended_n": recommended,
            "note": ("annotate at least %d items to get a 95%% CI half-width <= %.2f at kappa~%.2f"
                     % (recommended, half_width, kappa)) if recommended else
                    ("even %d items is not enough at this agreement level; raise n or accept a wider CI"
                     % grid[-1])}


# ---------------------------------------------------------------- model vs experts
def model_vs_gold(preds, gold):
    """preds: {id: label}; gold: {id: label}. kappa + per-class precision/recall/F1."""
    ids = sorted(set(preds) & set(gold))
    if not ids:
        return {"n_common": 0, "note": "no overlapping ids"}
    a = {i: preds[i] for i in ids}
    b = {i: gold[i] for i in ids}
    per = {}
    for l in LABELS:
        tp = sum(1 for i in ids if a[i] == l and b[i] == l)
        fp = sum(1 for i in ids if a[i] == l and b[i] != l)
        fn = sum(1 for i in ids if a[i] != l and b[i] == l)
        prec = tp / (tp + fp) if tp + fp else None
        rec = tp / (tp + fn) if tp + fn else None
        f1 = (2 * prec * rec / (prec + rec)) if prec and rec else (0.0 if (prec is not None and rec is not None) else None)
        per[l] = {"precision": None if prec is None else round(prec, 4),
                  "recall": None if rec is None else round(rec, 4),
                  "f1": None if f1 is None else round(f1, 4)}
    acc = sum(1 for i in ids if a[i] == b[i]) / len(ids)
    return {"n_common": len(ids), "accuracy": round(acc, 4),
            "cohen_kappa": round(_cohen(a, b), 4) if _cohen(a, b) is not None else None, "per_class": per}


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description="Expert agreement (multi-rater kappa), gold assembly and planning.")
    ap.add_argument("cmd", choices=["fleiss", "gold", "plan", "model"])
    ap.add_argument("--sheet", action="append", default=[], help="NAME=path.jsonl (repeatable)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--min-agree", type=int, default=2)
    ap.add_argument("--min-raters", type=int, default=2)
    ap.add_argument("--kappa", type=float, default=0.7)
    ap.add_argument("--half-width", type=float, default=0.10)
    ap.add_argument("--sims", type=int, default=200)
    ap.add_argument("--preds", default=None)
    ap.add_argument("--gold", default=None)
    ns = ap.parse_args(argv)
    sheets = {}
    for spec in ns.sheet:
        name, _, path = spec.partition("=")
        if not path:
            ap.error("--sheet must be NAME=path, got %r" % spec)
        sheets[name] = sheet_of(_load(path))
    if ns.cmd == "fleiss":
        if len(sheets) < 2:
            ap.error("fleiss needs at least two --sheet")
        rep = fleiss(sheets)
        rep["disagreements"] = disagreements(sheets)[:20]
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0
    if ns.cmd == "gold":
        if len(sheets) < 2 or not ns.out:
            ap.error("gold needs at least two --sheet and --out")
        gold, unresolved = majority_gold(sheets, ns.min_agree, ns.min_raters)
        with open(ns.out, "w", encoding="utf-8") as fh:
            for g in gold:
                fh.write(json.dumps(g, ensure_ascii=False) + "\n")
        print(json.dumps({"gold": len(gold), "unresolved": len(unresolved), "out": ns.out,
                          "unresolved_items": unresolved[:20]}, ensure_ascii=False, indent=2))
        return 0
    if ns.cmd == "plan":
        print(json.dumps(plan(ns.kappa, ns.half_width, sims=ns.sims), ensure_ascii=False, indent=2))
        return 0
    if ns.cmd == "model":
        if not ns.preds or not ns.gold:
            ap.error("model needs --preds and --gold")
        pr = {str(r["id"]): (r.get("relation") or r.get("pred") or r.get("gold")) for r in _load(ns.preds)}
        gd = {str(r["id"]): (r.get("gold") or r.get("label")) for r in _load(ns.gold)}
        print(json.dumps(model_vs_gold(pr, gd), ensure_ascii=False, indent=2))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
