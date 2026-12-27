# -*- coding: utf-8 -*-
"""跨示例“数值防漂移”校验：从每个示例的产出工件重算关键数字，与 golden_metrics.json 精确比对。
不重跑示例、不依赖报告时间戳；只校验可复现的关键数值。任一不符 exit 1。"""
import os, io, json, sys

HERE = os.path.dirname(os.path.abspath(__file__))          # .../examples/workbench_all
EX = os.path.dirname(HERE)                                  # .../examples
golden = json.load(io.open(os.path.join(HERE, "golden_metrics.json"), encoding="utf-8"))
errs = []
checks = 0

def jload(rel):
    return json.load(io.open(os.path.join(EX, os.path.basename(os.path.dirname(rel)), os.path.basename(rel)), encoding="utf-8"))

def expect(name, key, got, want):
    global checks
    checks += 1
    if got != want:
        errs.append("%s.%s: got %r != golden %r" % (name, key, got, want))

# 1) data_audit_workbench
g = golden["data_audit_workbench"]; d = jload("data_audit_workbench/audit.json")
a = d["audit"]; c = d["conflict"]; lk = d["leakage"]
expect("data_audit", "n", a["n"], g["n"])
expect("data_audit", "duplicate_id_count", a["duplicate_id_count"], g["duplicate_id_count"])
expect("data_audit", "near_duplicate_groups", a["near_duplicate_groups"], g["near_duplicate_groups"])
expect("data_audit", "missing_evidence", a["missing"]["evidence"], g["missing_evidence"])
expect("data_audit", "imbalanced", a["imbalanced"], g["imbalanced"])
expect("data_audit", "conflict_flagged", c["flagged"], g["conflict_flagged"])
expect("data_audit", "leak_group_across_splits", lk["group_across_splits"], g["leak_group_across_splits"])
expect("data_audit", "leak_content_across_splits", lk["content_across_splits"], g["leak_content_across_splits"])
expect("data_audit", "eval_split_rows", lk["splits"]["eval"], g["eval_split_rows"])

# 2) multi_claim_retrieval_demo
g = golden["multi_claim_retrieval_demo"]; r = jload("multi_claim_retrieval_demo/runs.json")
ps = r["passages"]; total = 0; off_ok = 0; top1pos = 0; rl_ok = 0
for p in ps:
    pl = p.get("passage_len")
    for cl in p["claims"]:
        total += 1
        s = cl["start"]; e = cl["end"]
        off_ok += 1 if (isinstance(s, int) and isinstance(e, int) and 0 <= s <= e) else 0
        ret = cl.get("retrieved", [])
        rl_ok += 1 if len(ret) == g["retrieved_len_each"] else 0
        top1pos += 1 if (ret and ret[0].get("score", 0) > 0) else 0
expect("multi", "n_passages", len(ps), g["n_passages"])
expect("multi", "total_claims", total, g["total_claims"])
expect("multi", "offsets_exact", off_ok, g["offsets_exact"])
expect("multi", "top1_score_positive", top1pos, g["top1_score_positive"])
expect("multi", "retrieved_len_each_ok", rl_ok, total)  # every claim must carry retrieved_len_each docs

# 3) claim_extract_demo
g = golden["claim_extract_demo"]
rows = [json.loads(x) for x in io.open(os.path.join(EX, "claim_extract_demo", "claims.jsonl"), encoding="utf-8").read().splitlines() if x.strip()]
expect("claim_extract", "n_claims", len(rows), g["n_claims"])
expect("claim_extract", "offset_ok_all", all(r.get("offset_ok") for r in rows), g["offset_ok_all"])

# 4) backend_swap
g = golden["backend_swap"]; b = jload("backend_swap/results.json")
expect("backend_swap", "n_backends", len(b["backends"]), g["n_backends"])
expect("backend_swap", "n_rows", len(b["rows"]), g["n_rows"])
expect("backend_swap", "n_results", len(b["results"]), g["n_results"])
expect("backend_swap", "schema_uniform", b["schema_uniform"], g["schema_uniform"])

# 5) eng_cases_30
g = golden["eng_cases_30"]; e = jload("eng_cases_30/report.json")
expect("eng_cases", "n_cases", e["n_cases"], g["n_cases"])
expect("eng_cases", "succeeded", e["succeeded"], g["succeeded"])
expect("eng_cases", "failed", e["failed"], g["failed"])
expect("eng_cases", "demo_accuracy_on_ok", e["demo_accuracy_on_ok"], g["demo_accuracy_on_ok"])
lc = e["lang_counts"]
expect("eng_cases", "lang_zh", lc.get("zh"), g["lang_zh"])
expect("eng_cases", "lang_en", lc.get("en"), g["lang_en"])
expect("eng_cases", "lang_yue", lc.get("yue"), g["lang_yue"])

print(json.dumps({"examples": 5, "checks": checks, "mismatches": len(errs)}, ensure_ascii=False))
if errs:
    print("CHECK_FAIL: %d" % len(errs))
    for x in errs: print("  -", x)
    sys.exit(1)
print("CHECK_PASS: 5 examples / %d numeric checks match golden_metrics.json" % checks)
