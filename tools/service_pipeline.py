"""End-to-end service pipeline: auto-archive -> human review -> sampling QA -> rework estimate.

Executes the SOP in one shot from a probabilities file, and reports what each strategy would
achieve (accept / audit-only / detect-then-rework / full rework). Requires only stdlib.

Row: {"id", "order": [...], "probs": [...], "gold"?: "..."}

Usage:
  python tools/service_pipeline.py --probs probs.jsonl [--conf 0.9 --margin 0.5] [--out report.json]
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from annotate_kit import auto_archive  # noqa: E402
from audit_plan import plan as audit_plan  # noqa: E402


def _rank(row):
    order, probs = row.get("order"), row.get("probs")
    if not order or not probs or len(order) != len(probs):
        return None
    return sorted(zip(order, probs), key=lambda kv: kv[1], reverse=True)


def run(rows, conf_min=0.9, margin_min=0.5, assumed_err=None):
    rep = auto_archive(rows, conf_min, margin_min)
    auto_ids, human_ids = set(rep["auto"]), set(rep["human"])
    auto = [r for r in rows if r.get("id") in auto_ids]
    labeled = [r for r in rows if r.get("gold")]

    def ok(r):
        rk = _rank(r)
        return bool(rk) and rk[0][0] == r["gold"]

    out = {"n": len(rows), "auto": rep["stats"], "human_n": len(human_ids)}
    if not labeled:
        out["note"] = "no gold labels: only split + audit plan"
        out["audit"] = audit_plan(len(auto), assumed_err or 0.0)
        return out

    total_ok = sum(1 for r in labeled if ok(r))
    out["model_acc"] = round(total_ok / len(labeled), 4)
    auto_err = sum(1 for r in auto if not ok(r))
    err_rate = auto_err / len(auto) if auto else 0.0
    out["auto"].update({"err_n": auto_err, "err_rate": round(err_rate, 4)})

    ap = audit_plan(len(auto), err_rate if assumed_err is None else assumed_err)
    out["audit"] = ap

    k = ap.get("audit_n_for_detection") or 0
    p_detect = 1 - (1 - err_rate) ** k if 0 < err_rate < 1 and k else 0.0
    full_rework = (total_ok + auto_err) / len(labeled)
    out["strategies"] = {
        "accept_as_is": round(total_ok / len(labeled), 4),
        "audit_only": round((total_ok + err_rate * k) / len(labeled), 4),
        "detect_then_rework": round(p_detect * full_rework + (1 - p_detect) * (total_ok / len(labeled)), 4),
        "full_rework": round(full_rework, 4),
        "p_detect": round(p_detect, 4),
    }
    return out


def to_spec(rep, title="服务流水线报告"):
    """Build an offline HTML report spec (see report_html) from a pipeline result."""
    a = rep["auto"]
    blocks = [
        {"type": "text", "text": "样本 %d 条；模型直接准确率 %s；自动归档 %d 条（覆盖 %.1f%%，准确率 %s）；人工复核 %d 条。" % (
            rep["n"], rep.get("model_acc"), a["auto_n"], a["coverage"] * 100,
            a.get("auto_acc"), rep["human_n"])},
        {"type": "table", "title": "自动归档与抽检", "columns": ["指标", "数值"], "rows": [
            ["自动归档条数", str(a["auto_n"])],
            ["覆盖", "%.1f%%" % (a["coverage"] * 100)],
            ["自动归档准确率", str(a.get("auto_acc"))],
            ["自动归档错误率", str(a.get("err_rate"))],
            ["95% 检出所需抽检", str(rep.get("audit", {}).get("audit_n_for_detection"))],
        ]},
    ]
    s = rep.get("strategies")
    if s:
        blocks.append({"type": "bars", "title": "各策略期望准确率",
                       "data": {"直接采信": s["accept_as_is"], "只修抽检": s["audit_only"],
                                "抽检→整批重审": s["detect_then_rework"], "整批重审": s["full_rework"]}})
    return {"title": title, "subtitle": "自动归档 / 人工复核 / 抽检 / 重审 一条流水线（离线渲染）", "blocks": blocks}


def _load(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="End-to-end auto-archive/human-review/audit pipeline.")
    ap.add_argument("--probs", required=True)
    ap.add_argument("--conf", type=float, default=0.9)
    ap.add_argument("--margin", type=float, default=0.5)
    ap.add_argument("--assumed-err", type=float)
    ap.add_argument("--out")
    ap.add_argument("--html", help="also render an offline HTML report to this path")
    a = ap.parse_args(argv)
    rep = run(_load(a.probs), a.conf, a.margin, a.assumed_err)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if a.html:
        from report_html import write_report
        write_report(to_spec(rep), a.html)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
