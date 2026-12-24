"""Review bundle: one command that produces the whole offline evidence pack a reviewer asks for.

Before this, producing a submission-ready folder meant running service_pipeline, review_pack and scenario_sheet in
three steps and hand-writing an index. Now `python tools/service_pipeline.py --probs P --meta M --bundle DIR` writes
DIR/index.html plus the two sheet pages, all offline, with the numbers agreeing by construction because they come
from a single probability dump.

Layout written:
  INDEX.html            headline numbers + links + reproduce commands (this module)
  review_pack.html/.json  measured numbers next to the must-not-claim list (tools/review_pack.py)
  scenario_sheet.html/.json  per-shape accuracy, reliability, confusion, human queue (tools/scenario_sheet.py)
  pipeline.json         the raw service_pipeline report
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _index_html(headline, links, reproduce, out_dir):
    rows = "".join('<tr><td>%s</td><td>%s</td></tr>' % (k, v) for k, v in headline)
    lk = "".join('<li><a href="%s">%s</a> — %s</li>' % (href, name, desc) for href, name, desc in links)
    cmds = "".join("<li><code>%s</code></li>" % c for c in reproduce)
    return ("<!doctype html><html lang=\"zh\"><head><meta charset=\"utf-8\"><title>评审包索引</title>"
            "<style>body{font-family:system-ui,sans-serif;margin:24px;max-width:900px}"
            "table{border-collapse:collapse;margin:8px 0 16px}td,th{border:1px solid #bbb;padding:5px 9px;font-size:14px}"
            "th{background:#f2f4f7}h2{margin-top:24px;border-bottom:2px solid #dde}"
            ".warn{background:#fff4e5;border-left:4px solid #e68a00;padding:8px 12px}</style></head><body>"
            "<h1>粤鉴AI 评审包索引</h1><p>生成于 %s</p>"
            '<div class="warn">本目录内所有页面离线可开（无外链、无脚本）。'
            "同一份概率文件出数，故各页数字一致；口径差异见各页说明。</div>"
            "<h2>1. 关键数字</h2><table><tr><th>指标</th><th>值</th></tr>%s</table>"
            "<h2>2. 页面</h2><ul>%s</ul>"
            "<h2>3. 复现命令</h2><ul>%s</ul>"
            "</body></html>" % (datetime.date.today().isoformat(), rows, lk, cmds))


def build_bundle(probs_path, out_dir, meta_path=None, data_path=None, pilot_dir=None, audit_json=None,
                 xling=None, subjects=None, conf=0.90, margin=0.50, mode="argmax", title="粤鉴AI 评审包"):
    import service_pipeline as sp
    import review_pack as rp
    import scenario_sheet as ss

    os.makedirs(out_dir, exist_ok=True)
    rows = _load(probs_path)
    rep = sp.run(rows, conf_min=conf, margin_min=margin)
    with open(os.path.join(out_dir, "pipeline.json"), "w", encoding="utf-8") as fh:
        json.dump(rep, fh, ensure_ascii=False, indent=2)

    # review pack: measured numbers beside the must-not-claim list
    pack = rp.build(probs_path=probs_path, data_path=data_path, pilot_dir=pilot_dir, audit_json=audit_json,
                    subjects=subjects, conf_min=conf, margin_min=margin, xling=xling)
    with open(os.path.join(out_dir, "review_pack.json"), "w", encoding="utf-8") as fh:
        json.dump(pack, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "review_pack.html"), "w", encoding="utf-8") as fh:
        fh.write(rp.to_html(pack))

    # scenario sheet: per-shape + reliability + queue (abstentions excluded from the auto-file band)
    sheet = ss.run(probs_path, meta_path, conf, margin, out_dir, title=title)

    headline = [("样本", rep["n"]), ("模型直接准确率", rep.get("model_acc")),
                ("自动归档条数（含弃权口径）", rep["auto"]["auto_n"]),
                ("自动归档覆盖", "%.2f%%" % (rep["auto"]["coverage"] * 100)),
                ("自动归档准确率", rep["auto"].get("auto_acc")),
                ("人工复核条数", rep["human_n"]),
                ("自动归档（排除弃权口径）", "%d 条 / %.2f%% @ %s"
                 % (sheet["n"] and int(round((sheet["coverage"] or 0) * sheet["n"])), (sheet["coverage"] or 0) * 100,
                    sheet["auto_acc"])),
                ("ECE", sheet["ece"]),
                ("未达成清单条数", len(pack["unverified"])),
                ("已证伪机制条数", len(pack["falsified_mechanisms"]))]
    links = [("review_pack.html", "评审包", "已测数字 + 不得宣称清单"),
             ("scenario_sheet.html", "场景可视化", "各场景准确率 / 可靠度 / 混淆 / 人工队列"),
             ("pipeline.json", "服务流水线原始报告", "coverage-accuracy 明细")]
    reproduce = ["python tools/service_pipeline.py --probs %s --conf %.2f --margin %.2f --bundle <DIR>"
                 % (probs_path, conf, margin),
                 "python tools/review_pack.py --probs %s --out-dir <DIR>" % probs_path,
                 "python tools/scenario_sheet.py --probs %s%s --conf %.2f --out <DIR>"
                 % (probs_path, (" --meta " + meta_path) if meta_path else "", conf),
                 "python -m yuejian_tools.smoke_ci"]
    idx = os.path.join(out_dir, "index.html")
    with open(idx, "w", encoding="utf-8") as fh:
        fh.write(_index_html(headline, links, reproduce, out_dir))
    return {"index": idx, "review_pack": os.path.join(out_dir, "review_pack.html"),
            "scenario_sheet": sheet["html"], "pipeline": os.path.join(out_dir, "pipeline.json"),
            "n": rep["n"], "model_acc": rep.get("model_acc"),
            "auto_n": rep["auto"]["auto_n"], "coverage": round(rep["auto"]["coverage"], 4),
            "auto_acc": rep["auto"].get("auto_acc"),
            "sheet_coverage": sheet["coverage"], "sheet_auto_acc": sheet["auto_acc"], "ece": sheet["ece"]}
