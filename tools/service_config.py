"""Scenario config for the service pipeline (stdlib JSON, no YAML dependency).

schema:
{
  "scenarios": {
    "A_tristate_zh": {"probs": "...jsonl", "mode": "argmax", "conf": 0.9, "margin": 0.5,
                      "priors": [0.302, 0.302, 0.395], "tau": 0.0, "title": "中文三态(g25)"},
    "B_binary_zh":   {"probs": "...jsonl", "mode": "binary", ...}
  }
}
Relative `probs` paths resolve against the config file's directory.
"""
import json
import os

MODES = ("argmax", "binary")
LABELS = ("supports", "refutes", "insufficient")

# Domains where a temperature fitted on a calibration set may be REUSED on unseen same-domain data (L18: the
# English RAGTruth-derived splits: ECE .074 -> .049 on a never-used test set, NLL -4.1%, ranking unchanged).
# Two hard limits, both measured:
#   - it is per MODEL ARTEFACT, not per domain: three retrainings of one recipe fitted T* = 1.10 / 0.80 / 0.70 and
#     forcing the fixed 0.70 cost up to 24% worse NLL (L19), so `fitted_on` must identify the artefact + calib set;
#   - it is NOT cross-language: Cantonese fitted T* = 1.35 and the Chinese thresholds do not carry (coverage
#     35% -> 4.4%), so non-en domains must use policy 'refit_required'.
FIXED_DOMAIN_OK = ("en",)
CALIB_POLICIES = ("fixed", "refit_required")


def _validate_calib(name, calib, temp):
    """Validate the optional per-scenario `calib` block; return (temp, normalised block)."""
    if not isinstance(calib, dict):
        raise ValueError("scenario %r: 'calib' must be an object" % name)
    policy = str(calib.get("policy", "fixed"))
    if policy not in CALIB_POLICIES:
        raise ValueError("scenario %r: calib.policy must be one of %s" % (name, CALIB_POLICIES))
    domain = str(calib.get("domain", "en")).lower()
    fitted_on = calib.get("fitted_on")
    if policy == "fixed":
        if domain not in FIXED_DOMAIN_OK:
            raise ValueError(
                "scenario %r: calib.policy 'fixed' is only allowed for domains %s where transfer was verified "
                "(got %r); use policy 'refit_required' and fit T on target-domain data" % (name, FIXED_DOMAIN_OK, domain))
        if not fitted_on:
            raise ValueError("scenario %r: calib.policy 'fixed' needs 'fitted_on' (provenance of the temperature)"
                             % name)
    if calib.get("temp") is not None:
        temp = float(calib["temp"])
    if not (0.05 <= temp <= 5.0):
        raise ValueError("scenario %r: calib.temp must be in [0.05, 5.0]" % name)
    return temp, {"policy": policy, "domain": domain, "fitted_on": fitted_on,
                  "temp": temp, "notes": calib.get("notes")}


def _validate_autocalib(name, block):
    """Validate an optional per-scenario `autocalib` block (verified robust knob:
    press over-predicted insufficient + guarded boost of an under-predicted target)."""
    if not isinstance(block, dict):
        raise ValueError("scenario %r: 'autocalib' must be an object" % name)
    target = str(block.get("target", "supports"))
    if target not in LABELS:
        raise ValueError("scenario %r: autocalib.target must be one of %s" % (name, LABELS))
    trigger = float(block.get("trigger", 0.28))
    weight = float(block.get("weight", 2.5))
    ratio = float(block.get("ratio", 0.6))
    down_ins = float(block.get("down_insufficient", 1.0))
    if not (0.0 < trigger <= 1.0):
        raise ValueError("scenario %r: autocalib.trigger must be in (0,1]" % name)
    if not (1.0 <= weight <= 10.0):
        raise ValueError("scenario %r: autocalib.weight must be in [1,10]" % name)
    if not (0.0 <= ratio <= 1.0):
        raise ValueError("scenario %r: autocalib.ratio must be in [0,1]" % name)
    if not (0.0 < down_ins <= 1.0):
        raise ValueError("scenario %r: autocalib.down_insufficient must be in (0,1]" % name)
    # Language provenance (optional): the per-class bias/prior knob is LANGUAGE-SPECIFIC --
    # a bias fitted on one language can DEGRADE another by ~2pp (r630 temperature and r639 bias both
    # fail to transfer). Recording `lang` lets load() refuse a scenario that reuses a knob fitted on a
    # different language, extending the same refit-required discipline as calib.policy.
    alang = block.get("lang")
    if alang is not None and not (isinstance(alang, str) and alang.strip()):
        raise ValueError("scenario %r: autocalib.lang must be a non-empty string when provided" % name)
    return {"target": target, "trigger": trigger, "weight": weight,
            "ratio": ratio, "down_insufficient": down_ins, "lang": alang}


def load(path):
    with open(path, encoding="utf-8-sig") as fh:
        cfg = json.load(fh)
    base = os.path.dirname(os.path.abspath(path))
    scenarios = cfg.get("scenarios")
    if not isinstance(scenarios, dict) or not scenarios:
        raise ValueError("config needs a non-empty 'scenarios' object")
    out = {}
    for name, sc in scenarios.items():
        if not isinstance(sc, dict):
            raise ValueError("scenario %r must be an object" % name)
        mode = sc.get("mode", "argmax")
        if mode not in MODES:
            raise ValueError("scenario %r: mode must be one of %s" % (name, MODES))
        probs = sc.get("probs")
        if not probs:
            raise ValueError("scenario %r: missing 'probs'" % name)
        priors = sc.get("priors")
        if priors is not None:
            if len(priors) != 3 or any(float(p) <= 0 for p in priors):
                raise ValueError("scenario %r: priors must be three positive numbers" % name)
            priors = dict(zip(LABELS, [float(p) for p in priors]))
        conf = float(sc.get("conf", 0.9)); margin = float(sc.get("margin", 0.5))
        temp = float(sc.get("temp", 1.0))
        if not (0 < conf <= 1) or not (0 <= margin <= 1):
            raise ValueError("scenario %r: conf/margin out of range" % name)
        if not (0.05 <= temp <= 5.0):
            raise ValueError("scenario %r: temp must be in [0.05, 5.0]" % name)
        platt = sc.get("platt")
        if platt is not None:
            if (not isinstance(platt, (list, tuple)) or len(platt) != 2
                    or not all(isinstance(v, (int, float)) for v in platt)):
                raise ValueError("scenario %r: 'platt' must be [a, b] (two numbers)" % name)
            if float(platt[0]) <= 0:
                raise ValueError("scenario %r: 'platt' slope a must be > 0 (it must stay monotone in the score)" % name)
            platt = [float(platt[0]), float(platt[1])]
        calib_out = None
        if sc.get("calib") is not None:
            temp, calib_out = _validate_calib(name, sc["calib"], temp)
        ac_out = None
        if sc.get("autocalib") is not None:
            ac_out = _validate_autocalib(name, sc["autocalib"])
        # Scenario language (optional) guards against cross-language reuse of a fitted autocalib knob.
        sl = sc.get("lang")
        if sl is not None and not (isinstance(sl, str) and sl.strip()):
            raise ValueError("scenario %r: 'lang' must be a non-empty string when provided" % name)
        if ac_out is not None and ac_out.get("lang") and sl and ac_out["lang"] != sl:
            raise ValueError(
                "scenario %r: autocalib.lang=%r != scenario lang=%r -- a per-class bias fitted on one "
                "language must not be reused on another (cross-language bias transfer degrades ~2pp, r639); "
                "refit on the target language or leave lang unset" % (name, ac_out["lang"], sl))
        out[name] = {"probs": probs if os.path.isabs(probs) else os.path.join(base, probs),
                     "mode": mode, "conf": conf, "margin": margin,
                     "priors": priors, "tau": float(sc.get("tau", 0.0)),
                     "temp": temp,
                     "data": (sc["data"] if os.path.isabs(sc["data"]) else os.path.join(base, sc["data"])) if sc.get("data") else None,
                     "conflict_queue": bool(sc.get("conflict_queue")),
                     "platt": platt,
                     "calib": calib_out,
                     "autocalib": ac_out,
                     "lang": sl,
                     "title": sc.get("title") or name}
    return out


def main(argv=None):
    import argparse, json, sys
    ap = argparse.ArgumentParser(description="Validate a service pipeline scenario config and print resolved paths.")
    ap.add_argument("config")
    ap.add_argument("--check-paths", action="store_true", help="also require each probs file to exist")
    a = ap.parse_args(argv)
    got = load(a.config)
    if a.check_paths:
        missing = [v["probs"] for v in got.values() if not os.path.exists(v["probs"])]
        if missing:
            ap.error("missing probs files: " + ", ".join(missing))
    print(json.dumps(got, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
