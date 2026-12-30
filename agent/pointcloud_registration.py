# -*- coding: utf-8 -*-
"""Point-cloud registration metrics following the 3DMatch/MCINet contract.

The metric core is intentionally dependency-light (numpy only).  Real point-cloud
loading and ICP/FPFH registration live in :mod:`agent.pointcloud_eval`, where
Open3D is an optional dependency.  This module never treats an index-overlap
fraction as a geometric inlier ratio.

Definitions implemented here
----------------------------
RRE: arccos(clamp((trace(R_gt.T @ R_pred) - 1) / 2, -1, 1)), in degrees.
RTE: ||t_pred - t_gt||_2, in the same unit as the input point clouds.
IR : for each predicted correspondence (i, j), transform source point i and
     compare it with target point j.  A correspondence is an inlier when the
     Euclidean distance is <= threshold.  IR = n_inlier / n_correspondences.
FMR: fraction of evaluated pairs with IR > fmr_threshold (default 0.05).
RR : fraction of evaluated pairs with RRE < 5 degrees and RTE < 0.3 m.
RMSE is an auxiliary residual over inlier correspondences, never a substitute
for IR.  Missing reference transforms or missing correspondences are reported as
None/status, never fabricated as zero.
"""
from __future__ import annotations

import json
import math
import os

import numpy as np


def _f(value, name):
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError("%s must be numeric" % name)


def as_transform(value, name="transform"):
    """Return a 4x4 float matrix from common JSON representations.

    Accepted forms:
      * a 4x4 (or 3x4) nested list;
      * a flat list/string of 16 numbers;
      * {"R": 3x3, "t": 3} or {"rotation": ..., "translation": ...};
      * a path to a JSON/text matrix file.
    """
    if value is None:
        raise ValueError("%s is missing" % name)
    if isinstance(value, str):
        text = value.strip()
        if os.path.isfile(text):
            with open(text, encoding="utf-8-sig") as fh:
                return as_transform(json.load(fh), name)
        nums = [x for x in text.replace(",", " ").split() if x]
        if len(nums) == 16:
            return np.asarray([_f(x, name) for x in nums], dtype=float).reshape(4, 4)
        raise ValueError("%s string is not a 16-number matrix" % name)
    if isinstance(value, dict):
        R = value.get("R", value.get("rotation"))
        t = value.get("t", value.get("translation"))
        if R is None or t is None:
            raise ValueError("%s dict needs R and t" % name)
        R = np.asarray(R, dtype=float)
        t = np.asarray(t, dtype=float).reshape(3)
        if R.shape != (3, 3):
            raise ValueError("%s R must be 3x3" % name)
        out = np.eye(4)
        out[:3, :3] = R
        out[:3, 3] = t
        return out
    arr = np.asarray(value, dtype=float)
    if arr.shape == (4, 4):
        return arr
    if arr.shape == (3, 4):
        out = np.eye(4)
        out[:3, :4] = arr
        return out
    if arr.size == 16:
        return arr.reshape(4, 4)
    if arr.size == 12:
        out = np.eye(4)
        out[:3, :4] = arr.reshape(3, 4)
        return out
    raise ValueError("%s must be a 4x4 or 3x4 matrix" % name)


def rotation_error_deg(R_pred, R_gt):
    R_pred = np.asarray(R_pred, dtype=float)
    R_gt = np.asarray(R_gt, dtype=float)
    value = (np.trace(R_gt.T @ R_pred) - 1.0) / 2.0
    value = max(-1.0, min(1.0, float(value)))
    return math.degrees(math.acos(value))


def translation_error(t_pred, t_gt):
    return float(np.linalg.norm(np.asarray(t_pred, dtype=float) - np.asarray(t_gt, dtype=float)))


def _pair_points(pair, source_points=None, target_points=None):
    """Resolve a correspondence to two XYZ points.

    Index pairs require source_points/target_points.  Coordinate pairs are
    accepted for direct callers and unit tests.  Index pairs are never compared
    as an index-overlap fraction.
    """
    if isinstance(pair, dict):
        src = pair.get("src", pair.get("source", pair.get("i")))
        tgt = pair.get("tgt", pair.get("target", pair.get("j")))
        pair = [src, tgt]
    if isinstance(pair, np.ndarray):
        pair = pair.tolist()
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        raise ValueError("correspondence must be a two-item pair")
    a, b = pair
    if np.isscalar(a) or (isinstance(a, np.generic)):
        i, j = int(a), int(b)
        if source_points is None or target_points is None:
            raise ValueError("index correspondence needs source_points and target_points")
        sp = np.asarray(source_points, dtype=float)
        tp = np.asarray(target_points, dtype=float)
        if i < 0 or i >= len(sp) or j < 0 or j >= len(tp):
            raise ValueError("correspondence index out of range: (%s, %s)" % (i, j))
        return sp[i], tp[j]
    return np.asarray(a, dtype=float).reshape(3), np.asarray(b, dtype=float).reshape(3)


def inlier_ratio(pred_corr, source_points=None, target_points=None,
                 pred_transform=None, threshold=0.05):
    """Geometric inlier ratio for predicted correspondences.

    ``pred_corr`` may contain index pairs (i, j) plus the actual cloud points,
    or direct coordinate pairs.  A correspondence counts only when the transformed
    source point is within ``threshold`` of the target point.
    """
    if pred_corr is None or len(pred_corr) == 0:
        return None
    T = as_transform(np.eye(4) if pred_transform is None else pred_transform, "pred_transform")
    R, t = T[:3, :3], T[:3, 3]
    hits = 0
    used = 0
    for pair in pred_corr:
        src, tgt = _pair_points(pair, source_points, target_points)
        moved = R @ src + t
        used += 1
        if float(np.linalg.norm(moved - tgt)) <= float(threshold):
            hits += 1
    return hits / float(used) if used else None


def correspondence_rmse(pred_corr, source_points=None, target_points=None,
                        pred_transform=None, threshold=0.05):
    """RMSE over inlier correspondences only; None if there are none."""
    if pred_corr is None or len(pred_corr) == 0:
        return None
    T = as_transform(np.eye(4) if pred_transform is None else pred_transform, "pred_transform")
    R, t = T[:3, :3], T[:3, 3]
    residuals = []
    for pair in pred_corr:
        src, tgt = _pair_points(pair, source_points, target_points)
        dist = float(np.linalg.norm(R @ src + t - tgt))
        if dist <= float(threshold):
            residuals.append(dist * dist)
    if not residuals:
        return None
    return float(math.sqrt(sum(residuals) / len(residuals)))


def evaluate_pair(row, inlier_threshold=0.05, fmr_threshold=0.05,
                  rr_rot_deg=5.0, rr_trans=0.3):
    """Evaluate one registration row with strict, documented semantics."""
    row = row or {}
    out = {"id": row.get("id")}
    errors = []
    try:
        gt_value = row.get("gt_transform")
        if gt_value is None and row.get("R_gt") is not None:
            gt_value = {"R": row.get("R_gt"), "t": row.get("t_gt", np.zeros(3))}
        pred_value = row.get("pred_transform")
        if pred_value is None and row.get("R_pred") is not None:
            pred_value = {"R": row.get("R_pred"), "t": row.get("t_pred", np.zeros(3))}
        if gt_value is not None:
            gt = as_transform(gt_value, "gt_transform")
            out["gt_transform"] = gt.tolist()
        else:
            gt = None
        if pred_value is not None:
            pred = as_transform(pred_value, "pred_transform")
            out["pred_transform"] = pred.tolist()
        else:
            pred = None
        if gt is not None and pred is not None:
            out["rotation_error_deg"] = round(rotation_error_deg(pred[:3, :3], gt[:3, :3]), 8)
            out["translation_error"] = round(translation_error(pred[:3, 3], gt[:3, 3]), 8)
            out["registered"] = (out["rotation_error_deg"] < rr_rot_deg and
                                  out["translation_error"] < rr_trans)
        else:
            out["rotation_error_deg"] = None
            out["translation_error"] = None
            out["registered"] = None
            if gt is None:
                errors.append("NO_REFERENCE_TRANSFORM")
            if pred is None:
                errors.append("NO_PREDICTED_TRANSFORM")
        source_points = row.get("source_points")
        target_points = row.get("target_points")
        corr = row.get("pred_correspondences", row.get("pred_corr"))
        if corr is not None and len(corr) > 0:
            try:
                out["inlier_ratio"] = round(inlier_ratio(
                    corr, source_points=source_points, target_points=target_points,
                    pred_transform=pred if pred is not None else row.get("pred_transform"),
                    threshold=inlier_threshold), 8)
                rmse_value = correspondence_rmse(
                    corr, source_points=source_points, target_points=target_points,
                    pred_transform=pred if pred is not None else row.get("pred_transform"),
                    threshold=inlier_threshold)
                out["rmse"] = round(rmse_value, 8) if rmse_value is not None else None
            except Exception as exc:
                out["inlier_ratio"] = None
                out["rmse"] = None
                errors.append("CORRESPONDENCE_ERROR: %s" % exc)
        else:
            # A caller that already computed the strict geometric IR from the
            # same point clouds may pass it through; this is not an index-overlap
            # fallback and the row keeps its source provenance.
            supplied = row.get("inlier_ratio")
            if supplied is not None:
                out["inlier_ratio"] = round(float(supplied), 8)
                out["rmse"] = row.get("rmse")
            else:
                out["inlier_ratio"] = None
                out["rmse"] = None
                errors.append("NO_PREDICTED_CORRESPONDENCES")
        out["feature_matching_recall"] = (None if out["inlier_ratio"] is None
                                          else bool(out["inlier_ratio"] > float(fmr_threshold)))
        out["status"] = "ok" if not errors else "partial"
        out["errors"] = errors
    except Exception as exc:
        out.update({"rotation_error_deg": None, "translation_error": None,
                    "inlier_ratio": None, "feature_matching_recall": None,
                    "registered": None, "rmse": None, "status": "error",
                    "errors": [str(exc)]})
    return out


def _mean(rows, key):
    values = [float(r[key]) for r in rows if r.get(key) is not None]
    return round(sum(values) / len(values), 8) if values else None


def evaluate_rows(rows, inlier_threshold=0.05, fmr_threshold=0.05,
                  rr_rot_deg=5.0, rr_trans=0.3):
    """Evaluate a list of registration rows and aggregate the standard metrics."""
    out = [evaluate_pair(row, inlier_threshold=inlier_threshold,
                         fmr_threshold=fmr_threshold,
                         rr_rot_deg=rr_rot_deg, rr_trans=rr_trans) for row in (rows or [])]
    registered = [bool(r["registered"]) for r in out if r.get("registered") is not None]
    ir = [r for r in out if r.get("inlier_ratio") is not None]
    fmr = [bool(r["feature_matching_recall"]) for r in ir
           if r.get("feature_matching_recall") is not None]
    return {
        "rows": out,
        "n": len(out),
        "n_rre_rte": len(registered),
        "n_inlier_ratio": len(ir),
        "n_feature_matching": len(fmr),
        "inlier_ratio": _mean(out, "inlier_ratio"),
        "feature_matching_recall": (round(sum(1 for x in fmr if x) / float(len(fmr)), 8)
                                    if fmr else None),
        "rotation_error_deg": _mean(out, "rotation_error_deg"),
        "translation_error": _mean(out, "translation_error"),
        "registration_recall": (round(sum(1 for x in registered if x) / float(len(registered)), 8)
                                if registered else None),
        "rmse": _mean(out, "rmse"),
        "definitions": {
            "inlier_ratio": "predicted correspondences with transformed source within threshold / n predicted correspondences; not index overlap",
            "feature_matching_recall": "fraction of evaluated pairs with inlier_ratio > fmr_threshold",
            "registration_recall": "fraction of evaluated pairs with RRE < %s deg and RTE < %s m" % (rr_rot_deg, rr_trans),
            "rotation_error_deg": "geodesic angle between R_gt and R_pred",
            "translation_error": "Euclidean distance between t_gt and t_pred",
        },
        "thresholds": {"inlier_threshold_m": inlier_threshold,
                       "fmr_threshold": fmr_threshold,
                       "rr_rot_deg": rr_rot_deg, "rr_trans_m": rr_trans},
    }


def main(data_path=None, out_path=None):
    if not data_path or not os.path.isfile(data_path):
        result = {"schema": "yuejian.p10_05_pointcloud.v1", "status": "BLOCKED",
                  "reason": "point-cloud manifest or data file is missing",
                  "expected_data": ["PCD", "PLY", "3DMatch pairs"],
                  "note": "no synthetic point cloud is reported as real generalization"}
    else:
        with open(data_path, encoding="utf-8-sig") as fh:
            rows = json.load(fh)
        if isinstance(rows, dict):
            rows = rows.get("rows") or rows.get("pairs") or []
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
