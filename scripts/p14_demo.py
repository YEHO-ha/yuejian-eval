# -*- coding: utf-8 -*-
"""Prepare a reproducible P14 demo workspace for the real Chrome acceptance."""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent import p14_workspace, workbench_service  # noqa: E402


ROWS = [
    {"id": "1", "claim": "某市2023年地区生产总值同比增长6.8%。", "evidence": "统计公报显示，某市2023年地区生产总值同比增长6.8%。", "gold": "supports", "source": "demo"},
    {"id": "1", "claim": "某市2023年地区生产总值同比增长6.8%。", "evidence": "统计公报显示，某市2023年地区生产总值同比增长6.8%。", "gold": "supports", "source": "demo"},
    {"id": "2", "claim": "某公司2024年一季度营收增长12%。", "evidence": "", "gold": "refutes", "source": "demo"},
    {"id": "3", "claim": "同一段声明用于标签冲突检查。", "evidence": "同一段证据文本，长度足够用于近似重复检测。", "gold": "supports", "source": "demo"},
    {"id": "4", "claim": "同一段声明用于标签冲突检查。", "evidence": "同一段证据文本，长度足够用于近似重复检测。", "gold": "refutes", "source": "demo"},
    {"id": "5", "claim": "某研究院2022年发布报告称样本量约为1200人。", "evidence": "研究院2022年报告显示样本量约为1200人。", "gold": "supports", "source": "demo"},
    {"id": "6", "claim": "某研究院2022年发布报告称样本量约为1200人。", "evidence": "研究院2022年报告显示样本量约为1500人。", "gold": "refutes", "source": "demo"},
    {"id": "7", "claim": "该产品在全部地区均已上线。", "evidence": "该产品目前仅在部分地区上线。", "gold": "refutes", "source": "demo"},
    {"id": "8", "claim": "该项目于2021年启动。", "evidence": "该项目于2021年正式启动。", "gold": "supports", "source": "demo"},
    {"id": "9", "claim": "除特殊地区外，该政策适用于全省。", "evidence": "该政策适用于全省，特殊地区另行规定。", "gold": "supports", "source": "demo"},
    {"id": "10", "claim": "该指标同比下降3.2个百分点。", "evidence": "该指标同比下降3.2个百分点。", "gold": "supports", "source": "demo"},
    {"id": "11", "claim": "会议于3月15日举行。", "evidence": "会议于3月16日举行。", "gold": "refutes", "source": "demo"},
]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--config", required=True)
    args = ap.parse_args(argv)
    workspace = os.path.abspath(args.workspace)
    os.environ["YJ_WORKSPACE"] = workspace
    os.makedirs(workspace, exist_ok=True)
    data = os.path.join(workspace, "demo_source.jsonl")
    with open(data, "w", encoding="utf-8", newline="\n") as fh:
        for row in ROWS:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    cfg = {"models": {}, "datasets": {}, "allowed_roots": [os.path.dirname(data)],
           "data_roots": [os.path.dirname(data)], "runs_root": os.path.join(workspace, "legacy_runs")}
    os.makedirs(os.path.dirname(args.config) or ".", exist_ok=True)
    with open(args.config, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)
    ds = p14_workspace.register_dataset("demo", source_path=data)
    pred_a = []
    pred_b = []
    for row in ROWS:
        rid = row["id"]
        pred_a.append({"id": rid, "prediction": row["gold"], "confidence": 0.91})
        wrong = "refutes" if row["gold"] == "supports" else "supports"
        pred_b.append({"id": rid, "prediction": wrong if rid in ("1", "2", "5", "7", "11") else row["gold"],
                       "confidence": 0.96})
    p_a = os.path.join(workspace, "pred_a.jsonl")
    p_b = os.path.join(workspace, "pred_b.jsonl")
    for path, rows in ((p_a, pred_a), (p_b, pred_b)):
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    r_a = p14_workspace.register_predictions("pred_a", "demo", source_path=p_a, model_name="DemoModelA")
    r_b = p14_workspace.register_predictions("pred_b", "demo", source_path=p_b, model_name="DemoModelB")
    run_a = workbench_service.create_prediction_run("pred_a", model_name="DemoModelA")
    run_b = workbench_service.create_prediction_run("pred_b", model_name="DemoModelB")
    out = {"workspace": workspace, "config": os.path.abspath(args.config),
           "dataset": ds["alias"], "dataset_path": ds["path"],
           "predictions": [r_a["alias"], r_b["alias"]],
           "runs": [run_a["run_dir"], run_b["run_dir"]],
           "run_a": run_a["record"]["metrics"], "run_b": run_b["record"]["metrics"]}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
