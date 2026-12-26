#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""seed_stability — a ship-gate for multi-seed training claims.

The r497->r498 lesson: a single-seed training A/B showed +7.2pp, but 3 seeds gave
+0.6 / -2.9 / -0.8pp (mean -1.0pp, unstable) — the "win" was seed/sampling noise. Single-seed
training variance (sd ~.07-.08) can dwarf the effect. This tool turns the "3-seed mean±sd, all
same sign" rule into a checkable gate, so such results are caught before they reach a report.

Input JSON, either:
  {"metrics": [{"name": "dilution_delta_F1", "seeds": [0.0064, -0.0288, -0.0078]}, ...]}
  or  {"dilution_delta_F1": [0.0064, -0.0288, -0.0078], ...}

For each metric it reports n, mean, sample sd, min/max, bootstrap 95% CI of the mean, whether all
seeds are on one side of 0, and a verdict:
  stable_positive / stable_negative  (n >= min_seeds and all same sign and CI excludes 0)
  unstable                          (seeds disagree in sign, or CI straddles 0)
  insufficient_seeds                (n < min_seeds)

Exit code: 0 only if EVERY metric is stable (CI excludes 0 with consistent sign and enough seeds);
1 otherwise — usable as a CI gate.

CLI:
  python -m yuejian_tools.seed_stability --in results.json [--min-seeds 3] [--boot 2000] [--seed 17]
"""
import argparse
import json
import random
import statistics
import sys


def _entries(obj):
    if isinstance(obj, dict) and "metrics" in obj:
        return [(m["name"], [float(x) for x in m["seeds"]]) for m in obj["metrics"]]
    if isinstance(obj, dict):
        return [(k, [float(x) for x in v]) for k, v in obj.items()]
    if isinstance(obj, list):
        return [(m.get("name", "metric%d" % i), [float(x) for x in m["seeds"]]) for i, m in enumerate(obj)]
    raise ValueError("input must be a dict of name->[seeds], {'metrics':[...]}, or a list")


def _boot_ci(xs, boot, rng):
    if len(xs) < 2:
        return (xs[0], xs[0]) if xs else (0.0, 0.0)
    means = []
    n = len(xs)
    for _ in range(boot):
        means.append(sum(xs[rng.randrange(n)] for _ in range(n)) / n)
    means.sort()
    lo = means[int(0.025 * (boot - 1))]
    hi = means[int(0.975 * (boot - 1))]
    return (round(lo, 4), round(hi, 4))


def check(seeds, min_seeds=3, boot=2000, seed=17):
    xs = [float(x) for x in seeds]
    n = len(xs)
    rec = {"n": n, "seeds": xs}
    if n == 0:
        rec.update({"mean": None, "sd": None, "verdict": "insufficient_seeds"})
        return rec
    mean = statistics.mean(xs)
    sd = statistics.pstdev(xs) if n >= 2 else 0.0
    rec.update({"mean": round(mean, 4), "sd": round(sd, 4),
                "min": round(min(xs), 4), "max": round(max(xs), 4)})
    all_pos = all(x > 0 for x in xs)
    all_neg = all(x < 0 for x in xs)
    rec["all_positive"] = all_pos
    rec["all_negative"] = all_neg
    lo, hi = _boot_ci(xs, boot, random.Random(seed))
    rec["ci95"] = [lo, hi]
    if n < min_seeds:
        verdict = "insufficient_seeds"
    elif (all_pos and lo > 0) or (all_neg and hi < 0):
        verdict = "stable_positive" if all_pos else "stable_negative"
    else:
        verdict = "unstable"
    rec["verdict"] = verdict
    return rec


def audit(obj, min_seeds=3, boot=2000, seed=17):
    out = {}
    for name, seeds in _entries(obj):
        out[name] = check(seeds, min_seeds, boot, seed)
    shippable = all(v["verdict"] in ("stable_positive", "stable_negative") for v in out.values())
    return {"metrics": out,
            "summary": {"n_metrics": len(out),
                        "all_shippable": shippable,
                        "unstable_or_thin": [k for k, v in out.items()
                                             if v["verdict"] not in ("stable_positive", "stable_negative")]},
            "note": "stable => >=min_seeds seeds, all same sign, bootstrap 95% CI of mean excludes 0; else do not ship the claim"}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="seed_stability", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", required=True, dest="inp")
    ap.add_argument("--min-seeds", type=int, default=3)
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=17)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    obj = json.loads(open(a.inp, encoding="utf-8-sig").read())
    rep = audit(obj, a.min_seeds, a.boot, a.seed)
    text = json.dumps(rep, ensure_ascii=False, indent=2)
    if a.out:
        open(a.out, "w", encoding="utf-8", newline="\n").write(text + "\n")
    print(text)
    return 0 if rep["summary"]["all_shippable"] else 1


if __name__ == "__main__":
    sys.exit(main())
