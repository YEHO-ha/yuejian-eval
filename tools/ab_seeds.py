"""Arm x seed A/B comparison: is a change real, or is it seed noise?

`multiseed_compare` compares *models* on one run each. But when a small training harness has a
large seed-to-seed spread (e.g. the V9 relation head spanned 6.07pp across 3 seeds at 376 steps),
a single-run ranking is meaningless. This tool takes **several runs per arm** and answers:

  * per arm: accuracy per run, mean, sample sd, and the min detectable delta at k runs (3*sd/sqrt(k));
  * per pair: per-run discordant counts (b = A right & B wrong, c = the reverse) and exact McNemar p;
  * pooled b/c with an indicative pooled p (rows repeat across runs, so it is a summary, not a test);
  * a verdict: ``significant`` (same direction in every run and every run p<0.05),
    ``inconclusive`` (|mean delta| <= MDE), or ``directional_only`` (consistent sign, not significant).

Inputs are dumps, one per run, either
  * decisions: ``{"id": ..., "gold": ..., "pred": ...}``  (id may also be ``uid``), or
  * probabilities: ``{"id": ..., "gold": ..., "order": [...], "probs": [...]}`` (argmax is used).
Items are aligned across every run of both arms (equal coverage); ``coverage`` reports the count kept.

Usage:
  python tools/ab_seeds.py --arm A=a1.jsonl,a2.jsonl,a3.jsonl --arm B=b1.jsonl,b2.jsonl,b3.jsonl \\
      [--json-out ab.json] [--md-out ab.md]
"""
import argparse
import json
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import paired_test as pt  # noqa: E402


# ---------------------------------------------------------------- loading
def load_dump(path):
    """-> {id: (gold, pred)}. Accepts decision or probability dumps."""
    out = {}
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line)
            rid = r.get("id", r.get("uid"))
            if rid is None:
                continue
            rid = str(rid)
            gold = r.get("gold", r.get("label"))
            if gold is None:
                continue
            if "pred" in r or "decision" in r:
                pred = r.get("pred", r.get("decision"))
            elif r.get("order") and r.get("probs"):
                pred = pt.pred(r)
            else:
                continue
            out[rid] = (str(gold), str(pred))
    return out


def parse_arm(spec):
    if "=" not in spec:
        raise ValueError("arm spec must be NAME=file1,file2,... : %r" % spec)
    name, files = spec.split("=", 1)
    return name.strip(), [f for f in (p.strip() for p in files.split(",")) if f]


# ---------------------------------------------------------------- stats
def accuracy(dump):
    if not dump:
        return None
    return sum(1 for g, p in dump.values() if g == p) / len(dump)


def _ms(values):
    n = len(values)
    if n == 0:
        return None, None
    m = sum(values) / n
    if n == 1:
        return round(m, 4), None
    sd = (sum((v - m) ** 2 for v in values) / (n - 1)) ** 0.5
    return round(m, 4), round(sd, 4)


def summarize_arm(runs):
    """runs: list of {id: (gold, pred)} -> dict with per-run accuracy, mean, sd, MDE."""
    accs = [accuracy(r) for r in runs]
    accs = [a for a in accs if a is not None]
    mean, sd = _ms(accs)
    mde = None
    if sd is not None and len(accs) >= 2:
        mde = round(100 * 3 * sd / math.sqrt(len(accs)), 2)
    return {"runs": len(runs), "acc": [round(a, 4) for a in accs], "mean": mean, "sd": sd,
            "range_pp": round(100 * (max(accs) - min(accs)), 2) if accs else None,
            "mde_pp": mde}


def align_runs(runs_a, runs_b):
    """Keep only ids present in every run of both arms (equal coverage across all runs)."""
    common = None
    for r in list(runs_a) + list(runs_b):
        common = set(r) if common is None else (common & set(r))
    return sorted(common or [])


def compare(runs_a, runs_b, ids_a, ids_b):
    ids = [i for i in ids_a if i in set(ids_b)]
    if not ids:
        return {"error": "no shared ids", "n": 0}
    ids.sort()
    per_run = []
    B = C = 0
    for ra, rb in zip(runs_a, runs_b):
        ca = [ra[i][0] == ra[i][1] for i in ids]
        cb = [rb[i][0] == rb[i][1] for i in ids]
        m = pt.mcnemar(ca, cb)
        acc_a = sum(ca) / len(ids)
        acc_b = sum(cb) / len(ids)
        B += m["b"]
        C += m["c"]
        per_run.append({"acc_a": round(acc_a, 4), "acc_b": round(acc_b, 4),
                        "delta_pp": round(100 * (acc_b - acc_a), 2),
                        "b": m["b"], "c": m["c"], "p": m["p"]})
    deltas = [r["delta_pp"] for r in per_run]
    mean_d, sd_d = _ms(deltas)
    pooled_p = _pooled_p(B, C)
    same_sign = all(d < 0 for d in deltas) or all(d > 0 for d in deltas)
    all_sig = all(r["p"] < 0.05 for r in per_run)
    mde = None
    if sd_d is not None and len(deltas) >= 2:
        mde = round(3 * sd_d / math.sqrt(len(deltas)), 2)
    if same_sign and all_sig and mean_d:
        verdict = "significant"
    elif mde is not None and abs(mean_d) <= mde:
        verdict = "inconclusive"
    elif same_sign:
        verdict = "directional_only"
    else:
        verdict = "inconsistent"
    return {"n": len(ids), "per_run": per_run, "mean_delta_pp": mean_d, "sd_delta_pp": sd_d,
            "mde_pp": mde, "pooled_b": B, "pooled_c": C, "pooled_p": pooled_p,
            "same_direction_all_runs": same_sign, "all_runs_significant": all_sig,
            "verdict": verdict}


def _pooled_p(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return round(min(1.0, 2 * sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)), 8)


# ---------------------------------------------------------------- render
def render_md(result):
    lines = ["# Arm x seed A/B report", ""]
    lines.append("Aligned items: **%d** (equal coverage across every run of both arms)." % result.get("n", 0))
    lines.append("")
    lines.append("| arm | runs | acc per run | mean | sd | range | MDE (3*SE) |")
    lines.append("|---|---|---|---|---|---|---|")
    for name, s in result["arms"].items():
        lines.append("| %s | %d | %s | %s | %s | %spp | %s |" % (
            name, s["runs"], ", ".join("%.4f" % a for a in s["acc"]),
            s["mean"], s["sd"], s["range_pp"],
            ("%spp" % s["mde_pp"]) if s["mde_pp"] is not None else "-"))
    lines.append("")
    for pair, c in result["pairs"].items():
        lines.append("## %s" % pair)
        if c.get("error"):
            lines.append("no shared items"); continue
        lines.append("| run | acc A | acc B | delta | b | c | McNemar p |")
        lines.append("|---|---|---|---|---|---|---|")
        for i, r in enumerate(c["per_run"], 1):
            lines.append("| %d | %.4f | %.4f | %+.2fpp | %d | %d | %s |" % (
                i, r["acc_a"], r["acc_b"], r["delta_pp"], r["b"], r["c"], r["p"]))
        lines.append("")
        lines.append("mean delta **%+.2fpp** (sd %.2f), MDE %s, pooled b=%d/c=%d p=%s → **%s**" % (
            c["mean_delta_pp"], c["sd_delta_pp"] or 0.0,
            ("%spp" % c["mde_pp"]) if c["mde_pp"] is not None else "-",
            c["pooled_b"], c["pooled_c"], c["pooled_p"], c["verdict"]))
        lines.append("")
    return "\n".join(lines)


def run(specs):
    arms = {}
    for name, files in specs:
        runs = [f if isinstance(f, dict) else load_dump(f) for f in files]
        arms[name] = runs
    names = list(arms)
    all_runs = [r for n in names for r in arms[n]]
    ids = align_runs(all_runs, [])
    idset = set(ids)
    arms_sub = {n: [{i: r[i] for i in ids} for r in arms[n]] for n in names}
    result = {"arms": {}, "pairs": {}, "n": len(ids), "note":
              "arm stats and every pair use the SAME aligned items (equal coverage across every run); "
              "pooled p is indicative only (items repeat across runs); the verdict uses per-run McNemar + MDE"}
    for name in names:
        result["arms"][name] = summarize_arm(arms_sub[name])
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            result["pairs"]["%s vs %s" % (a, b)] = compare(arms_sub[a], arms_sub[b], ids, ids)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description="Arm x seed A/B comparison with paired McNemar + MDE")
    ap.add_argument("--arm", action="append", required=True,
                    help="NAME=file1,file2,... (one dump per run/seed)")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ns = ap.parse_args(argv)
    specs = [parse_arm(s) for s in ns.arm]
    result = run(specs)
    md = render_md(result)
    if ns.json_out:
        with open(ns.json_out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=1)
    if ns.md_out:
        with open(ns.md_out, "w", encoding="utf-8") as fh:
            fh.write(md)
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
