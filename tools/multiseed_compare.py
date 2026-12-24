#!/usr/bin/env python3
"""Multi-model / multi-seed comparison with paired significance + MDE.

Takes two or more probability dumps (`{id, order, probs, gold?}`) over the SAME items and reports,
per model, accuracy / macro-F1 / per-class recall / auto-archive point (via `compare_models`), and
for every pair an exact two-sided McNemar test and the **minimum detectable effect (MDE)** at that n
and discordance rate (via `paired_test` + `power`). Pairs whose |Δ| ≤ MDE (or p ≥ .05) are labelled
**inconclusive** — this prevents reading seed noise as a real ranking (see r267: 3 g25 seeds on
v6_canto spanned 4.07pp yet all pairwise diffs were below MDE at n=123).

Usage:
  python tools/multiseed_compare.py --model s17=a.jsonl --model s29=b.jsonl --model s43=c.jsonl \
      [--mode argmax|binary] [--conf 0.9 --margin 0.5] [--out cmp.json]
"""
import argparse
import itertools
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _ROOT)
sys.path.insert(0, _HERE)

import compare_models as cm  # noqa: E402
import paired_test as pt  # noqa: E402
import power  # noqa: E402


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def _by_id(rows):
    return {str(r.get("id")): r for r in rows}


def run(specs, mode="argmax", conf=0.9, margin=0.5, boot=5000, seed=7):
    """specs: ordered dict name -> path. Returns {models, pairs, note}."""
    names = list(specs)
    rows = {n: _load(specs[n]) for n in names}
    models = {}
    for n in names:
        models[n] = cm.score(rows[n], mode=mode, priors=None, tau=1.0,
                             conf=conf, margin=margin, temp=1.0)
    byid = {n: _by_id(rows[n]) for n in names}
    pairs = {}
    for a, b in itertools.combinations(names, 2):
        c = pt.compare(byid[a], byid[b], boot=boot, seed=seed, name_a=a, name_b=b)
        n = c.get("n", 0)
        mc = c.get("mcnemar", {})
        pid = (mc.get("b", 0) + mc.get("c", 0)) / n if n else 0.0
        mde = power.mde(n, pid) if n else None
        diff = c.get("diff")
        detectable = (diff is not None and mde is not None and abs(diff) > mde and mc.get("p", 1.0) < 0.05)
        pairs["%s_vs_%s" % (a, b)] = {
            "n": n,
            "acc": c.get("acc"),
            "diff_pp": round(diff * 100, 2) if diff is not None else None,
            "mcnemar": mc,
            "pi_d": round(pid, 4),
            "MDE_pp": round(mde * 100, 2) if mde is not None else None,
            "conclusion": ("effect detectable (|diff|>MDE & p<.05)" if detectable
                           else "inconclusive: |diff|<=MDE or p>=.05 (cannot rank at this n)"),
        }
    return {"n_models": len(names), "models": models, "pairs": pairs,
            "note": "MDE = minimum detectable effect (80% power) at that n and discordance; "
                    "|diff|<=MDE (or p>=.05) is inconclusive, not 'no difference'."}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", action="append", required=True, help="name=path.jsonl (repeatable, >=2)")
    ap.add_argument("--mode", default="argmax", choices=["argmax", "binary"])
    ap.add_argument("--conf", type=float, default=0.9)
    ap.add_argument("--margin", type=float, default=0.5)
    ap.add_argument("--boot", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    specs = {}
    for spec in a.model:
        if "=" not in spec:
            ap.error("--model must be name=path")
        name, path = spec.split("=", 1)
        specs[name] = path
    if len(specs) < 2:
        ap.error("need at least two --model")
    res = run(specs, a.mode, a.conf, a.margin, a.boot, a.seed)
    txt = json.dumps(res, ensure_ascii=False, indent=2)
    print(txt)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
