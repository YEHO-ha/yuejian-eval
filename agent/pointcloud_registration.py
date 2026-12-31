# -*- coding: utf-8 -*-
"""Point-cloud registration metrics with explicit protocols and denominators.

This module is the single metric core used by the CLI runner and by the builtin
metric plugin.  It is dependency-light (numpy only).  Real point-cloud loading
and ICP/FPFH registration live in :mod:`agent.pointcloud_eval`, where Open3D is
optional.  An index-overlap fraction is never treated as a geometric inlier
ratio.

Protocols
---------
custom
    Historical P10/P11 protocol, kept for reproducibility:
    RRE < 5 deg and RTE < 0.3 m; IR at 0.05 m; FMR = IR > 0.05.

3dmatch_official
    Values taken from the pinned MCINet 3DMatch evaluation code:
    acceptance_radius = 0.1 m, inlier_ratio_threshold = 0.05,
    registration RMSE threshold = 0.2 m.  Registration Recall uses
    ``sqrt(compute_transform_error(gt, covariance, pred)) < 0.2`` -- it is NOT
    the unused ``rre_threshold = 15`` config value.

Denominators
------------
Missing predicted correspondences are **failures in the full FMR denominator**.
They are reported separately from the valid-only denominator.  Nothing is
silently dropped.
"""
from __future__ import annotations

import json
import math
import os

import numpy as np

FMR_FAILURE_CODES = (
    "NO_REFERENCE_TRANSFORM",
    "NO_PREDICTED_TRANSFORM",
    "NO_PREDICTED_CORRESPONDENCES",
    "CORRESPONDENCE_ERROR",
    "CORRESPONDENCE_INDEX_OUT_OF_RANGE",
    "INVALID_GT_TRANSFORM",
    "INVALID_PRED_TRANSFORM",
    "UNIT_NOT_METERS",
    "DIRECTION_SUSPECT",
)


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


def validate_se3(value, name="transform", tol=1e-3):
    """Validate a rigid transform and return a structured result.

    Validation is deliberately strict: a silent bad transform corrupts RRE/RTE.
    """
    try:
        matrix = as_transform(value, name)
    except Exception as exc:
        return {"valid": False, "errors": ["%s: %s" % (name, exc)], "matrix": None}
    errors = []
    if not np.all(np.isfinite(matrix)):
        errors.append("NON_FINITE_VALUES")
    if not np.allclose(matrix[3, :], np.array([0.0, 0.0, 0.0, 1.0]), atol=1e-6):
        errors.append("BAD_BOTTOM_ROW")
    R = matrix[:3, :3]
    if not np.all(np.isfinite(R)):
        errors.append("NON_FINITE_ROTATION")
    else:
        if not np.allclose(R.T @ R, np.eye(3), atol=max(float(tol), 1e-3)):
            errors.append("ROTATION_NOT_ORTHONORMAL")
        det = float(np.linalg.det(R))
        if not (0.0 < det < 2.0) or abs(det - 1.0) > max(float(tol), 1e-3):
            errors.append("ROTATION_DETERMINANT_NOT_ONE")
    return {"valid": not errors, "errors": errors, "matrix": matrix}


def orient_transform(value, direction="source_to_target", name="transform"):
    """Resolve a declared transform direction to source->target form."""
    matrix = as_transform(value, name)
    direction = str(direction or "source_to_target").lower()
    if direction in ("source_to_target", "src_to_tgt", "forward"):
        return matrix
    if direction in ("target_to_source", "tgt_to_src", "inverse", "backward"):
        return np.linalg.inv(matrix)
    raise ValueError("%s has unknown direction %r" % (name, direction))


def apply_transform(points, transform):
    """Apply a 4x4 rigid transform to an (N,3) point array."""
    pts = np.asarray(points, dtype=float)
    matrix = as_transform(transform, "transform")
    if pts.ndim != 2 or pts.shape[1] != 3:
        raise ValueError("points must have shape (N, 3)")
    return (matrix[:3, :3] @ pts.T).T + matrix[:3, 3]


def rotation_error_deg(R_pred, R_gt):
    R_pred = np.asarray(R_pred, dtype=float)
    R_gt = np.asarray(R_gt, dtype=float)
    value = (np.trace(R_gt.T @ R_pred) - 1.0) / 2.0
    value = max(-1.0, min(1.0, float(value)))
    return math.degrees(math.acos(value))


def translation_error(t_pred, t_gt):
    return float(np.linalg.norm(np.asarray(t_pred, dtype=float) - np.asarray(t_gt, dtype=float)))


def matrix_to_quaternion(R):
    """Convert a 3x3 rotation matrix to [w, x, y, z] (unit quaternion).

    Pure numpy so the core remains dependency-light and deterministic.
    """
    R = np.asarray(R, dtype=float)
    trace = float(np.trace(R))
    if trace > 0.0:
        s = math.sqrt(trace + 1.0) * 2.0
        w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s
        y = (R[0, 2] - R[2, 0]) / s
        z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2.0
        w = (R[2, 1] - R[1, 2]) / s
        x = 0.25 * s
        y = (R[0, 1] + R[1, 0]) / s
        z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2.0
        w = (R[0, 2] - R[2, 0]) / s
        x = (R[0, 1] + R[1, 0]) / s
        y = 0.25 * s
        z = (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2.0
        w = (R[1, 0] - R[0, 1]) / s
        x = (R[0, 2] + R[2, 0]) / s
        y = (R[1, 2] + R[2, 1]) / s
        z = 0.25 * s
    q = np.array([w, x, y, z], dtype=float)
    n = float(np.linalg.norm(q))
    return q / n if n else np.array([1.0, 0.0, 0.0, 0.0])


def official_transform_error(gt_transform, covariance, pred_transform):
    """Return the 3DMatch official transform error and its square root.

    Mirrors ``pareconv.datasets.registration.threedmatch.utils.compute_transform_error``:
    ``relative = inv(gt) @ pred``, error = e^T covariance e / covariance[0,0],
    where e = [t_x, t_y, t_z, q_x, q_y, q_z].  The quaternion sign does not
    matter because only q[1:] enters a quadratic form.
    """
    gt = as_transform(gt_transform, "gt_transform")
    pred = as_transform(pred_transform, "pred_transform")
    cov = np.asarray(covariance, dtype=float)
    if cov.shape != (6, 6):
        raise ValueError("gt_covariance must be 6x6")
    if not np.all(np.isfinite(cov)):
        raise ValueError("gt_covariance contains non-finite values")
    relative = np.matmul(np.linalg.inv(gt), pred)
    R = relative[:3, :3]
    t = relative[:3, 3]
    q = matrix_to_quaternion(R)
    er = np.concatenate([t, q[1:]], axis=0)
    denominator = float(cov[0, 0])
    if denominator == 0.0:
        raise ValueError("gt_covariance[0,0] must be non-zero")
    error = float((er.reshape(1, 6) @ cov @ er.reshape(6, 1) / denominator).item())
    return {"error": error, "rmse": math.sqrt(max(error, 0.0)), "relative": relative.tolist()}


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
    if np.isscalar(a) or isinstance(a, np.generic):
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


def _resolve_gt(row):
    value = row.get("gt_transform")
    direction = row.get("gt_transform_direction", "source_to_target")
    if value is None and row.get("R_gt") is not None:
        value = {"R": row.get("R_gt"), "t": row.get("t_gt", np.zeros(3))}
    return value, direction


def _resolve_pred(row):
    value = row.get("pred_transform")
    direction = row.get("pred_transform_direction", "source_to_target")
    if value is None and row.get("R_pred") is not None:
        value = {"R": row.get("R_pred"), "t": row.get("t_pred", np.zeros(3))}
    return value, direction


def evaluate_pair(row, inlier_threshold=0.05, fmr_threshold=0.05,
                  rr_rot_deg=5.0, rr_trans=0.3,
                  official_acceptance_radius=0.1, official_inlier_ratio_threshold=0.05,
                  official_rr_rmse_m=0.2):
    """Evaluate one registration row with strict, documented semantics."""
    row = row or {}
    out = {
        "id": row.get("id"),
        "protocols": {
            "custom": {
                "inlier_threshold_m": float(inlier_threshold),
                "fmr_threshold": float(fmr_threshold),
                "rr_rot_deg": float(rr_rot_deg),
                "rr_trans_m": float(rr_trans),
            },
            "3dmatch_official": {
                "acceptance_radius_m": float(official_acceptance_radius),
                "inlier_ratio_threshold": float(official_inlier_ratio_threshold),
                "rr_rmse_m": float(official_rr_rmse_m),
            },
        },
    }
    errors = []
    warnings = []
    registration_source = str(row.get("registration_source") or "computed")
    provided_registered = row.get("registered")
    gt_value, gt_direction = _resolve_gt(row)
    pred_value, pred_direction = _resolve_pred(row)
    gt = pred = None
    if gt_value is not None:
        gv = validate_se3(gt_value, "gt_transform")
        if gv["valid"]:
            try:
                gt = orient_transform(gt_value, gt_direction, "gt_transform")
                out["gt_transform"] = gt.tolist()
            except Exception as exc:
                errors.append("INVALID_GT_TRANSFORM: %s" % exc)
        else:
            errors.append("INVALID_GT_TRANSFORM: %s" % ",".join(gv["errors"]))
        out["gt_transform_validation"] = gv["errors"]
    elif not (registration_source == "supplied" and provided_registered is not None):
        errors.append("NO_REFERENCE_TRANSFORM")
    if pred_value is not None:
        pv = validate_se3(pred_value, "pred_transform")
        if pv["valid"]:
            try:
                pred = orient_transform(pred_value, pred_direction, "pred_transform")
                out["pred_transform"] = pred.tolist()
            except Exception as exc:
                errors.append("INVALID_PRED_TRANSFORM: %s" % exc)
        else:
            errors.append("INVALID_PRED_TRANSFORM: %s" % ",".join(pv["errors"]))
        out["pred_transform_validation"] = pv["errors"]
    elif not (registration_source == "supplied" and provided_registered is not None):
        errors.append("NO_PREDICTED_TRANSFORM")

    if gt is not None and pred is not None:
        out["rotation_error_deg"] = round(rotation_error_deg(pred[:3, :3], gt[:3, :3]), 8)
        out["translation_error"] = round(translation_error(pred[:3, 3], gt[:3, 3]), 8)
        out["registered"] = bool(out["rotation_error_deg"] < float(rr_rot_deg) and
                                 out["translation_error"] < float(rr_trans))
        out["custom_registered"] = out["registered"]
    elif registration_source == "supplied" and provided_registered is not None:
        out["rotation_error_deg"] = (round(float(row["rotation_error_deg"]), 8)
                                     if row.get("rotation_error_deg") is not None else None)
        out["translation_error"] = (round(float(row["translation_error"]), 8)
                                    if row.get("translation_error") is not None else None)
        out["registered"] = bool(provided_registered)
        out["custom_registered"] = out["registered"]
        out["registration_source"] = "supplied"
    else:
        out["rotation_error_deg"] = None
        out["translation_error"] = None
        out["registered"] = None
        out["custom_registered"] = None

    # Official 3DMatch registration recall: optional covariance.
    covariance = row.get("gt_covariance")
    if covariance is not None and gt is not None and pred is not None:
        try:
            official = official_transform_error(gt, covariance, pred)
            out["official_transform_error"] = round(float(official["error"]), 12)
            out["official_rmse_m"] = round(float(official["rmse"]), 12)
            out["official_registered"] = bool(float(official["rmse"]) < float(official_rr_rmse_m))
        except Exception as exc:
            out["official_transform_error"] = None
            out["official_rmse_m"] = None
            out["official_registered"] = None
            errors.append("OFFICIAL_TRANSFORM_ERROR: %s" % exc)
    else:
        out["official_transform_error"] = None
        out["official_rmse_m"] = None
        out["official_registered"] = None

    source_points = row.get("source_points")
    target_points = row.get("target_points")
    corr = row.get("pred_correspondences", row.get("pred_corr"))
    has_corr = corr is not None and len(corr) > 0
    out["has_pred_correspondences"] = bool(has_corr)
    out["n_pred_correspondences"] = int(len(corr)) if corr is not None else 0
    out["inlier_ratio"] = None
    out["official_inlier_ratio"] = None
    out["rmse"] = None
    out["inlier_ratio_source"] = "missing"
    if has_corr:
        try:
            out["inlier_ratio"] = round(inlier_ratio(
                corr, source_points=source_points, target_points=target_points,
                pred_transform=pred if pred is not None else pred_value,
                threshold=inlier_threshold), 8)
            out["official_inlier_ratio"] = round(inlier_ratio(
                corr, source_points=source_points, target_points=target_points,
                pred_transform=pred if pred is not None else pred_value,
                threshold=official_acceptance_radius), 8)
            rmse_value = correspondence_rmse(
                corr, source_points=source_points, target_points=target_points,
                pred_transform=pred if pred is not None else pred_value,
                threshold=inlier_threshold)
            out["rmse"] = round(rmse_value, 8) if rmse_value is not None else None
            out["inlier_ratio_source"] = "computed"
            out["correspondence_frame"] = row.get("correspondence_frame", "raw")
        except Exception as exc:
            msg = str(exc)
            code = ("CORRESPONDENCE_INDEX_OUT_OF_RANGE"
                    if "index out of range" in msg.lower() else "CORRESPONDENCE_ERROR")
            errors.append("%s: %s" % (code, msg))
            out["inlier_ratio"] = None
            out["official_inlier_ratio"] = None
            out["rmse"] = None
            out["inlier_ratio_source"] = "invalid"
    else:
        supplied = row.get("inlier_ratio")
        if supplied is not None:
            try:
                out["inlier_ratio"] = round(float(supplied), 8)
                out["rmse"] = row.get("rmse")
                out["inlier_ratio_source"] = "supplied"
                warnings.append("SUPPLIED_INLIER_RATIO_UNVERIFIED")
                # Supplied IR cannot be reused for the official acceptance radius.
                out["official_inlier_ratio"] = None
            except (TypeError, ValueError):
                errors.append("CORRESPONDENCE_ERROR: supplied inlier_ratio is not numeric")
        else:
            errors.append("NO_PREDICTED_CORRESPONDENCES")

    out["fmr_eligible"] = out["inlier_ratio"] is not None and out["inlier_ratio_source"] == "computed"
    # Keep a supplied per-row FMR value for legacy score tables; it is not
    # treated as a recomputed hit and is exposed separately.
    out["supplied_feature_matching_recall"] = row.get("feature_matching_recall")
    out["feature_matching_recall"] = (
        None if out["inlier_ratio"] is None
        else bool(out["inlier_ratio"] > float(fmr_threshold)))
    out["custom_feature_matching_recall"] = out["feature_matching_recall"]
    out["official_feature_matching_recall"] = (
        None if out["official_inlier_ratio"] is None
        else bool(out["official_inlier_ratio"] >= float(official_inlier_ratio_threshold)))
    out["status"] = "ok" if not errors else "partial"
    out["errors"] = errors
    out["warnings"] = warnings
    out["failure_reasons"] = list(errors)
    return out


def _mean(rows, key):
    values = [float(r[key]) for r in rows if r.get(key) is not None]
    return round(sum(values) / len(values), 8) if values else None


def _ratio(hits, denominator):
    return round(float(hits) / float(denominator), 8) if denominator else None


def _sum_supplied_fmr(rows):
    """Legacy aggregate for score tables that shipped per-row FMR values."""
    values = []
    n_ir = 0
    for row in rows:
        if row.get("inlier_ratio") is None:
            continue
        n_ir += 1
        value = row.get("supplied_feature_matching_recall")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            values.append(float(value))
        elif isinstance(value, bool):
            values.append(1.0 if value else 0.0)
    if not values or len(values) != n_ir:
        return None
    return round(sum(values) / len(values), 8)


def evaluate_rows(rows, inlier_threshold=0.05, fmr_threshold=0.05,
                  rr_rot_deg=5.0, rr_trans=0.3,
                  official_acceptance_radius=0.1, official_inlier_ratio_threshold=0.05,
                  official_rr_rmse_m=0.2, rows_are_evaluated=False):
    """Evaluate registration rows and aggregate with explicit denominators.

    ``rows_are_evaluated=True`` is for a runner that has already called
    :func:`evaluate_pair`; it avoids re-evaluating (and accidentally losing the
    distinction between computed and supplied inlier ratios).
    """
    if rows_are_evaluated:
        out = list(rows or [])
    else:
        out = [evaluate_pair(
            row, inlier_threshold=inlier_threshold, fmr_threshold=fmr_threshold,
            rr_rot_deg=rr_rot_deg, rr_trans=rr_trans,
            official_acceptance_radius=official_acceptance_radius,
            official_inlier_ratio_threshold=official_inlier_ratio_threshold,
            official_rr_rmse_m=official_rr_rmse_m) for row in (rows or [])]
    n_total = len(out)
    n_with_gt = sum(1 for r in out if r.get("rotation_error_deg") is not None)
    n_with_pred_transform = sum(1 for r in out if r.get("pred_transform") is not None)
    n_with_corr = sum(1 for r in out if r.get("has_pred_correspondences"))
    n_computed_ir = sum(1 for r in out if r.get("inlier_ratio_source") == "computed")
    n_supplied_ir = sum(1 for r in out if r.get("inlier_ratio_source") == "supplied")
    n_invalid_corr = sum(1 for r in out if r.get("inlier_ratio_source") == "invalid")
    n_missing_corr = sum(1 for r in out if not r.get("has_pred_correspondences")
                         and r.get("inlier_ratio") is None)
    n_ir = sum(1 for r in out if r.get("inlier_ratio") is not None)

    # Failure counts are based on stable error codes, not narrative strings.
    failure_counts = {}
    for row in out:
        for err in row.get("errors") or []:
            code = str(err).split(":", 1)[0].strip()
            failure_counts[code] = failure_counts.get(code, 0) + 1
    for code in FMR_FAILURE_CODES:
        failure_counts.setdefault(code, 0)

    custom_registered = [r for r in out if r.get("registered") is not None]
    official_registered = [r for r in out if r.get("official_registered") is not None]
    fmr_hits = sum(1 for r in out if r.get("feature_matching_recall") is True)
    fmr_computed_hits = sum(1 for r in out if r.get("feature_matching_recall") is True
                            and r.get("inlier_ratio_source") == "computed")
    official_fmr_hits = sum(1 for r in out if r.get("official_feature_matching_recall") is True)
    official_fmr_valid = sum(1 for r in out if r.get("official_feature_matching_recall") is not None)

    if not official_registered:
        official_status = "NOT_COMPUTED_MISSING_GT_COVARIANCE"
    elif len(official_registered) < n_total:
        official_status = "PARTIAL_MISSING_GT_COVARIANCE_OR_TRANSFORM"
    else:
        official_status = "COMPUTED"

    result = {
        "rows": out,
        "n": n_total,
        # Legacy fields retained; explicit blocks below are authoritative.
        "n_rre_rte": len(custom_registered),
        "n_inlier_ratio": n_ir,
        "n_feature_matching": n_ir,
        "inlier_ratio": _mean(out, "inlier_ratio"),
        "feature_matching_recall": (
            (_sum_supplied_fmr(out) if _sum_supplied_fmr(out) is not None else _ratio(fmr_hits, n_ir))
            if n_ir else None),
        "rotation_error_deg": _mean(out, "rotation_error_deg"),
        "translation_error": _mean(out, "translation_error"),
        "registration_recall": (_ratio(sum(1 for r in custom_registered if r.get("registered")), len(custom_registered))
                                if custom_registered else None),
        "rmse": _mean(out, "rmse"),
        "denominator": {
            "n_pairs_total": n_total,
            "n_with_gt_transform": n_with_gt,
            "n_with_pred_transform": n_with_pred_transform,
            "n_with_pred_correspondences": n_with_corr,
            "n_with_pred_correspondence_evidence": n_with_corr + n_supplied_ir,
            "n_computed_inlier_ratio": n_computed_ir,
            "n_supplied_inlier_ratio": n_supplied_ir,
            "n_invalid_correspondences": n_invalid_corr,
            "n_missing_correspondences": n_missing_corr,
            "n_inlier_ratio": n_ir,
            "n_processed": n_total,
            "n_excluded": 0,
        },
        "failure_counts": failure_counts,
        "fmr": {
            "full": _ratio(fmr_hits, n_total),
            "valid_only": _ratio(fmr_hits, n_ir) if n_ir else None,
            "computed_only_full": _ratio(fmr_computed_hits, n_total),
            "computed_only_valid": _ratio(fmr_computed_hits, n_computed_ir) if n_computed_ir else None,
            "denominator_full": n_total,
            "denominator_valid": n_ir,
            "denominator_computed": n_computed_ir,
            "n_hits": fmr_hits,
            "n_missing_correspondences": n_missing_corr,
            "missing_as_failure": True,
            "threshold_ratio": float(fmr_threshold),
            "definition": "FMR_full = hits / all pairs (missing correspondences count as failure); FMR_valid = hits / pairs with inlier_ratio",
        },
        "fmr_official": {
            "full": _ratio(official_fmr_hits, n_total),
            "valid_only": _ratio(official_fmr_hits, official_fmr_valid) if official_fmr_valid else None,
            "denominator_full": n_total,
            "denominator_valid": official_fmr_valid,
            "n_hits": official_fmr_hits,
            "acceptance_radius_m": float(official_acceptance_radius),
            "inlier_ratio_threshold": float(official_inlier_ratio_threshold),
            "status": ("COMPUTED" if official_fmr_valid else "NOT_COMPUTED_MISSING_CORRESPONDENCES"),
        },
        "official_registration_recall": {
            "value": (_ratio(sum(1 for r in official_registered if r.get("official_registered")),
                             len(official_registered)) if official_registered else None),
            "threshold_rmse_m": float(official_rr_rmse_m),
            "denominator": len(official_registered),
            "n_pairs_total": n_total,
            "status": official_status,
        },
        "definitions": {
            "inlier_ratio": "predicted correspondences with transformed source within threshold / n predicted correspondences; not index overlap",
            "feature_matching_recall": "custom protocol: fraction of pairs with inlier_ratio > fmr_threshold; full denominator treats missing correspondences as failure",
            "feature_matching_recall_valid": "same but only pairs with an inlier ratio (the old P11 denominator)",
            "registration_recall_custom": "fraction of evaluated pairs with RRE < %s deg and RTE < %s m" % (rr_rot_deg, rr_trans),
            "registration_recall_official": "fraction with sqrt(compute_transform_error(gt, covariance, pred)) < %s m; requires gt_covariance" % official_rr_rmse_m,
            "rotation_error_deg": "geodesic angle between R_gt and R_pred",
            "translation_error": "Euclidean distance between t_gt and t_pred",
        },
        "thresholds": {
            "inlier_threshold_m": float(inlier_threshold),
            "fmr_threshold": float(fmr_threshold),
            "rr_rot_deg": float(rr_rot_deg),
            "rr_trans_m": float(rr_trans),
            "official_acceptance_radius_m": float(official_acceptance_radius),
            "official_inlier_ratio_threshold": float(official_inlier_ratio_threshold),
            "official_rr_rmse_m": float(official_rr_rmse_m),
        },
    }
    return result


def main(data_path=None, out_path=None):
    if not data_path or not os.path.isfile(data_path):
        result = {"schema": "yuejian.pointcloud.result.v2", "status": "BLOCKED",
                  "reason": "point-cloud manifest or data file is missing",
                  "expected_data": ["PCD", "PLY", "3DMatch pairs"],
                  "note": "no synthetic point cloud is reported as real generalization"}
    else:
        with open(data_path, encoding="utf-8-sig") as fh:
            rows = json.load(fh)
        if isinstance(rows, dict):
            rows = rows.get("rows") or rows.get("pairs") or []
        result = {"schema": "yuejian.pointcloud.result.v2", "status": "PASS",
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
