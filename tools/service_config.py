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


def load(path):
    with open(path, encoding="utf-8") as fh:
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
        if not (0 < conf <= 1) or not (0 <= margin <= 1):
            raise ValueError("scenario %r: conf/margin out of range" % name)
        out[name] = {"probs": probs if os.path.isabs(probs) else os.path.join(base, probs),
                     "mode": mode, "conf": conf, "margin": margin,
                     "priors": priors, "tau": float(sc.get("tau", 0.0)),
                     "temp": float(sc.get("temp", 1.0)),
                     "title": sc.get("title") or name}
    return out
