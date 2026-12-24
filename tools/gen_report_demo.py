"""Dev-only generator for the offline report demo spec. Import-safe (no work at import time).

    python -m yuejian_tools.gen_report_demo      # after install, if the inputs exist
    python tools/gen_report_demo.py              # from the source checkout
"""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]   # <repo>/yuejian-eval


def main(sw=None, out_dir=None):
    sw = Path(sw) if sw else ROOT
    out_dir = Path(out_dir) if out_dir else (sw / "examples" / "report_demo")
    bal = json.load(open(os.path.join(sw, "examples", "stress_balanced_real", "report_balanced.json"), encoding="utf-8-sig"))
    reg = json.load(open(os.path.join(sw, "examples", "regionsel", "regression_rule_vs_first.json"), encoding="utf-8-sig"))

    rows = []
    for lab in bal["per_label"]:
        m = bal["per_label"][lab]
        rows.append([lab, m.get("precision"), m.get("recall"), m.get("f1")])

    spec = {
        "title": "YUEJIAN Eval — 离线报告示例",
        "subtitle": "均衡证据压力测试 + 版本回归（真实 g05 v4 D40K dev）",
        "blocks": [
            {"type": "text", "title": "结论", "text":
                "均衡压力集 macro-F1 %.4f（imbalanced=%s）；版本回归 baseline %.4f → new %.4f（fixed=%d / regressed=%d）。" % (
                    bal["macro_F1"], bal["imbalanced"], reg["base_acc"], reg["new_acc"],
                    reg["transitions"]["fixed"], reg["transitions"]["regressed"])},
            {"type": "bars", "title": "均衡压力集 per-label F1", "max": 1.0,
                "data": {lab: bal["per_label"][lab].get("f1", 0) for lab in bal["per_label"]}},
            {"type": "table", "title": "per-label P/R/F1", "columns": ["label", "precision", "recall", "f1"], "rows": rows},
            {"type": "bars", "title": "版本回归 accuracy", "max": 1.0,
                "data": {"baseline(first)": reg["base_acc"], "new(rule)": reg["new_acc"]}},
            {"type": "table", "title": "版本回归转移", "columns": ["metric", "value"],
                "rows": [["n", reg["n"]], ["fixed", reg["transitions"]["fixed"]],
                         ["regressed", reg["transitions"]["regressed"]],
                         ["persistent", reg["transitions"].get("persistent")]]},
        ],
    }
    os.makedirs(out_dir, exist_ok=True)
    json.dump(spec, open(os.path.join(out_dir, "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("spec written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
