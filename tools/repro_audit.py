"""repro_audit: prove a set of documented metrics is reproducible from raw prediction dumps.

Given prediction files ({id, probs, order?, gold}) and a spec of *documented* metrics, recompute the metrics
independently (accuracy, ECE(10), AURC, 5-fold temperature-CV, and — under a declared rule — ship/chosen) and
compare field-by-field, with explicit tolerances. Emits a pass/fail report. This turns "every result must be
traceable and reproducible" into a reusable capability rather than a one-off script.

Spec JSON:
{
  "rule": {"min_acc": 0.90, "min_coverage": 0.20},          # optional; enables ship/chosen checks
  "bins": 10, "folds": 5, "seed": 7,                        # optional (defaults 10/5/7)
  "items": [
    {"name": "s17", "preds": "preds_s17.jsonl",
     "expect": {"acc": 0.7642, "ece10": 0.1017, "aurc": 0.1153, "median_T": 1.2, "ship": true,
                "chosen_tau": 0.92, "chosen_coverage": 0.374}}
  ]
}

Usage:
  python -m yuejian_tools.repro_audit --spec spec.json [--tol 2e-4] [--out report.json] [--allow-mismatch]
Exit: 0 iff every documented field reproduces within tolerance (unless --allow-mismatch).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lang_calib as lc  # noqa: E402
import calib_check as cck  # noqa: E402


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def compute(rows, rule=None, bins=10, folds=5, seed=7):
    rc = lc.risk_coverage(rows)
    cv = lc.temperature_cv(rows, folds=folds, seed=seed, bins=bins)
    out = {
        "n": len(rows),
        "acc": round(lc.accuracy(rows), 4),
        "ece10": round(lc.ece(rows, bins=bins), 4),
        "aurc": round(rc["aurc"], 4),
        "median_T": cv["median_T"],
        "ece_after": round(cv["ece_after"], 4),
        "aurc_after": round(cv["aurc_after"], 4),
    }
    if rule:
        ev = cck.evaluate(rows, min_acc=rule["min_acc"], min_coverage=rule["min_coverage"],
                          folds=folds, bins=bins)
        ch = ev.get("chosen") or {}
        out["ship"] = bool(ev["ship"])
        out["chosen_tau"] = ch.get("tau")
        out["chosen_coverage"] = round(ch["coverage"], 4) if ch.get("coverage") is not None else None
    return out


def _cmp(want, got, tol):
    if want is None and got is None:
        return True, 0.0
    if isinstance(want, bool) or isinstance(got, bool):
        return (want == got), (0.0 if want == got else 1.0)
    if want is None or got is None:
        return False, None
    d = abs(float(want) - float(got))
    return d <= tol, d


def run(spec, base_dir=".", tol=2e-4):
    rule = spec.get("rule")
    bins = spec.get("bins", 10)
    folds = spec.get("folds", 5)
    seed = spec.get("seed", 7)
    items = []
    diffs = []
    for it in spec["items"]:
        path = it["preds"]
        if not os.path.isabs(path):
            path = os.path.join(base_dir, path)
        got = compute(_load(path), rule=rule, bins=bins, folds=folds, seed=seed)
        want = it.get("expect", {})
        item_diffs = []
        for k, wv in want.items():
            ok, d = _cmp(wv, got.get(k), tol)
            if not ok:
                item_diffs.append({"field": k, "expected": wv, "got": got.get(k), "abs_diff": d})
                diffs.append({"name": it["name"], "field": k, "expected": wv, "got": got.get(k)})
        items.append({"name": it["name"], "n": got["n"], "computed": got,
                      "fields_checked": len(want), "ok": len(item_diffs) == 0, "diffs": item_diffs})
    return {"spec_items": len(items), "tolerance": tol, "all_match": len(diffs) == 0,
            "n_diffs": len(diffs), "diffs": diffs, "items": items}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Verify documented metrics reproduce from raw prediction dumps.")
    ap.add_argument("--spec", required=True, help="spec JSON (see module docstring)")
    ap.add_argument("--tol", type=float, default=2e-4)
    ap.add_argument("--out", default=None)
    ap.add_argument("--allow-mismatch", action="store_true", help="exit 0 even if mismatches exist")
    ns = ap.parse_args(argv)
    spec = json.load(open(ns.spec, encoding="utf-8-sig"))
    rep = run(spec, base_dir=os.path.dirname(os.path.abspath(ns.spec)), tol=ns.tol)
    if ns.out:
        with open(ns.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"all_match": rep["all_match"], "n_diffs": rep["n_diffs"],
                      "items": [{"name": x["name"], "ok": x["ok"]} for x in rep["items"]]}, ensure_ascii=False))
    if rep["all_match"] or ns.allow_mismatch:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
