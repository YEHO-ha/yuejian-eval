"""service_preflight: gate a service scenario config BEFORE it is shipped.

Reads a scenario config (see tools/service_config.py) or inline `--probs name=path` entries and, for each
scenario, runs the declared-rule calibration check (tools/calib_check.evaluate) on its probability dump and
reports the band that the config's own (conf, margin) would accept. Exit code is non-zero if any scenario
fails the gate, so a CI/pipeline step can refuse to ship a scenario whose confidence band does not actually
reach the required accuracy at the required coverage on its own data.

This is the operational form of the calibration work: a threshold must be *fitted and checked*, not assumed.

Usage:
  python -m yuejian_tools.service_preflight --config scenario.json --min-acc 0.90 --min-coverage 0.2 --out pre.json
  python -m yuejian_tools.service_preflight --probs canto=path.jsonl --min-acc 0.60
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lang_calib as lc  # noqa: E402
import calib_check as cc  # noqa: E402

try:
    import service_config as sc_mod  # noqa: E402
except Exception:  # pragma: no cover
    sc_mod = None


def _load_rows(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def evaluate_scenario(name, probs_path, conf=0.9, margin=0.5, min_acc=0.90, min_coverage=0.20, min_n=5, taus=None):
    rows = _load_rows(probs_path)
    rep = cc.evaluate(rows, min_acc=min_acc, min_coverage=min_coverage,
                      taus=taus or cc.DEFAULT_TAUS)
    band = lc.band(rows, conf, margin)
    # gate passes only if the rule ships AND the dump is large enough to certify (min_n)
    gate_ok = bool(rep["ship"]) and rep["n"] >= min_n
    return {
        "scenario": name,
        "probs": probs_path,
        "n": rep["n"],
        "gate_ok": gate_ok,
        "verdict": rep["verdict"],
        "chosen": rep.get("chosen"),
        "configured": {"conf": conf, "margin": margin,
                       "coverage": band["coverage"], "auto_acc": band["auto_acc"],
                       "auto_n": band["auto_n"]},
        "acc": rep["acc"], "aurc": rep["aurc"],
    }


def _scenarios_from_config(path):
    if sc_mod is None:
        raise RuntimeError("service_config module not importable")
    scens = sc_mod.load(path)
    return [(name, s["probs"], s["conf"], s.get("margin", 0.5)) for name, s in scens.items()]


def run(scenarios, min_acc=0.90, min_coverage=0.20, min_n=5, taus=None):
    out = {}
    for name, probs, conf, margin in scenarios:
        out[name] = evaluate_scenario(name, probs, conf, margin, min_acc, min_coverage, min_n, taus)
    # fail-closed: an empty config must NOT pass vacuously
    passed = bool(out) and all(v["gate_ok"] for v in out.values())
    rep = {"rule": {"min_acc": min_acc, "min_coverage": min_coverage},
           "all_pass": passed, "scenarios": out}
    if not out:
        rep["note"] = "no scenarios: fail-closed (nothing to certify is not a pass)"
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description="Preflight-gate a service scenario config against calibration rules.")
    ap.add_argument("--config", help="scenario config JSON (tools/service_config.py schema)")
    ap.add_argument("--probs", action="append", default=[], help="name=path (repeatable), alternative to --config")
    ap.add_argument("--conf", type=float, default=0.9)
    ap.add_argument("--margin", type=float, default=0.5)
    ap.add_argument("--min-acc", type=float, default=0.90)
    ap.add_argument("--min-coverage", type=float, default=0.20)
    ap.add_argument("--min-n", type=int, default=5)
    ap.add_argument("--allow-fail", action="store_true", help="exit 0 even if a scenario fails its gate")
    ap.add_argument("--out", default=None)
    ns = ap.parse_args(argv)

    if ns.config:
        scenarios = _scenarios_from_config(ns.config)
    elif ns.probs:
        scenarios = []
        for spec in ns.probs:
            if "=" not in spec:
                raise SystemExit("--probs must be name=path, got %r" % spec)
            name, path = spec.split("=", 1)
            scenarios.append((name, path, ns.conf, ns.margin))
    else:
        raise SystemExit("need --config or --probs")

    rep = run(scenarios, ns.min_acc, ns.min_coverage, ns.min_n)
    if ns.out:
        with open(ns.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    for name, v in rep["scenarios"].items():
        print("%s %s | %s | configured @conf=%.2f: cov=%s acc=%s" % (
            "PASS" if v["gate_ok"] else "FAIL", name, v["verdict"],
            v["configured"]["conf"], v["configured"]["coverage"], v["configured"]["auto_acc"]))
    print("PREFLIGHT %s" % ("ALL PASS" if rep["all_pass"] else "HAS FAILURES"))
    return 0 if (rep["all_pass"] or ns.allow_fail) else 1


if __name__ == "__main__":
    raise SystemExit(main())
