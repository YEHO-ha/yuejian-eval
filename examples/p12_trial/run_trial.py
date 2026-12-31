# -*- coding: utf-8 -*-
"""Standalone three-scenario trial runner (no server / no YueJian internals).

Usage:
  python run_trial.py --out-dir trial_out

All fixtures are self-owned synthetic files marked trial_fixture=true and
not_benchmark=true.  Results are demonstrations of the tool, not benchmark or
generalization claims.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(PACKAGE_DIR))
if os.path.isdir(os.path.join(REPO_ROOT, "agent")) and REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from agent.generic_eval import run_task  # noqa: E402
from agent.plugins.builtin.plugins import AnomalyDetectionMetricPlugin  # noqa: E402
from agent.pointcloud_registration import evaluate_rows  # noqa: E402


def _jsonl(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _write(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def run(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    text_cfg = os.path.join(PACKAGE_DIR, "trial_text_task.json")
    text = run_task(text_cfg, "trial_text", out_dir=os.path.join(out_dir, "text"), confirm=True)
    rows = _jsonl(os.path.join(PACKAGE_DIR, "fixtures", "image_scores.jsonl"))
    img = AnomalyDetectionMetricPlugin().compute([{"score": r["score"], "label": r["label"]} for r in rows])
    pc_rows = _jsonl(os.path.join(PACKAGE_DIR, "fixtures", "pointcloud_pairs.jsonl"))
    pc = evaluate_rows(pc_rows)
    result = {
        "schema": "yuejian.p12_trial_result.v1",
        "status": "COMPLETED",
        "trial_fixture": True,
        "not_benchmark": True,
        "scenarios": {
            "text_model_evaluation": {"metrics": text["metrics"], "run_dir": os.path.join(out_dir, "text")},
            "image_anomaly_detection": {"metrics": img,
                                        "note": "scores and reference masks are synthetic trial fixtures"},
            "pointcloud_result_evaluation": {
                "n": pc["n"], "denominator": pc["denominator"], "fmr": pc["fmr"],
                "official_registration_recall": pc["official_registration_recall"],
                "note": "4 synthetic pairs; precomputed transforms; no Open3D required",
            },
        },
        "human_feedback": {"status": "BLOCKED_NO_REAL_PARTICIPANT",
                           "reason": "no real trial participant has returned feedback yet"},
    }
    _write(os.path.join(out_dir, "trial_result.json"), result)
    md = ["# YueJian Eval trial result", "",
          "Status: COMPLETED (synthetic trial fixtures; not a benchmark)", ""]
    for name, item in result["scenarios"].items():
        md += ["## " + name, "", "```json", json.dumps(item.get("metrics", item), ensure_ascii=False, indent=2), "```", ""]
    md += ["## Human feedback", "", "BLOCKED_NO_REAL_PARTICIPANT — no real user feedback has been returned.", ""]
    with open(os.path.join(out_dir, "trial_report.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(md))
    return result


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args(argv)
    result = run(args.out_dir)
    print(json.dumps({"status": result["status"], "out_dir": os.path.abspath(args.out_dir)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
