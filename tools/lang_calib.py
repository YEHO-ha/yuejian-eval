"""Per-language threshold calibration: fit on one language's dev slice, then judge it on the holdout.

W27 showed a Chinese-calibrated confidence threshold does not transfer to Cantonese claims. This tool answers the
follow-up question properly, without letting anyone pick the threshold after seeing the test slice:

  1. fit temperature T on dev by 3-class NLL (optional, reported either way),
  2. sweep confidence thresholds on DEV and record coverage/accuracy for each,
  3. pick ONE threshold with a rule declared up front (`--min-acc`, `--min-n`) - or report that no threshold
     satisfies it, which is a real answer, not a failure to try,
  4. evaluate that single threshold on the holdout and print the verdict honestly.

Usage:
  python tools/lang_calib.py --dev canto_dev.jsonl --test canto_test.jsonl --min-acc 0.90 --min-n 10
  python tools/lang_calib.py --dev d.jsonl --test t.jsonl --taus 0.6,0.7,0.8,0.85,0.9 --no-temp
"""
import argparse
import json
import math
import statistics

LABELS = ("supports", "refutes", "insufficient")


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _top(probs):
    i = max(range(len(probs)), key=lambda k: probs[k])
    s = sorted(probs, reverse=True)
    return i, s[0], s[0] - s[1]


def _softmax_t(probs, temp):
    if temp == 1.0:
        return probs
    z = [math.log(max(p, 1e-12)) / temp for p in probs]
    m = max(z)
    e = [math.exp(v - m) for v in z]
    tot = sum(e)
    return [v / tot for v in e]


def nll(rows, temp=1.0):
    tot = 0.0
    for r in rows:
        p = _softmax_t(r["probs"], temp)
        g = r["order"].index(r["gold"])
        tot += -math.log(max(p[g], 1e-12))
    return tot / len(rows) if rows else None


def temperature_fit(rows, lo=0.5, hi=3.0, step=0.05):
    grid, T, best = [], lo, None
    while T <= hi + 1e-9:
        v = nll(rows, round(T, 2))
        grid.append({"T": round(T, 2), "nll": round(v, 4)})
        if best is None or v < best[1]:
            best = (round(T, 2), v)
        T += step
    return {"best_T": best[0], "best_nll": round(best[1], 4), "nll_at_1": round(nll(rows, 1.0), 4),
            "grid": grid}


def band(rows, tau, margin=None, temp=1.0):
    auto_n = auto_ok = 0
    for r in rows:
        p = _softmax_t(r["probs"], temp)
        i, c, mg = _top(p)
        if c >= tau and (margin is None or mg >= margin):
            auto_n += 1
            if r["order"][i] == r["gold"]:
                auto_ok += 1
    return {"tau": tau, "auto_n": auto_n, "coverage": round(auto_n / len(rows), 4) if rows else None,
            "auto_acc": round(auto_ok / auto_n, 4) if auto_n else None}


def accuracy(rows, temp=1.0):
    ok = 0
    for r in rows:
        p = _softmax_t(r["probs"], temp)
        i, _, _ = _top(p)
        if r["order"][i] == r["gold"]:
            ok += 1
    return round(ok / len(rows), 4) if rows else None


def ece(rows, bins=10, temp=1.0):
    conf, correct = [], []
    for r in rows:
        p = _softmax_t(r["probs"], temp)
        i, c, _ = _top(p)
        conf.append(c)
        correct.append(1 if r["order"][i] == r["gold"] else 0)
    n = len(rows)
    if not n:
        return None
    total = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [k for k in range(n) if conf[k] > lo and conf[k] <= hi] if b else \
              [k for k in range(n) if conf[k] >= 0 and conf[k] <= hi]
        if not idx:
            continue
        mc = sum(conf[k] for k in idx) / len(idx)
        ma = sum(correct[k] for k in idx) / len(idx)
        total += len(idx) / n * abs(mc - ma)
    return round(total, 4)


def risk_coverage(rows, temp=1.0, points=10):
    """Selective-prediction risk-coverage curve and AURC (area under risk-coverage; lower is better).

    Items are accepted from highest top-1 confidence down. For the prefix of the k most confident items,
    risk_k = 1 - accuracy(prefix). AURC is the mean selective risk over all prefixes (a standard estimator,
    lower = the confidence ranking is better at isolating its own mistakes). Perfect ranking on a perfect
    model -> 0.0; accepting items in the wrong order (confident-but-wrong first) -> towards 1.0.
    """
    if not rows:
        return None
    n = len(rows)
    scored = []
    for r in rows:
        p = _softmax_t(r["probs"], temp)
        i, c, _ = _top(p)
        scored.append((c, 1 if r["order"][i] == r["gold"] else 0))
    scored.sort(key=lambda x: -x[0])
    ok = 0
    prefix_risk = []
    for k, (c, corr) in enumerate(scored, 1):
        ok += corr
        prefix_risk.append(1.0 - ok / k)
    aurc = sum(prefix_risk) / n
    curve = []
    for d in range(1, points + 1):
        k = max(1, min(n, round(d / points * n)))
        acc = 1.0 - prefix_risk[k - 1]
        curve.append({"coverage": round(k / n, 3), "acc": round(acc, 4), "risk": round(1.0 - acc, 4)})
    return {"n": n, "base_acc": round(1.0 - prefix_risk[-1], 4), "aurc": round(aurc, 4), "curve": curve}


def _ece_from(confs, corrects, bins=10):
    n = len(confs)
    if not n:
        return None
    total = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [k for k in range(n) if (confs[k] >= 0 and confs[k] <= hi)] if b == 0 else \
              [k for k in range(n) if confs[k] > lo and confs[k] <= hi]
        if not idx:
            continue
        mc = sum(confs[k] for k in idx) / len(idx)
        ma = sum(corrects[k] for k in idx) / len(idx)
        total += len(idx) / n * abs(mc - ma)
    return round(total, 4)


def _aurc_from(confs, corrects):
    n = len(confs)
    if not n:
        return None
    order = sorted(range(n), key=lambda k: -confs[k])
    ok = 0
    s = 0.0
    for rank, k in enumerate(order, 1):
        ok += corrects[k]
        s += 1.0 - ok / rank
    return round(s / n, 4)


def temperature_cv(rows, folds=5, seed=7, bins=10):
    """Cross-validated temperature scaling: does it reduce ECE, and does it move selective ranking (AURC)?

    Temperature scaling keeps each item's argmax (so correctness is unchanged) but, because the softmax
    renormalisation is per-item, it can reorder items by confidence across the set — so AURC is NOT strictly
    invariant. This reports out-of-fold ECE and AURC before/after so the effect is measured, not assumed.
    """
    import random
    n = len(rows)
    if n == 0:
        return None
    idx = list(range(n))
    random.Random(seed).shuffle(idx)
    fs = max(1, math.ceil(n / folds))
    temps, tc, tk, bc, bk = [], [], [], [], []
    for f in range(folds):
        test_idx = idx[f * fs:(f + 1) * fs]
        if not test_idx:
            continue
        tset = set(test_idx)
        train = [rows[i] for i in idx if i not in tset]
        if not train:
            continue
        T = temperature_fit(train)["best_T"]
        temps.append(T)
        for i in test_idx:
            r = rows[i]
            i0, c0, _ = _top(_softmax_t(r["probs"], 1.0))
            bc.append(c0); bk.append(1 if r["order"][i0] == r["gold"] else 0)
            i1, c1, _ = _top(_softmax_t(r["probs"], T))
            tc.append(c1); tk.append(1 if r["order"][i1] == r["gold"] else 0)
    return {"n": n, "folds": len(temps), "temps": temps,
            "median_T": round(statistics.median(temps), 4) if temps else None,
            "ece_before": _ece_from(bc, bk, bins), "ece_after": _ece_from(tc, tk, bins),
            "aurc_before": _aurc_from(bc, bk), "aurc_after": _aurc_from(tc, tk)}


def run(dev, test, min_acc=0.90, min_n=10, taus=None, fit_temp=True, margin=None):
    taus = taus or [0.60, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
    rep = {"dev_n": len(dev), "test_n": len(test),
           "dev_acc": accuracy(dev), "test_acc": accuracy(test),
           "ece": {"dev": ece(dev), "test": ece(test)},
           "rule": {"min_acc": min_acc, "min_n": min_n, "margin": margin}}
    _rc_dev, _rc_test = risk_coverage(dev), risk_coverage(test)
    rep["risk_coverage"] = {
        "dev": {"aurc": _rc_dev["aurc"], "base_acc": _rc_dev["base_acc"]} if _rc_dev else None,
        "test": {"aurc": _rc_test["aurc"], "base_acc": _rc_test["base_acc"]} if _rc_test else None,
    }
    if fit_temp:
        rep["temperature"] = temperature_fit(dev)
    temp = rep.get("temperature", {}).get("best_T", 1.0) if fit_temp else 1.0
    rep["dev_sweep"] = [band(dev, t, margin, temp) for t in taus]
    rep["test_sweep"] = [band(test, t, margin, temp) for t in taus]

    chosen = None
    for s in rep["dev_sweep"]:
        if s["auto_acc"] is not None and s["auto_acc"] >= min_acc and s["auto_n"] >= min_n:
            chosen = s
            break
    rep["chosen"] = chosen
    if chosen is None:
        cands = [s for s in rep["dev_sweep"] if s["auto_acc"] is not None and s["auto_n"] >= min_n]
        best = max(cands, key=lambda s: (s["auto_acc"], s["coverage"])) if cands else None
        rep["dev_best_available"] = best
        rep["holdout_at_dev_best"] = band(test, best["tau"], margin, temp) if best else None
        rep["verdict"] = ("no threshold on dev reaches %.2f accuracy with >=%d items; the language has no reliable "
                          "high-confidence band at this model quality - do not ship an auto-archive rule for it"
                          % (min_acc, min_n))
    else:
        rep["holdout_at_chosen"] = band(test, chosen["tau"], margin, temp)
        h = rep["holdout_at_chosen"]
        ok = h["auto_acc"] is not None and h["auto_acc"] >= min_acc
        rep["verdict"] = ("holdout confirms the dev-chosen threshold (%.2f -> %d items @ %.4f)"
                          % (chosen["tau"], h["auto_n"], h["auto_acc"] or -1) if ok else
                          "dev-chosen threshold does NOT hold on the holdout (%d items @ %s) - threshold unstable"
                          % (h["auto_n"], h["auto_acc"]))
    rep["holds"] = bool(rep.get("holdout_at_chosen") and rep["holdout_at_chosen"]["auto_acc"] is not None
                        and rep["holdout_at_chosen"]["auto_acc"] >= min_acc)
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fit a confidence threshold on one language, judge it on the holdout.")
    ap.add_argument("--dev", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--min-acc", type=float, default=0.90)
    ap.add_argument("--min-n", type=int, default=10)
    ap.add_argument("--margin", type=float, default=None)
    ap.add_argument("--taus", default=None, help="comma separated, default 0.60..0.95")
    ap.add_argument("--no-temp", action="store_true")
    ap.add_argument("--out", default=None)
    ns = ap.parse_args(argv)
    taus = [float(x) for x in ns.taus.split(",")] if ns.taus else None
    rep = run(_load(ns.dev), _load(ns.test), ns.min_acc, ns.min_n, taus, not ns.no_temp, ns.margin)
    if ns.out:
        with open(ns.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in rep.items() if k != "temperature"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
