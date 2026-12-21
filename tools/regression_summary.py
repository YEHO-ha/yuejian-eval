"""Torch-free version-regression summary: run the eval pipeline on the shipped v7 example and print a
regression table vs the recorded baseline; exit non-zero if any metric drifts beyond tolerance.

Run: python tools/regression_summary.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from yuejian_eval import __version__, calibration, load, summary  # noqa: E402
from local_backend import soft_band  # noqa: E402

EX = ROOT / "examples" / "v7_pairwise"
BASELINE = {"macro_f1": 0.8208, "accuracy": 0.8211, "ece": 0.0889}
TOL = 0.02


def main():
    samples = load(EX / "samples.jsonl")
    predictions = load(EX / "predictions_v7.jsonl", samples)
    res = summary(samples, predictions)
    cal = calibration(predictions, samples) or {}
    measured = {"macro_f1": res.get("macro_f1"), "accuracy": cal.get("accuracy"), "ece": cal.get("ece")}

    bands = {}
    for p in predictions.values():
        sc = p.get("scores")
        if sc and len(sc) == 3:
            b = soft_band(sc)
            bands[b] = bands.get(b, 0) + 1

    print(f"# YUEJIAN Eval v{__version__} regression summary")
    print(f"\n| metric | baseline | measured | drift | ok |")
    print(f"|---|---|---|---|---|")
    regressions = 0
    for k in BASELINE:
        b, m = BASELINE[k], measured[k]
        ok = m is not None and abs(m - b) <= TOL
        regressions += 0 if ok else 1
        print(f"| {k} | {b} | {m} | {(m - b) if m is not None else 'NA':+.4f} | {'OK' if ok else 'DRIFT'} |")
    print(f"\nsoft_band: {bands}")
    if regressions:
        print(f"\nREGRESSION: {regressions} metric(s) drifted beyond ±{TOL}")
        return 1
    print("\nALL GREEN - no regression beyond tolerance")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
