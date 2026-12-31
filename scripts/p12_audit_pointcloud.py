# -*- coding: utf-8 -*-
"""P12-01: audit the archived P11 point-cloud run without rerunning FPFH.

The 506-pair P11 run already recorded per-pair transforms and inlier ratios but
did not save the raw correspondence points.  This script therefore:
  * recomputes the custom FMR with BOTH denominators (full 506 / valid 371);
  * reports the 135 missing-correspondence rows explicitly;
  * joins ``gt.info`` covariances and computes the official 3DMatch RR
    (sqrt(compute_transform_error) < 0.2 m) for all pairs;
  * asserts that the legacy custom metrics are bit-for-bit unchanged.
It writes a new P12 audit file and never modifies P11 evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from agent.pointcloud_registration import evaluate_rows  # noqa: E402
from scripts.build_3dmatch_manifest import parse_gt_info, parse_gt_log  # noqa: E402


def _load_jsonl(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _id_pair(row_id):
    parts = str(row_id).rsplit("-", 2)
    return int(parts[-2]), int(parts[-1])


def build(p11_dir, gt_info_path, out_path):
    pred_path = os.path.join(p11_dir, "predictions.jsonl")
    metrics_path = os.path.join(p11_dir, "metrics.json")
    rows = _load_jsonl(pred_path)
    historical = json.load(open(metrics_path, encoding="utf-8-sig"))
    covariance = parse_gt_info(gt_info_path)
    for row in rows:
        pair = _id_pair(row.get("id"))
        row["gt_covariance"] = covariance.get(pair)

    recomputed = evaluate_rows(rows)
    old = {k: historical.get(k) for k in (
        "n", "n_rre_rte", "n_inlier_ratio", "n_feature_matching",
        "inlier_ratio", "feature_matching_recall", "rotation_error_deg",
        "translation_error", "registration_recall", "rmse")}
    checks = {
        "n_total_506": recomputed["denominator"]["n_pairs_total"] == 506,
        "n_with_gt_506": recomputed["denominator"]["n_with_gt_transform"] == 506,
        "n_valid_ir_371": recomputed["denominator"]["n_inlier_ratio"] == 371,
        "n_missing_correspondence_135": recomputed["denominator"]["n_missing_correspondences"] == 135,
        "fmr_full_156_of_506": recomputed["fmr"]["n_hits"] == 156
        and recomputed["fmr"]["full"] == 0.3083004,
        "fmr_valid_156_of_371": recomputed["fmr"]["valid_only"] == 0.42048518,
        "custom_metrics_reproduced": all(
            (abs(float(old[k]) - float(recomputed[k])) <= 1e-8
             if isinstance(old.get(k), (int, float)) and old.get(k) is not None
             else old.get(k) == recomputed.get(k))
            for k in old if k in recomputed),
        "official_rr_has_covariance": recomputed["official_registration_recall"]["denominator"] > 0,
    }
    payload = {
        "schema": "yuejian.p12_pointcloud_audit.v1",
        "status": "PASS" if all(checks.values()) else "FAIL",
        "source": {
            "p11_dir": os.path.abspath(p11_dir),
            "predictions_sha256": _sha(pred_path),
            "historical_metrics_sha256": _sha(metrics_path),
            "gt_info": os.path.abspath(gt_info_path),
            "n_pairs": len(rows),
            "n_pairs_with_covariance": sum(1 for row in rows if row.get("gt_covariance")),
        },
        "historical_p11": old,
        "recomputed_custom": {
            "inlier_ratio": recomputed["inlier_ratio"],
            "rmse": recomputed["rmse"],
            "rotation_error_deg": recomputed["rotation_error_deg"],
            "translation_error": recomputed["translation_error"],
            "registration_recall_custom": recomputed["registration_recall"],
            "feature_matching_recall_valid": recomputed["feature_matching_recall"],
        },
        "denominator": recomputed["denominator"],
        "failure_counts": recomputed["failure_counts"],
        "fmr": recomputed["fmr"],
        "fmr_official": recomputed["fmr_official"],
        "official_registration_recall": recomputed["official_registration_recall"],
        "checks": checks,
        "notes": [
            "No P11 file is modified; this is a new audit artifact.",
            "FMR_full treats the 135 missing-correspondence rows as failures; FMR_valid uses 371.",
            "Official RR uses gt.info 6x6 covariance and sqrt(compute_transform_error) < 0.2 m.",
            "Official FMR cannot be recomputed from this archive because raw correspondence points were not saved; the custom FMR is the audited FMR here.",
        ],
    }
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return payload


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--p11-dir", required=True)
    ap.add_argument("--gt-info", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    payload = build(args.p11_dir, args.gt_info, args.out)
    print(json.dumps({"status": payload["status"], "checks": payload["checks"],
                      "out": os.path.abspath(args.out)}, ensure_ascii=False, indent=2))
    return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
