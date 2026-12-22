"""Audit plan for auto-archived items (torch-free; sampling math only).

Auto-archive is never perfectly correct. This tool answers two questions:
  1. How many random audit samples are needed to *detect* mistakes with probability `target`
     given an assumed error rate?  n = ceil(log(1-target) / log(1-err))
  2. If `k` audited samples contain zero errors, what is the 95% upper bound on the error rate?
     upper = 1 - 0.05^(1/k)   (the "rule of three": ~3/k)

Usage:
  python tools/audit_plan.py --auto-n 989 --err-rate 0.0819 --target 0.95 [--audited 36] [--out plan.json]
"""
import argparse
import json
import math


def sample_for_detection(err_rate, target=0.95):
    if err_rate <= 0:
        return None  # cannot detect an error that never occurs by sampling alone
    if err_rate >= 1:
        return 1
    return int(math.ceil(math.log(1 - target) / math.log(1 - err_rate)))


def upper_bound_zero_errors(k, conf=0.95):
    if k <= 0:
        return 1.0
    return 1 - (1 - conf) ** (1.0 / k)


def plan(auto_n, err_rate, target=0.95, audited=None, conf=0.95):
    n_detect = sample_for_detection(err_rate, target)
    expected_errors = auto_n * err_rate
    out = {
        "auto_n": auto_n, "assumed_err_rate": err_rate,
        "expected_errors": round(expected_errors, 2),
        "target_detection": target,
        "audit_n_for_detection": n_detect,
        "audit_fraction": round(n_detect / auto_n, 4) if (n_detect and auto_n) else None,
    }
    if audited:
        out["audited"] = audited
        out["upper95_if_zero_errors"] = round(upper_bound_zero_errors(audited, conf), 4)
        out["residual_estimate"] = round(err_rate * max(auto_n - audited, 0), 2)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit sampling plan for auto-archived predictions.")
    ap.add_argument("--auto-n", type=int, required=True)
    ap.add_argument("--err-rate", type=float, required=True)
    ap.add_argument("--target", type=float, default=0.95)
    ap.add_argument("--audited", type=int)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rep = plan(a.auto_n, a.err_rate, a.target, a.audited)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
