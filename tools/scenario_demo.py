"""End-to-end scenario routing demo: tristate vs binary vs truncated evidence.

Runs entirely offline on toy predictions (no torch). Shows how the three tools
(compose / quality_route / prior_adjust) combine into one routing policy.

    python tools/scenario_demo.py
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

try:  # installed package: yuejian_tools.scenario_demo
    from .prior_adjust import adjust_one, metrics as pa_metrics  # noqa: E402
    from .quality_route import route_by_length  # noqa: E402
except ImportError:  # source checkout / direct script run
    from tools.prior_adjust import adjust_one, metrics as pa_metrics  # noqa: E402
    from tools.quality_route import route_by_length  # noqa: E402

ORDER = ["supports", "refutes", "insufficient"]
SAMPLES = [
    {"id": "s1", "gold": "supports", "probs": [0.55, 0.15, 0.30], "len": 120},
    {"id": "s2", "gold": "refutes", "probs": [0.10, 0.45, 0.45], "len": 25},
    {"id": "s3", "gold": "insufficient", "probs": [0.10, 0.20, 0.70], "len": 30},
    {"id": "s4", "gold": "refutes", "probs": [0.05, 0.40, 0.55], "len": 180},
]


def route(samples, tristate=True, length_threshold=100):
    """Policy: short evidence -> prior down-weight (binary bias); long -> keep tristate."""
    preds, gold = {}, {}
    lens = {s["id"]: s["len"] for s in samples}
    for s in samples:
        w = 1.0 if (tristate and s["len"] >= length_threshold) else 0.1
        preds[s["id"]] = adjust_one(ORDER, s["probs"], w)
        gold[s["id"]] = s["gold"]
    _ = route_by_length(lens, preds, preds, length_threshold)  # exercise routing util
    return preds, gold


def main():
    m_tri = pa_metrics(*route(SAMPLES, tristate=True))
    m_bin = pa_metrics(*route(SAMPLES, tristate=False))
    print("scenario=tristate  ", json.dumps(m_tri, ensure_ascii=False))
    print("scenario=binary    ", json.dumps(m_bin, ensure_ascii=False))
    print("policy: len<100 -> insuff-prior 0.1 (binary bias); len>=100 -> tristate raw (prior 1.0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
