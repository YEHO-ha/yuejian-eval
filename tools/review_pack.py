"""Build a review pack: one offline document that says what is measured, how, and what is still unverified.

Why this exists: every demo and every competition submission is tempted to round "we built the tooling" up into
"we achieved the capability". This pack is the opposite: it computes the numbers it can compute, prints the
command that reproduces them, and puts an explicit **unverified inventory** next to them, so the honest boundary
travels with the artifact instead of living in someone's head.

Sections:
  1. service routing   - coverage / accuracy / human queue on a probability dump (service_pipeline)
  2. pilot status      - blind annotation packet on disk, leak check, and the 80-item kappa plan
  3. audit status      - difficulty grading verdict and label-noise suspect precision, if reports are supplied
  4. unverified list   - hard-coded project truths that are NOT achieved (kept as data, not prose)
  5. reproduce         - the exact commands behind every number above

Usage:
  python tools/review_pack.py --probs examples/stress_tasks/probs600.jsonl \\
      --data examples/stress_tasks/task_pairs_600.jsonl --pilot pilot/ \\
      --subjects app --out-dir review/
"""
import argparse
import datetime
import json
import os


# Facts that are true about this project *because they are measured or because they are still missing*.
# Anything not in this table must not be claimed in a demo. Keep it data so a test can guard it.
UNVERIFIED = [
    {"item": "专家金标（G5）", "status": "空白", "why": "没有任何真实专家完成双盲标注；W23/W24 只交付流程与盲包"},
    {"item": "粤语三态正式合格", "status": "0", "why": "无自然粤语三态金标；粤语仅 legal 二分类有数据"},
    {"item": "自然域 R09", "status": "BLOCKED", "why": "自然域数据未就绪，任何自然数据准确率都不可宣称"},
    {"item": "超过原生大模型", "status": "不得宣称", "why": "只在三态证据关系任务上有专项模型，无通用能力对比"},
    {"item": "已发布到 PyPI", "status": "否", "why": "软件仓私有，仅 wheel 分发"},
    {"item": "macOS 验证", "status": "未验证", "why": "无可用机器，只验过 Windows 3.12 与 Ubuntu 3.10"},
]

FALSIFIED = [
    "形态增强", "reliance-margin", "分形态阈值", "推理侧配对+聚合", "配对训练 g32",
    "槽位旗标排序", "W20 数字一致性正例", "W21 数字旗标事后规则", "W25 难度分层/单信号排序",
]


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _routing(probs, conf_min=0.90, margin_min=0.50):
    import service_pipeline as sp
    rep = sp.run(probs, conf_min=conf_min, margin_min=margin_min)
    return {"n": rep["n"], "model_acc": rep.get("model_acc"),
            "auto_n": rep["auto"]["auto_n"], "coverage": round(rep["auto"]["coverage"], 4),
            "auto_acc": rep["auto"].get("auto_acc"), "human_n": rep["human_n"],
            "conf_min": conf_min, "margin_min": margin_min}


def _pilot(pilot_dir):
    if not pilot_dir or not os.path.isdir(pilot_dir):
        return {"present": False, "note": "no pilot packet supplied"}
    items = os.path.join(pilot_dir, "pilot_items.jsonl")
    key = os.path.join(pilot_dir, "pilot_key.json")
    out = {"present": os.path.exists(items), "items": items, "key_present": os.path.exists(key)}
    if os.path.exists(items):
        import pilot_pack as pp
        chk = pp.check_items(items)
        out["n"] = chk["n"]
        out["blind"] = chk["clean"]
    out["kappa_plan"] = "80 条下限：κ≈0.70 时 95% CI 半宽 ±0.099（n=30 只有 ±0.159）"
    out["annotated"] = False
    out["note"] = "packet built, no annotation returned yet - G5 stays blank"
    return out


def _xling(specs, conf_min=0.90, margin_min=0.50):
    """Cross-language table: one row per language/slice, so a Chinese-validated threshold cannot pose as universal."""
    import service_pipeline as sp
    out = []
    for spec in specs:
        name, _, path = spec.partition("=")
        if not path:
            continue
        rows = _load(path)
        rep = sp.run(rows, conf_min=conf_min, margin_min=margin_min)
        n = len(rows)
        bin_tot = bin_ok = insuff = 0
        for r in rows:
            order, probs = r.get("order"), r.get("probs")
            if not probs:
                continue
            top = max(range(len(probs)), key=lambda i: probs[i])
            pred, gold = order[top], r.get("gold")
            if pred == "insufficient":
                insuff += 1
                continue
            if gold == "insufficient":
                continue                      # W18: drop 3-class gold from a binary projection
            bin_tot += 1
            if pred == gold:
                bin_ok += 1
        out.append({"name": name, "n": n, "model_acc": rep.get("model_acc"),
                    "predicted_insufficient": insuff,
                    "binary_coverage": round(bin_tot / n, 4) if n else None,
                    "binary_accuracy": round(bin_ok / bin_tot, 4) if bin_tot else None,
                    "auto_n": rep["auto"]["auto_n"], "auto_coverage": round(rep["auto"]["coverage"], 4),
                    "auto_acc": rep["auto"].get("auto_acc"), "conf_min": conf_min})
    return out


def _audit(audit_json):
    if not audit_json or not os.path.exists(audit_json):
        return {"present": False}
    with open(audit_json, encoding="utf-8-sig") as fh:
        d = json.load(fh)
    return {"present": True, "monotone": d.get("monotone_decline"), "spread_pp": d.get("spread_pp"),
            "verdict": d.get("verdict"), "tiers": d.get("tiers")}


def build(probs_path=None, data_path=None, pilot_dir=None, audit_json=None, subjects=None,
          conf_min=0.90, margin_min=0.50, xling=None):
    pack = {"generated": datetime.date.today().isoformat(), "subjects": subjects or [],
            "sections": {}, "unverified": UNVERIFIED, "falsified_mechanisms": FALSIFIED}
    if probs_path:
        pack["sections"]["routing"] = _routing(_load(probs_path), conf_min, margin_min)
    pack["sections"]["pilot"] = _pilot(pilot_dir)
    pack["sections"]["audit"] = _audit(audit_json)
    if xling:
        pack["sections"]["xling"] = _xling(xling, conf_min, margin_min)
    cmds = []
    if probs_path:
        cmds.append("python tools/service_pipeline.py --probs %s --conf %.2f --margin %.2f" % (probs_path, conf_min, margin_min))
    if pilot_dir:
        cmds.append("python tools/pilot_pack.py check --items %s/pilot_items.jsonl" % pilot_dir.rstrip("/\\"))
    if data_path:
        cmds.append("python tools/difficulty.py grade %s --probs %s" % (data_path, probs_path or "<probs>"))
    cmds.append("python -m unittest discover -p \"test_*.py\"")
    cmds.append("python -m yuejian_tools.smoke_ci")
    pack["reproduce"] = cmds
    return pack


def to_html(pack):
    r = pack["sections"].get("routing")
    rows = []
    if r:
        rows += [["样本", r["n"]], ["模型直接准确率", r["model_acc"]],
                 ["自动归档条数", r["auto_n"]], ["自动归档覆盖", "%.1f%%" % (r["coverage"] * 100)],
                 ["自动归档准确率", r["auto_acc"]], ["人工复核条数", r["human_n"]]]
    p = pack["sections"]["pilot"]
    prow = [["盲包是否存在", "是" if p.get("present") else "否"],
            ["条数", p.get("n", "-")], ["泄漏检查通过", "是" if p.get("blind") else ("否" if p.get("present") else "-")],
            ["是否已有标注", "否" if not p.get("annotated") else "是"],
            ["抽样量要求", p.get("kappa_plan", "-")]]
    a = pack["sections"]["audit"]
    arow = [["难度分层受支持", "是" if a.get("monotone") else ("否" if a.get("present") else "未提供")],
            ["easy−hard 差", ("%.2fpp" % a["spread_pp"]) if a.get("spread_pp") is not None else "-"],
            ["工具判定", (a.get("verdict") or "-") if a.get("present") else "-"]]

    h = ['<!doctype html><html lang="zh"><head><meta charset="utf-8">',
         '<title>YueJian Eval 评审包</title>',
         '<style>body{font-family:system-ui,sans-serif;margin:24px;max-width:980px}',
         'table{border-collapse:collapse;margin:8px 0 18px}td,th{border:1px solid #bbb;padding:5px 9px;font-size:14px}',
         'th{background:#f2f4f7}h2{margin-top:26px;border-bottom:2px solid #dde}code{background:#f5f5f5;padding:1px 4px}',
         '.warn{background:#fff4e5;border-left:4px solid #e68a00;padding:8px 12px}</style></head><body>']
    h.append("<h1>YueJian Eval 评审包</h1>")
    h.append("<p>生成日期 %s ｜ 主题 %s</p>" % (pack["generated"], "、".join(pack["subjects"]) or "-"))
    h.append('<div class="warn">本文件同时给出<b>已测数字</b>与<b>未达成清单</b>。任何演示/投稿不得超出这两张表。</div>')
    h.append("<h2>1. 服务路由（置信度 + 弃权 + 人工队列）</h2>")
    if rows:
        h.append("<table><tr><th>指标</th><th>数值</th></tr>" + "".join("<tr><td>%s</td><td>%s</td></tr>" % (k, v) for k, v in rows) + "</table>")
    else:
        h.append("<p>未提供概率文件。</p>")
    h.append("<h2>2. 专家标注试点</h2><table><tr><th>项</th><th>值</th></tr>" +
             "".join("<tr><td>%s</td><td>%s</td></tr>" % (k, v) for k, v in prow) + "</table>")
    h.append("<h2>3. 数据审计</h2><table><tr><th>项</th><th>值</th></tr>" +
             "".join("<tr><td>%s</td><td>%s</td></tr>" % (k, v) for k, v in arow) + "</table>")
    xl = pack["sections"].get("xling")
    if xl:
        h.append("<h3>3b. 跨语言切片（阈值须按语言各自标定）</h3>")
        h.append("<table><tr><th>切片</th><th>n</th><th>tristate 准确率</th><th>二分类覆盖</th><th>二分类准确率</th>" +
                 "<th>自动归档</th><th>覆盖</th><th>自动归档准确率</th></tr>" +
                 "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" %
                          (x["name"], x["n"], x["model_acc"], x["binary_coverage"], x["binary_accuracy"],
                           x["auto_n"], "%.1f%%" % (x["auto_coverage"] * 100), x["auto_acc"]) for x in xl) +
                 "</table>")
    h.append("<h2>4. 未达成清单（不得宣称）</h2><table><tr><th>项</th><th>状态</th><th>原因</th></tr>" +
             "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (u["item"], u["status"], u["why"]) for u in pack["unverified"]) +
             "</table>")
    h.append("<h2>5. 已证伪机制（不得重试）</h2><p>" + "、".join(pack["falsified_mechanisms"]) + "</p>")
    h.append("<h2>6. 复现命令</h2><ul>" + "".join("<li><code>%s</code></li>" % c for c in pack["reproduce"]) + "</ul>")
    h.append("</body></html>")
    return "\n".join(h)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build an offline review pack: measured numbers next to the unverified list.")
    ap.add_argument("--probs", default=None)
    ap.add_argument("--data", default=None)
    ap.add_argument("--pilot", default=None)
    ap.add_argument("--audit", default=None, help="difficulty grade JSON report")
    ap.add_argument("--subject", action="append", default=[])
    ap.add_argument("--conf", type=float, default=0.90)
    ap.add_argument("--margin", type=float, default=0.50)
    ap.add_argument("--xling", action="append", default=[], help="NAME=probs.jsonl cross-language slice (repeatable)")
    ap.add_argument("--out-dir", default="review")
    ns = ap.parse_args(argv)
    pack = build(ns.probs, ns.data, ns.pilot, ns.audit, ns.subject, ns.conf, ns.margin, ns.xling)
    os.makedirs(ns.out_dir, exist_ok=True)
    jp = os.path.join(ns.out_dir, "review_pack.json")
    hp = os.path.join(ns.out_dir, "review_pack.html")
    with open(jp, "w", encoding="utf-8") as fh:
        json.dump(pack, fh, ensure_ascii=False, indent=2)
    with open(hp, "w", encoding="utf-8") as fh:
        fh.write(to_html(pack))
    print(json.dumps({"json": jp, "html": hp,
                      "routing": pack["sections"].get("routing"),
                      "pilot_present": pack["sections"]["pilot"].get("present"),
                      "audit_present": pack["sections"]["audit"].get("present"),
                      "xling": [x["name"] for x in pack["sections"].get("xling", [])],
                      "unverified": len(pack["unverified"])}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
