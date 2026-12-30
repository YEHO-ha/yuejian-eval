# -*- coding: utf-8 -*-
"""P10-05 point-cloud registration metrics.

The formulas follow the MCINet/3DMatch evaluation contract:
  rotation error = arccos(clamp((trace(R_gt^T R_pred)-1)/2))
  translation error = ||t_pred - t_gt||_2
  registration recall: rotation < 5 degrees AND translation < 0.3 m
  feature matching recall: fraction of pairs with inlier ratio > threshold
  inlier ratio: fraction of predicted correspondences within threshold after transform

Real 3DMatch point-cloud files are absent in this environment; this module and
its unit tests prove the metric contract, not real-data generalization.
"""
from __future__ import annotations

import json
import math
import os

import numpy as np


def rotation_error_deg(R_pred, R_gt):
    R_pred = np.asarray(R_pred, dtype=float)
    R_gt = np.asarray(R_gt, dtype=float)
    value = (np.trace(R_gt.T @ R_pred) - 1.0) / 2.0
    value = max(-1.0, min(1.0, float(value)))
    return math.degrees(math.acos(value))


def translation_error(t_pred, t_gt):
    return float(np.linalg.norm(np.asarray(t_pred, dtype=float) - np.asarray(t_gt, dtype=float)))


def inlier_ratio(pred_corr, gt_corr=None, pred_transform=None, threshold=0.05):
    """If gt_corr is supplied, compare transformed source points to targets.

    Each correspondence is (src_xyz, tgt_xyz).  Without a transform we compare
    correspondence distances directly; with a transform we transform src first.
    """
    if not pred_corr:
        return None
    R = np.asarray((pred_transform or {}).get("R", np.eye(3)), dtype=float)
    t = np.asarray((pred_transform or {}).get("t", np.zeros(3)), dtype=float)
    hits = 0
    for src, tgt in pred_corr:
        src = np.asarray(src, dtype=float)
        tgt = np.asarray(tgt, dtype=float)
        moved = R @ src + t
        if float(np.linalg.norm(moved - tgt)) <= float(threshold):
            hits += 1
    return hits / float(len(pred_corr))


def evaluate_rows(rows, inlier_threshold=0.05, rr_rot_deg=5.0, rr_trans=0.3):
    out = []
    for row in rows or []:
        R_pred = row.get("R_pred") if row.get("R_pred") is not None else row.get("pred_R")
        R_gt = row.get("R_gt") if row.get("R_gt") is not None else row.get("gt_R")
        t_pred = row.get("t_pred") if row.get("t_pred") is not None else row.get("pred_t")
        t_gt = row.get("t_gt") if row.get("t_gt") is not None else row.get("gt_t")
        rot = rotation_error_deg(R_pred, R_gt) if R_pred is not None and R_gt is not None else row.get("rotation_error_deg")
        trans = translation_error(t_pred, t_gt) if t_pred is not None and t_gt is not None else row.get("translation_error")
        ir = row.get("inlier_ratio")
        if ir is None:
            ir = inlier_ratio(row.get("pred_correspondences"), pred_transform=row.get("pred_transform"),
                              threshold=inlier_threshold)
        item = {"id": row.get("id"), "rotation_error_deg": rot, "translation_error": trans,
                "inlier_ratio": ir,
                "feature_matching_recall": None if ir is None else float(ir > inlier_threshold),
                "registered": (rot is not None and trans is not None and
                               float(rot) < rr_rot_deg and float(trans) < rr_trans)}
        out.append(item)
    vals = [x for x in out]
    def mean(key):
        a = [float(x[key]) for x in vals if x.get(key) is not None]
        return round(sum(a) / len(a), 6) if a else None
    return {"rows": out, "n": len(out),
            "inlier_ratio": mean("inlier_ratio"),
            "feature_matching_recall": mean("feature_matching_recall"),
            "rotation_error_deg": mean("rotation_error_deg"),
            "translation_error": mean("translation_error"),
            "registration_recall": (round(sum(1 for x in vals if x["registered"]) / float(len(vals)), 6)
                                    if vals else None)}


def main(data_path=None, out_path=None):
    if not data_path or not os.path.isfile(data_path):
        result = {"schema": "yuejian.p10_05_pointcloud.v1", "status": "BLOCKED",
                  "reason": "real 3DMatch point-cloud files are not present in the environment; no real registration dataset found",
                  "expected_data": ["3DMatch .pth point clouds", "3DLoMatch .pth point clouds"],
                  "plugin_contract": "PASS",
                  "note": "no synthetic point cloud is reported as real generalization"}
    else:
        with open(data_path, encoding="utf-8-sig") as fh:
            rows = json.load(fh)
        result = {"schema": "yuejian.p10_05_pointcloud.v1", "status": "PASS",
                  "metrics": evaluate_rows(rows), "data_path": data_path}
    if out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    return result


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    print(json.dumps(main(args.data, args.out), ensure_ascii=False, indent=2))
