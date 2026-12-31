# -*- coding: utf-8 -*-
"""CPU point-cloud registration runner for P10-05/P11.

This module deliberately imports Open3D only when a real run starts.  It accepts
PCD/PLY files and standard 4x4 transform matrices, runs ICP or FPFH+RANSAC,
computes registration metrics with :mod:`agent.pointcloud_registration`, and
writes a self-contained HTML visualisation using inline SVG.

No synthetic point cloud is ever substituted for a real input.  If Open3D or a
real file is missing the command returns a clear BLOCKED result.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import time

import numpy as np

from .pointcloud_registration import as_transform, evaluate_pair, evaluate_rows, apply_transform

SCHEMA = "yuejian.pointcloud.manifest.v1"
RESULT_SCHEMA = "yuejian.pointcloud.result.v1"


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _open3d():
    try:
        import open3d as o3d
        return o3d
    except Exception as exc:
        raise RuntimeError("OPEN3D_UNAVAILABLE: %s" % exc)


def read_manifest(path):
    """Read JSONL or JSON manifest; resolve paths relative to the manifest."""
    if not path or not os.path.isfile(path):
        raise ValueError("manifest not found: %s" % path)
    base = os.path.dirname(os.path.abspath(path))
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        text = fh.read()
    if text.lstrip().startswith("["):
        data = json.loads(text)
        rows = data if isinstance(data, list) else data.get("pairs") or data.get("rows") or []
    else:
        for line in text.splitlines():
            if line.strip():
                rows.append(json.loads(line))
    out = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError("manifest row %d is not an object" % index)
        item = dict(row)
        item.setdefault("id", "pair-%04d" % index)
        for key in ("source", "target"):
            value = item.get(key)
            if not value:
                raise ValueError("manifest row %s missing %s" % (item["id"], key))
            if not os.path.isabs(str(value)):
                value = os.path.join(base, str(value))
            item[key] = os.path.abspath(str(value))
            if not os.path.isfile(item[key]):
                raise ValueError("point cloud not found for %s: %s" % (item["id"], item[key]))
        out.append(item)
    return out


def _downsample(pcd, o3d, voxel):
    if not voxel or float(voxel) <= 0:
        return pcd
    return pcd.voxel_down_sample(float(voxel))


def _prepare(pcd, o3d, voxel):
    pcd = _downsample(pcd, o3d, voxel)
    pcd.remove_non_finite_points()
    if not pcd.has_normals():
        pcd.estimate_normals(
            search_param=o3d.geometry.KDTreeSearchParamHybrid(
                radius=max(float(voxel or 0.05) * 2.0, 0.05), max_nn=30))
    return pcd


def _run_icp(source, target, o3d, max_distance, init=None, max_iter=100):
    return o3d.pipelines.registration.registration_icp(
        source, target, float(max_distance), np.asarray(init) if init is not None else np.eye(4),
        o3d.pipelines.registration.TransformationEstimationPointToPlane(),
        o3d.pipelines.registration.ICPConvergenceCriteria(max_iteration=int(max_iter)))


def _run_fpfh_ransac(source, target, o3d, voxel, max_distance, max_iter=40000, ransac_n=3):
    radius = max(float(voxel) * 2.5, 0.1)
    source.estimate_normals(search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=radius, max_nn=30))
    target.estimate_normals(search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=radius, max_nn=30))
    src_f = o3d.pipelines.registration.compute_fpfh_feature(
        source, o3d.geometry.KDTreeSearchParamHybrid(radius=radius, max_nn=100))
    tgt_f = o3d.pipelines.registration.compute_fpfh_feature(
        target, o3d.geometry.KDTreeSearchParamHybrid(radius=radius, max_nn=100))
    result = o3d.pipelines.registration.registration_ransac_based_on_feature_matching(
        source, target, src_f, tgt_f, True, float(max_distance),
        o3d.pipelines.registration.TransformationEstimationPointToPoint(False),
        int(ransac_n),
        [o3d.pipelines.registration.CorrespondenceCheckerBasedOnEdgeLength(0.9),
         o3d.pipelines.registration.CorrespondenceCheckerBasedOnDistance(float(max_distance))],
        o3d.pipelines.registration.RANSACConvergenceCriteria(int(max_iter), 0.999))
    # Local refinement; retain the global result if refinement is worse.
    try:
        refined = _run_icp(source, target, o3d, max_distance, result.transformation, max_iter=50)
        if refined.fitness >= result.fitness:
            refined.correspondence_set = result.correspondence_set
            return refined
    except Exception:
        pass
    return result


def _result_row(manifest_row, result, source_points, target_points, gt_transform, method):
    row = {
        "id": manifest_row.get("id"),
        "source": manifest_row.get("source"),
        "target": manifest_row.get("target"),
        "method": method,
        "pred_transform": np.asarray(result.transformation).tolist(),
        "gt_transform": gt_transform,
        "pred_correspondences": np.asarray(result.correspondence_set).astype(int).tolist()
        if len(result.correspondence_set) else [],
        "source_points": np.asarray(source_points).tolist(),
        "target_points": np.asarray(target_points).tolist(),
        "open3d_fitness": round(float(result.fitness), 8),
        "open3d_inlier_rmse": round(float(result.inlier_rmse), 8),
        "source_sha256": _sha(manifest_row["source"]),
        "target_sha256": _sha(manifest_row["target"]),
    }
    return row


def _project(points, axis=(0, 1)):
    p = np.asarray(points, dtype=float)
    if len(p) == 0:
        return p
    return p[:, list(axis)]


def _sample(points, limit=1200):
    p = np.asarray(points, dtype=float)
    if len(p) <= limit:
        return p
    idx = np.linspace(0, len(p) - 1, int(limit)).astype(int)
    return p[idx]


def _svg_pair(before_src, before_tgt, after_src, target, title, metrics):
    """Inline SVG with before/after 2D projections of real point clouds."""
    width, height = 720, 300
    all_pts = np.vstack([_sample(before_tgt), _sample(target), _sample(before_src), _sample(after_src)])
    if len(all_pts) == 0:
        return "<p>no points</p>"
    xy = _project(all_pts)
    lo = xy.min(axis=0)
    hi = xy.max(axis=0)
    span = np.maximum(hi - lo, 1e-9)

    def panel(points, ox, color, label):
        p = _sample(points)
        if len(p) == 0:
            return ""
        q = _project(p)
        x = ox + (q[:, 0] - lo[0]) / span[0] * (width / 2 - 30) + 15
        y = height - ((q[:, 1] - lo[1]) / span[1] * (height - 50) + 20)
        dots = "".join('<circle cx="%.1f" cy="%.1f" r="1.2" fill="%s" opacity="0.65"/>' % (a, b, color)
                       for a, b in zip(x, y))
        return '<text x="%d" y="18" font-size="12" fill="#333">%s</text>%s' % (
            ox + 10, html.escape(label), dots)

    left = panel(before_src, 0, "#1f77b4", "before: source (blue) / target (orange)")
    left += panel(before_tgt, 0, "#ff7f0e", "")
    right = panel(after_src, width // 2, "#2ca02c", "after: transformed source (green) / target (orange)")
    right += panel(target, width // 2, "#ff7f0e", "")
    m = ("RRE=%.3f deg · RTE=%.4f · IR=%s · RR=%s" % (
        metrics.get("rotation_error_deg") if metrics.get("rotation_error_deg") is not None else float("nan"),
        metrics.get("translation_error") if metrics.get("translation_error") is not None else float("nan"),
        ("%.4f" % metrics["inlier_ratio"]) if metrics.get("inlier_ratio") is not None else "n/a",
        "yes" if metrics.get("registered") else "no"))
    return ('<div style="margin:16px 0"><h3>%s</h3><svg xmlns="http://www.w3.org/2000/svg" '
            'width="%d" height="%d" viewBox="0 0 %d %d">%s</svg><p class="muted">%s</p></div>' %
            (html.escape(str(title)), width, height, width, height, left + right, html.escape(m)))


def _write_visuals(pairs, results, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    cards = []
    for item in results[:12]:
        source = np.asarray(item.get("_source_points", []), dtype=float)
        target = np.asarray(item.get("_target_points", []), dtype=float)
        T = as_transform(item.get("pred_transform"), "pred_transform")
        after = (T[:3, :3] @ source.T).T + T[:3, 3] if len(source) else source
        cards.append(_svg_pair(source, target, after, target, item.get("id"), item))
    body = "\n".join(cards) or "<p>No real point-cloud pairs were evaluated.</p>"
    page = ("<!doctype html><html><head><meta charset='utf-8'><title>YueJian point-cloud registration</title>"
            "<style>body{font-family:system-ui,sans-serif;margin:24px;background:#fafafa;color:#222}"
            "h1{font-size:22px}.muted{color:#666;font-size:13px}svg{background:#fff;border:1px solid #ddd}</style>"
            "</head><body><h1>YueJian point-cloud registration — real data</h1>"
            "<p class='muted'>Before/after panels are projections of the actual loaded point clouds; "
            "they are not synthetic heatmaps.</p>%s</body></html>" % body)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(page)
    return os.path.join(out_dir, "index.html")


def run_manifest(manifest_path, out_dir, method="fpfh_ransac", voxel_size=0.05,
                 max_correspondence_distance=0.075, max_iter=40000,
                 max_pairs=0, inlier_threshold=0.05, fmr_threshold=0.05,
                 rr_rot_deg=5.0, rr_trans=0.3,
                 official_rr_rmse_m=0.2, units="m", forced_direction=None,
                 force=False):
    if os.path.isdir(out_dir) and os.listdir(out_dir) and not force:
        raise ValueError("output directory is not empty; refusing to overwrite: %s" % out_dir)
    os.makedirs(out_dir, exist_ok=True)
    o3d = None
    result = {"schema": RESULT_SCHEMA, "status": "BLOCKED",
              "reason": "manifest not found", "manifest": manifest_path,
              "metrics": {}}
    if not os.path.isfile(manifest_path):
        result = {"schema": RESULT_SCHEMA, "status": "BLOCKED",
                  "reason": "manifest not found", "manifest": manifest_path}
    else:
        try:
            items = read_manifest(manifest_path)
        except Exception as exc:
            result = {"schema": RESULT_SCHEMA, "status": "BLOCKED", "reason": str(exc),
                      "manifest": manifest_path}
            items = []
        if items:
            try:
                o3d = _open3d()
            except Exception as exc:
                result = {"schema": RESULT_SCHEMA, "status": "BLOCKED", "reason": str(exc),
                          "manifest": manifest_path}
                items = []
            if o3d is not None:
                selected = items[:int(max_pairs)] if max_pairs and int(max_pairs) > 0 else items
                rows = []
                result_rows = []
                started = time.strftime("%Y-%m-%dT%H:%M:%S")
                for index, item in enumerate(selected):
                    src_raw = o3d.io.read_point_cloud(item["source"])
                    tgt_raw = o3d.io.read_point_cloud(item["target"])
                    if src_raw.is_empty() or tgt_raw.is_empty():
                        result_rows.append({"id": item["id"], "status": "error",
                                            "errors": ["EMPTY_POINT_CLOUD"]})
                        continue
                    row_units = str(item.get("units") or units or "m").lower()
                    if row_units not in ("m", "meter", "meters"):
                        result_rows.append({
                            "id": item["id"], "status": "error",
                            "errors": ["UNIT_NOT_METERS: %s; provide meter-scaled points or a separate conversion step" % row_units],
                        })
                        continue
                    src = _prepare(src_raw, o3d, voxel_size)
                    tgt = _prepare(tgt_raw, o3d, voxel_size)
                    src_raw_points = np.asarray(src_raw.points)
                    tgt_raw_points = np.asarray(tgt_raw.points)
                    gt = item.get("gt_transform")
                    gt_list = as_transform(gt, "gt_transform").tolist() if gt is not None else None
                    try:
                        if item.get("pred_transform") is not None:
                            pred = as_transform(item["pred_transform"], "pred_transform")
                            frame = str(item.get("correspondence_frame") or "raw").lower()
                            if frame == "manifest_points":
                                corr_src = item.get("source_points")
                                corr_tgt = item.get("target_points")
                                if corr_src is None or corr_tgt is None:
                                    raise ValueError("correspondence_frame=manifest_points needs source_points/target_points")
                            elif frame == "downsampled":
                                corr_src = np.asarray(src.points)
                                corr_tgt = np.asarray(tgt.points)
                            else:
                                frame = "raw"
                                corr_src = src_raw_points
                                corr_tgt = tgt_raw_points
                            if item.get("pred_correspondences"):
                                corr = item["pred_correspondences"]
                                row_extra = {
                                    "pred_transform": pred.tolist(),
                                    "pred_transform_direction": item.get("pred_transform_direction", "source_to_target"),
                                    "pred_correspondences": corr,
                                    "correspondence_frame": frame,
                                    "source_points": np.asarray(corr_src).tolist(),
                                    "target_points": np.asarray(corr_tgt).tolist(),
                                }
                            else:
                                row_extra = {"pred_transform": pred.tolist(),
                                             "pred_transform_direction": item.get("pred_transform_direction", "source_to_target")}
                            row = {"id": item["id"], "gt_transform": gt_list,
                                   "gt_transform_direction": item.get("gt_transform_direction", "source_to_target"),
                                   "gt_covariance": item.get("gt_covariance"),
                                   **row_extra}
                            row["method"] = "provided"
                        else:
                            if method == "icp":
                                init = item.get("init_transform")
                                reg = _run_icp(src, tgt, o3d, max_correspondence_distance,
                                               as_transform(init, "init_transform") if init is not None else np.eye(4),
                                               max_iter=min(int(max_iter), 200))
                            else:
                                reg = _run_fpfh_ransac(src, tgt, o3d, voxel_size,
                                                       max_correspondence_distance,
                                                       max_iter=max_iter)
                            row = _result_row(item, reg, src.points, tgt.points, gt_list, method)
                            row["correspondence_frame"] = "downsampled"
                            row["gt_transform_direction"] = item.get("gt_transform_direction", "source_to_target")
                            row["gt_covariance"] = item.get("gt_covariance")
                        # evaluate_pair consumes the geometric point arrays; remove them
                        # from the written row after metrics are computed.
                        item_out = evaluate_pair(row, inlier_threshold=inlier_threshold,
                                                 fmr_threshold=fmr_threshold,
                                                 rr_rot_deg=rr_rot_deg, rr_trans=rr_trans,
                                                 official_rr_rmse_m=official_rr_rmse_m)
                        item_out["_source_points"] = np.asarray(src.points).tolist()
                        item_out["_target_points"] = np.asarray(tgt.points).tolist()
                        item_out["source"] = item["source"]
                        item_out["target"] = item["target"]
                        item_out["source_sha256"] = _sha(item["source"])
                        item_out["target_sha256"] = _sha(item["target"])
                        if "open3d_fitness" in row:
                            item_out["open3d_fitness"] = row["open3d_fitness"]
                            item_out["open3d_inlier_rmse"] = row["open3d_inlier_rmse"]
                        rows.append(item_out)
                        result_rows.append({k: v for k, v in item_out.items()
                                            if not k.startswith("_")})
                    except Exception as exc:
                        result_rows.append({"id": item["id"], "status": "error", "errors": [str(exc)]})
                metrics = evaluate_rows(rows, inlier_threshold=inlier_threshold,
                                        fmr_threshold=fmr_threshold, rr_rot_deg=rr_rot_deg,
                                        rr_trans=rr_trans, official_rr_rmse_m=official_rr_rmse_m,
                                        rows_are_evaluated=True)
                result = {
                    "schema": RESULT_SCHEMA, "status": "PASS" if rows else "BLOCKED",
                    "manifest": os.path.abspath(manifest_path),
                    "manifest_sha256": _sha(manifest_path),
                    "method": method, "voxel_size": voxel_size,
                    "max_correspondence_distance": max_correspondence_distance,
                    "max_iter": int(max_iter), "units": units,
                    "official_rr_rmse_m": float(official_rr_rmse_m),
                    "n_expected_pairs": len(items), "n_processed_pairs": len(selected),
                    "subset": bool(max_pairs and int(max_pairs) > 0 and len(selected) < len(items)),
                    "started_at": started, "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "metrics": metrics, "rows": result_rows,
                    "no_synthetic_data": True,
                }
                if rows:
                    visual = _write_visuals(rows, rows, os.path.join(out_dir, "visuals"))
                    result["visual_html"] = visual
                with open(os.path.join(out_dir, "metrics.json"), "w", encoding="utf-8", newline="\n") as fh:
                    json.dump(metrics, fh, ensure_ascii=False, indent=2)
                    fh.write("\n")
                with open(os.path.join(out_dir, "predictions.jsonl"), "w", encoding="utf-8", newline="\n") as fh:
                    for row in result_rows:
                        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                with open(os.path.join(out_dir, "run.json"), "w", encoding="utf-8", newline="\n") as fh:
                    json.dump(result, fh, ensure_ascii=False, indent=2)
                    fh.write("\n")
                with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8", newline="\n") as fh:
                    fh.write("# Point-cloud registration\n\n")
                    fh.write("- status: `%s`\n- method: `%s`\n- expected pairs: `%s`\n- processed: `%s`\n\n" %
                             (result["status"], method, len(items), len(selected)))
                    fh.write("```json\n%s\n```\n" % json.dumps(metrics, ensure_ascii=False, indent=2))
    if not result.get("metrics"):
        metrics = {"rows": [], "n": 0, "inlier_ratio": None, "feature_matching_recall": None,
                   "rotation_error_deg": None, "translation_error": None,
                   "registration_recall": None, "rmse": None,
                   "denominator": {"n_pairs_total": 0, "n_with_gt_transform": 0,
                                   "n_with_pred_transform": 0, "n_with_pred_correspondences": 0,
                                   "n_missing_correspondences": 0, "n_processed": 0, "n_excluded": 0},
                   "failure_counts": {}, "fmr": {"full": None, "valid_only": None,
                                                "denominator_full": 0, "denominator_valid": 0,
                                                "missing_as_failure": True},
                   "official_registration_recall": {"value": None, "status": "NO_PAIRS"}}
        result["metrics"] = metrics
        with open(os.path.join(out_dir, "metrics.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(metrics, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        with open(os.path.join(out_dir, "run.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description="Real PCD/PLY point-cloud registration (CPU)")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--method", choices=("icp", "fpfh_ransac"), default="fpfh_ransac")
    ap.add_argument("--voxel-size", type=float, default=0.05)
    ap.add_argument("--max-correspondence-distance", type=float, default=0.075)
    ap.add_argument("--max-iter", type=int, default=40000)
    ap.add_argument("--max-pairs", type=int, default=0)
    ap.add_argument("--inlier-threshold-m", type=float, default=0.05)
    ap.add_argument("--fmr-threshold", type=float, default=0.05)
    ap.add_argument("--recall-rot-deg", type=float, default=5.0)
    ap.add_argument("--recall-trans-m", type=float, default=0.3)
    ap.add_argument("--official-rr-rmse", type=float, default=0.2)
    ap.add_argument("--units", choices=("m", "cm", "mm"), default="m",
                    help="point-cloud units; only meters are evaluated directly")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    result = run_manifest(args.manifest, args.out, method=args.method, voxel_size=args.voxel_size,
                          max_correspondence_distance=args.max_correspondence_distance,
                          max_iter=args.max_iter, max_pairs=args.max_pairs,
                          inlier_threshold=args.inlier_threshold_m, fmr_threshold=args.fmr_threshold,
                          rr_rot_deg=args.recall_rot_deg, rr_trans=args.recall_trans_m,
                          official_rr_rmse_m=args.official_rr_rmse, units=args.units,
                          force=args.force)
    print(json.dumps({k: result.get(k) for k in ("status", "n_expected_pairs", "n_processed_pairs",
                                                  "metrics", "visual_html")},
                     ensure_ascii=False, indent=2))
    return 0 if result.get("status") == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
