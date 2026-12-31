# -*- coding: utf-8 -*-
"""Build a point-cloud pair manifest from the official 3DMatch evaluation files.

The official `gt.log` contains groups of five lines:
  <source_id> <target_id> <something>
  four rows of a 4x4 ground-truth transform.

The script verifies that source/target PLY files exist and writes a manifest
that agent.pointcloud_eval can consume.  It does not modify the source data.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def _matrix_lines(lines, start):
    matrix = []
    for row in lines[start:start + 4]:
        parts = row.replace(",", " ").split()
        if len(parts) != 4:
            raise ValueError("expected 4 values in matrix row, got %r" % row)
        matrix.append([float(x) for x in parts])
    if len(matrix) != 4:
        raise ValueError("truncated 4x4 matrix")
    return matrix


def parse_gt_log(path):
    with open(path, encoding="utf-8-sig") as fh:
        lines = [line.rstrip("\n\r") for line in fh if line.strip()]
    pairs = []
    i = 0
    while i < len(lines):
        head = lines[i].split()
        if len(head) < 2 or not head[0].lstrip("-").isdigit() or not head[1].lstrip("-").isdigit():
            i += 1
            continue
        if i + 4 >= len(lines):
            break
        matrix = _matrix_lines(lines, i + 1)
        pairs.append({"source_id": int(head[0]), "target_id": int(head[1]),
                      "gt_transform": matrix, "raw_header": lines[i]})
        i += 5
    return pairs


def find_scene_root(scene_dir):
    scene_dir = Path(scene_dir)
    candidates = sorted(scene_dir.rglob("cloud_bin_0.ply"))
    if not candidates:
        raise FileNotFoundError("cloud_bin_0.ply not found under %s" % scene_dir)
    return candidates[0].parent


def find_gt_log(eval_dir):
    eval_dir = Path(eval_dir)
    candidates = sorted(eval_dir.rglob("gt.log"))
    if not candidates:
        raise FileNotFoundError("gt.log not found under %s" % eval_dir)
    return candidates[0]


def find_gt_info(eval_dir):
    eval_dir = Path(eval_dir)
    candidates = sorted(eval_dir.rglob("gt.info"))
    return candidates[0] if candidates else None


def parse_gt_info(path):
    """Parse the 3DMatch 6x6 covariance blocks keyed by (source, target)."""
    if not path or not Path(path).is_file():
        return {}
    lines = [line.rstrip("\n\r") for line in Path(path).read_text(encoding="utf-8-sig").splitlines()
             if line.strip()]
    out = {}
    i = 0
    while i < len(lines):
        head = lines[i].split()
        if len(head) < 2 or not head[0].lstrip("-").isdigit() or not head[1].lstrip("-").isdigit():
            i += 1
            continue
        if i + 6 >= len(lines):
            break
        try:
            source, target = int(head[0]), int(head[1])
            cov = []
            for row in lines[i + 1:i + 7]:
                vals = [float(x) for x in row.replace(",", " ").split()]
                if len(vals) != 6:
                    raise ValueError("covariance row needs 6 values")
                cov.append(vals)
            out[(source, target)] = cov
        except ValueError:
            # Keep parsing other blocks; an invalid block is reported by absence.
            pass
        i += 7
    return out


def build(scene_dir, eval_dir, out_path, scene_name=None):
    scene_root = find_scene_root(scene_dir)
    gt_log = find_gt_log(eval_dir)
    gt_info = find_gt_info(eval_dir)
    covariance = parse_gt_info(gt_info)
    pairs = parse_gt_log(gt_log)
    name = scene_name or scene_root.name
    rows = []
    missing = []
    for pair in pairs:
        source = scene_root / ("cloud_bin_%d.ply" % pair["source_id"])
        target = scene_root / ("cloud_bin_%d.ply" % pair["target_id"])
        if not source.is_file() or not target.is_file():
            missing.append([pair["source_id"], pair["target_id"]])
            continue
        rows.append({"id": "%s-%d-%d" % (name, pair["source_id"], pair["target_id"]),
                     "scene": name, "source": str(source.resolve()),
                     "target": str(target.resolve()),
                     "gt_transform": pair["gt_transform"],
                     "gt_transform_direction": "source_to_target",
                     "gt_covariance": covariance.get((pair["source_id"], pair["target_id"])),
                     "units": "m",
                     "transform_convention": "source_to_target"})
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    payload = {"scene": name, "gt_log": str(gt_log.resolve()),
               "gt_info": str(gt_info.resolve()) if gt_info else None,
               "scene_root": str(scene_root.resolve()), "expected_pairs": len(pairs),
               "written_pairs": len(rows), "missing_pairs": missing,
               "pairs_with_covariance": sum(1 for row in rows if row.get("gt_covariance")),
               "out": str(out_path.resolve())}
    return payload


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene-dir", required=True)
    ap.add_argument("--eval-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--scene-name")
    args = ap.parse_args(argv)
    result = build(args.scene_dir, args.eval_dir, args.out, args.scene_name)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
