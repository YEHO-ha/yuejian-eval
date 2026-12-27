# -*- coding: utf-8 -*-
"""S4 最小完整工程工作流示例：30 条合规合成工程案例，覆盖成功与关键失败路径。

流程：读取 claim/evidence → 适配器出关系+风险span（此处用确定性 FakeAdapter 演示，
非法输出/后端失败/unknown-span 用真实异常/校验路径触发）→ 标签合法性+概率合法性+
span 偏移校验（复用 shipped labels.decode）→ data audit → 逐例状态与失败记录 →
离线 HTML 报告 + 机器可读 report.json。
仅演示流程，不代表任何真实模型能力；文本全部自撰合成（self-authored-demo），非金标。
"""
import io, os, json, math, sys, contextlib, importlib.util, platform

E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
REPO = os.path.abspath(os.path.join(E, "..", ".."))
ORDER = ["supports", "refutes", "insufficient"]
REQUIRED_CATS = ["clean_supports", "refutes_span", "insufficient", "no_retrieval", "multi_claim",
                 "negation", "conditional", "time", "quantity", "attribution", "long_truncation",
                 "unknown_span", "illegal_output", "backend_failure"]

def load_tool(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(REPO, rel))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
LBL = load_tool("labels", "labels.py")
AUD = load_tool("audit_data", os.path.join("tools", "audit_data.py"))
REP = load_tool("report_html", os.path.join("tools", "report_html.py"))

def version():
    import re
    try:
        txt = io.open(os.path.join(REPO, "pyproject.toml"), encoding="utf-8").read()
        return re.search(r'^version\s*=\s*"([^"]+)"', txt, re.M).group(1)
    except Exception:
        return "unknown"

LONG = ("为落实综合治理要求，相关部门制定了包含多项措施的工作方案：" +
        "一是加强巡查，二是完善台账，三是开展宣传，四是组织抽查，五是建立通报，" +
        "方案经过多轮论证并对各环节作出细化安排，明确了责任分工与时间节点，" +
        "同时对经费保障、人员培训和考核评价作出规定；" * 3 +
        "但经核对，方案仅涵盖前两项措施，其余内容尚在讨论。")

# (id, lang, category, claim, evidence, label, span_token, pred_kind)
CASES = [
 ("zh01","zh","clean_supports","该公司2023年营收同比增长15%。","财报显示，公司2023年度营业收入较上年增长15.2%。","supports",None,"normal"),
 ("en01","en","clean_supports","The policy reduced unemployment by 2 points.","Official data show unemployment fell by 2.0 percentage points after the policy.","supports",None,"normal"),
 ("yue01","yue","clean_supports","呢間公司嘅營業額升咗一成。","公司公布，本年度營業額比去年上升約一成。","supports",None,"normal"),
 ("zh02","zh","clean_supports","该产品通过了国家安全认证。","检测报告显示，该产品已取得国家安全认证证书。","supports",None,"normal"),
 ("zh03","zh","refutes_span","该桥全长10公里。","工程资料显示，该桥全长约6.8公里，并未达到10公里。","refutes","约6.8公里","normal"),
 ("yue02","yue","refutes_span","呢款藥可以完全治好糖尿病。","臨床試驗只顯示有助控制血糖，未有治好嘅證據。","refutes","未有治好嘅證據","normal"),
 ("en02","en","refutes_span","The study proves the drug cures all patients.","The trial reported that the drug helped control symptoms but found no evidence of a cure.","refutes","no evidence of a cure","normal"),
 ("zh04","zh","refutes_span","发布会于下午3点开始。","主办方通知，发布会实际于下午5点开始，晚于原定时间。","refutes","下午5点","normal"),
 ("zh05","zh","insufficient","该项目明年将盈利。","项目方未披露任何财务预测数据。","insufficient",None,"normal"),
 ("yue03","yue","insufficient","呢個建議會令成本下降。","目前未有足夠資料評估成本變化。","insufficient",None,"normal"),
 ("en03","en","insufficient","The merger will create 5000 jobs.","The filing contains no employment projections.","insufficient",None,"normal"),
 ("zh06","zh","no_retrieval","该事件涉及金额巨大。","","insufficient",None,"abstain"),
 ("en04","en","no_retrieval","The incident caused major damage.","","insufficient",None,"abstain"),
 ("zh07","zh","multi_claim","该公司既裁员又降薪。","公司公告称精简人员，但未提及薪酬调整。","refutes","未提及薪酬调整","normal"),
 ("yue04","yue","multi_claim","呢個計劃既加價又減班。","計劃只提及加價，冇提到減班。","refutes","冇提到減班","normal"),
 ("zh08","zh","negation","该药物不会引起嗜睡。","说明书列明，该药物可能引起嗜睡，属常见不良反应。","refutes","可能引起嗜睡","normal"),
 ("en05","en","negation","The device does not require a license.","The manual states a license is required for operation.","refutes","a license is required","normal"),
 ("zh09","zh","conditional","下雨时活动一定取消。","主办方称，仅在暴雨预警时活动才会取消，小雨照常进行。","refutes","仅在暴雨预警时活动才会取消","normal"),
 ("yue05","yue","conditional","有飛就一定可以入場。","主辦方話，要持有效門票先可以入場，並非有飛就得。","refutes","要持有效門票先可以入場","normal"),
 ("zh10","zh","time","合同2022年到期。","合同期限显示，该合同于2024年12月到期。","refutes","2024年12月到期","normal"),
 ("en06","en","time","The law took effect in 2019.","Records show the law took effect in 2021.","refutes","in 2021","normal"),
 ("zh11","zh","quantity","参会人数超过一万人。","组委会通报，实际参会人数约三千人。","refutes","约三千人","normal"),
 ("yue06","yue","quantity","現場有成萬人。","警方估計現場大約二千人。","refutes","大約二千人","normal"),
 ("zh12","zh","attribution","该论文由张教授团队发表。","期刊记录显示，该论文通讯作者为李教授团队。","refutes","李教授团队","normal"),
 ("en07","en","attribution","The report was authored by Dr. Smith.","The report lists Dr. Jones as the lead author.","refutes","Dr. Jones","normal"),
 ("zh13","zh","long_truncation","该方案涵盖全部五项措施。",LONG,"refutes","仅涵盖前两项措施","normal"),
 ("zh14","zh","unknown_span","该路限速60公里。","路牌显示该路段限速40公里。","refutes","40公里","unknown_span"),
 ("en08","en","unknown_span","The speed limit is 60 mph.","The sign shows the limit is 40 mph.","refutes","40 mph","unknown_span"),
 ("zh15","zh","illegal_output","该批次合格。","检测报告显示该批次全部合格。","supports",None,"illegal"),
 ("en09","en","backend_failure","The system is online.","Status page shows the system is online.","supports",None,"backend_fail"),
]

def probs_for(label):
    if label == "supports": return [0.87, 0.08, 0.05]
    if label == "refutes": return [0.07, 0.88, 0.05]
    return [0.06, 0.06, 0.88]

class IllegalProbs(Exception): pass
class BackendError(Exception): pass

def validate_probs(p):
    if not isinstance(p, list) or len(p) != 3: raise IllegalProbs("probs must be length-3 list")
    for x in p:
        if not isinstance(x, (int, float)) or isinstance(x, bool): raise IllegalProbs("non-numeric prob %r" % (x,))
        if not math.isfinite(x): raise IllegalProbs("non-finite prob")
        if x < 0: raise IllegalProbs("negative prob")
    if sum(p) <= 0: raise IllegalProbs("probs sum <= 0")

def find_span(ev, token):
    i = ev.find(token)
    return [i, i + len(token)] if i >= 0 else None

def run_one(case):
    cid, lang, cat, claim, ev, label, token, kind = case
    rec = {"id": cid, "lang": lang, "category": cat, "claim": claim, "evidence_len": len(ev),
           "gold_demo": label, "status": None, "relation": None, "conf": None, "span": None,
           "span_text": None, "reason": None}
    try:
        if kind == "backend_fail":
            raise BackendError("adapter raised: upstream returned HTTP 502")
        if kind == "illegal":
            probs = [-0.2, 0.7]  # malformed: wrong length + negative
            validate_probs(probs)  # raises IllegalProbs
        if kind == "abstain":
            probs = [0.34, 0.33, 0.33]
        else:
            probs = probs_for(label)
            validate_probs(probs)
        rel = LBL.decode(ORDER, probs)
        conf = round(max(probs), 4)
        rec["relation"] = rel; rec["conf"] = conf
        if conf < 0.5:
            rec["status"] = "abstain"; rec["reason"] = "confidence %.2f < 0.5 -> human review" % conf
            return rec
        # span resolution for refutes
        if rel == "refutes" and token:
            if kind == "unknown_span":
                a = max(0, len(ev) - 3); b = a + len(token) + 8  # deliberately invalid
            else:
                sp = find_span(ev, token)
                if sp is None:
                    rec["status"] = "rejected_span"; rec["reason"] = "token not found in evidence"; return rec
                a, b = sp
            ok = (0 <= a < b <= len(ev)) and ev[a:b] == token
            rec["span"] = [a, b]; rec["span_text"] = token
            if not ok:
                rec["status"] = "rejected_span"
                rec["reason"] = "span [%d,%d] out of range/mismatch (got %r)" % (a, b, (ev[a:b] if a < len(ev) else ""))
                return rec
        rec["status"] = "ok"
        return rec
    except IllegalProbs as e:
        rec["status"] = "rejected_illegal"; rec["reason"] = str(e); return rec
    except BackendError as e:
        rec["status"] = "failed_backend"; rec["reason"] = str(e); return rec
    except Exception as e:
        rec["status"] = "failed_backend"; rec["reason"] = "unexpected: %r" % (e,); return rec

def main():
    ver = version()
    results = [run_one(c) for c in CASES]
    # cases.jsonl + audit
    with io.open("cases.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for cid, lang, cat, claim, ev, label, token, kind in CASES:
            f.write(json.dumps({"id": cid, "lang": lang, "category": cat, "claim": claim,
                                "evidence": ev, "label": label, "license": "self-authored-demo",
                                "provenance": "synthetic engineering case, not gold"}, ensure_ascii=False) + "\n")
    try:
        AUD.main(["--data", "cases.jsonl", "--out", "audit.json"])
    except SystemExit:
        pass
    audit = json.load(io.open("audit.json", encoding="utf-8"))
    # metrics over ok (demo accuracy only)
    ok = [r for r in results if r["status"] == "ok"]
    correct = sum(1 for r in ok if r["relation"] == r["gold_demo"])
    stats = {}
    for r in results:
        stats[r["status"]] = stats.get(r["status"], 0) + 1
    succeeded = stats.get("ok", 0) + stats.get("abstain", 0)
    failed = len(results) - succeeded
    langs = {}
    for r in results: langs[r["lang"]] = langs.get(r["lang"], 0) + 1
    cats = {}
    for r in results: cats[r["category"]] = cats.get(r["category"], 0) + 1
    report = {
        "model_version": "SYNTHETIC-DEMO (FakeAdapter; NOT a real model; workflow-only)",
        "workbench_version": ver,
        "n_cases": len(results), "status_counts": stats,
        "succeeded": succeeded, "failed": failed,
        "demo_accuracy_on_ok": round(correct / len(ok), 4) if ok else None,
        "lang_counts": langs, "category_counts": cats,
        "required_categories_present": all(c in cats for c in REQUIRED_CATS),
        "results": results,
    }
    io.open("report.json", "w", encoding="utf-8", newline="\n").write(json.dumps(report, ensure_ascii=False, indent=2))
    # HTML report
    rows = []
    for r in results:
        span = "%d-%d" % (r["span"][0], r["span"][1]) if r["span"] else "-"
        rows.append([r["id"], r["lang"], r["category"], r["status"],
                     r["relation"] or "-", ("%.2f" % r["conf"]) if r["conf"] is not None else "-",
                     span, (r["reason"] or "")[:40]])
    fails = [r for r in results if r["status"] not in ("ok", "abstain")]
    spec = {"title": "YUEJIAN Eval · S4 30 例工程工作流报告（合成演示，非真实模型）",
            "subtitle": "workflow demonstration only; all texts synthetic self-authored; NOT gold; FakeAdapter not a real model",
            "blocks": [
                {"type": "text", "title": "运行摘要",
                 "text": "工作台版本 %s；案例 %d；succeeded(ok+abstain)=%d；failed=%d；状态分布 %s；lang %s；demo_accuracy_on_ok=%s（仅演示，不代表真实模型）"
                         % (ver, len(results), succeeded, failed, stats, langs, report["demo_accuracy_on_ok"])},
                {"type": "bars", "title": "状态分布", "data": stats, "max": None},
                {"type": "bars", "title": "语种覆盖", "data": langs, "max": None},
                {"type": "table", "title": "逐例状态（原文claim已脱敏为合成；span 为证据字符偏移）",
                 "columns": ["id", "lang", "category", "status", "relation", "conf", "span", "reason"],
                 "rows": rows},
                {"type": "table", "title": "关键失败路径（须显式记录，无静默失败）",
                 "columns": ["id", "status", "reason"],
                 "rows": [[r["id"], r["status"], r["reason"]] for r in fails] or [["(none)", "-", "-"]]},
            ]}
    REP.write_report(spec, "report.html")
    print(json.dumps({"n": len(results), "status_counts": stats, "succeeded": succeeded, "failed": failed,
                      "langs": langs, "cats_ok": report["required_categories_present"],
                      "demo_acc_ok": report["demo_accuracy_on_ok"]}, ensure_ascii=False, indent=2))
    print("WROTE cases.jsonl audit.json report.json report.html")
    print("FLOW_DONE")

if __name__ == "__main__":
    main()
