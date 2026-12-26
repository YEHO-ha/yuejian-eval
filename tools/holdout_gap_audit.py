"""Holdout-gap audit: flag likely leakage / distribution-shift in reported metrics by comparing
each model's IN-DOMAIN metric against its HELD-OUT (lock / out-of-domain) metric on the same key.

This turns the r555/r556 research lesson into a reusable workbench step: a model that scores
.99 in-domain but .14 on a zero-overlap held-out set is not "great", it is over-fit/leaky, and its
in-domain number must not be reported as real capability. The tool only reports gaps and flags;
it makes NO truth claim and does not know which run is "correct".

A model is flagged `leakage_suspect` when the drop is BOTH large in absolute terms and large in
relative terms (defaults: abs_gap >= 0.10 AND rel_gap >= 0.15). Requiring both avoids flagging a
tiny high-base fluctuation (e.g. .99 -> .96 is abs .03) or a low-base wiggle.

Input JSON (either a bare list or {"models": [...]}); each model:
  {"name": "zh_l1_zh_fix2", "dev": {"char_F1": 0.7776}, "holdout": {"char_F1": 0.7132}}
`--metric` selects the key looked up inside `dev` and `holdout` (default `char_F1`).

Per-model output: dev, holdout, abs_gap (dev-holdout), rel_gap ((dev-holdout)/dev if dev>0 else null),
status in {ok, leakage_suspect, missing_metric}. Summary: n_ok / n_suspect / n_missing / flagged.
Exit code: 0 if no suspect model, 2 if the input file is missing, 1 if any model is leakage_suspect.
"""
import argparse
import json
import sys


def _load(path):
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    if isinstance(data, dict):
        return data.get("models") or []
    if isinstance(data, list):
        return data
    return []


def audit(models, metric="char_F1", abs_gap=0.10, rel_gap=0.15):
    rows = []
    flagged = []
    n_ok = n_suspect = n_missing = 0
    for m in models:
        name = m.get("name")
        dev = m.get("dev") or {}
        hold = m.get("holdout") or {}
        dv = dev.get(metric)
        hv = hold.get(metric)
        if dv is None or hv is None:
            n_missing += 1
            rows.append({"name": name, "dev": dv, "holdout": hv, "abs_gap": None,
                         "rel_gap": None, "status": "missing_metric"})
            continue
        dv = float(dv)
        hv = float(hv)
        a = round(dv - hv, 4)
        r = round((dv - hv) / dv, 4) if dv > 0 else None
        if r is None:
            suspect = a >= abs_gap
        else:
            suspect = (a >= abs_gap) and (r >= rel_gap)
        status = "leakage_suspect" if suspect else "ok"
        if suspect:
            n_suspect += 1
            flagged.append(name)
        else:
            n_ok += 1
        rows.append({"name": name, "dev": dv, "holdout": hv, "abs_gap": a,
                     "rel_gap": r, "status": status})
    return {
        "metric": metric,
        "thresholds": {"abs_gap": abs_gap, "rel_gap": rel_gap},
        "n_ok": n_ok,
        "n_suspect": n_suspect,
        "n_missing": n_missing,
        "flagged": flagged,
        "models": rows,
        "blocked": n_suspect > 0,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Flag likely leakage by comparing in-domain vs held-out metrics.")
    ap.add_argument("--input", required=True, help="JSON file: bare list or {\"models\":[...]}")
    ap.add_argument("--metric", default="char_F1", help="metric key looked up in each dev/holdout dict")
    ap.add_argument("--abs-gap", type=float, default=0.10, help="absolute drop threshold (default 0.10)")
    ap.add_argument("--rel-gap", type=float, default=0.15, help="relative drop threshold (default 0.15)")
    ap.add_argument("--out", help="write the JSON report here")
    a = ap.parse_args(argv)
    try:
        models = _load(a.input)
    except FileNotFoundError:
        print("ERROR: input file not found: %s" % a.input, file=sys.stderr)
        return 2
    except ValueError as e:
        print("ERROR: invalid JSON in %s: %s" % (a.input, e), file=sys.stderr)
        return 2
    report = audit(models, a.metric, a.abs_gap, a.rel_gap)
    report["input"] = a.input
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("metric", "thresholds", "n_ok", "n_suspect",
                                             "n_missing", "flagged", "blocked")},
                     ensure_ascii=False, indent=2))
    return 1 if report["blocked"] else 0


if __name__ == "__main__":
    sys.exit(main())
