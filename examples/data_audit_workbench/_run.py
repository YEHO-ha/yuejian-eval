# -*- coding: utf-8 -*-
"""数据审计工作台示例（S2）：合成一份**植入已知缺陷**的数据 → 跑软件审计工具
（audit_data.audit / conflict_report / leakage_audit）→ 统一 HTML 审计报告 + audit.json。
本示例证明**审计工具能检出已知缺陷**（工具有效性），数据集为**自撰合成、非真实数据结论**。"""
import sys, os, json, io

E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
REPO = os.path.abspath(os.path.join(E, "..", ".."))
sys.path.insert(0, REPO); sys.path.insert(0, os.path.join(REPO, "tools"))
import audit_data as ad        # noqa: E402
import report_html as rh       # noqa: E402
try:
    import yuejian_eval; VER = yuejian_eval.__version__
except Exception:
    VER = "unknown"

def R(i, c, e, lab, g=None):
    r = {"id": i, "claim": c, "evidence": e, "label": lab}
    if g is not None: r["group_id"] = g
    return r

# ---- 植入缺陷的合成训练集 ----
TRAIN = [
    R("s1", "台北是台灣的首都。", "台北是中華民國台灣的首都。", "supports", "G7"),  # 与 eval 泄漏
    R("s2", "公司營收增長15%。", "公司營收同比增長15%。", "supports"),
    R("s3", "利率維持不變。", "央行宣布利率維持不變。", "supports"),
    R("s4", "會議在週一舉行。", "會議定於週一上午舉行。", "supports"),
    R("s5", "該產品通過檢測。", "該產品已通過質量檢測。", "supports"),
    R("s6", "球隊贏得比賽。", "球隊以2比1贏得比賽。", "supports"),
    R("s7", "氣溫達到30度。", "今日最高氣溫達到30度。", "supports"),
    R("DUP", "重複證據測試句。", "這是一段重複的證據句子內容一致。", "supports"),   # 重复 id + 近重
    R("DUP", "重複證據測試句二。", "這是一段重複的證據句子內容一致。", "supports"),  # 同 id + 同证据(近重)
    R("m1", "缺少證據的行。", "", "supports"),                                     # 缺 evidence
    R("cf1", "該政策不包含補貼條款。", "該政策包含補貼條款。", "refutes"),           # 否定极性冲突
    R("r1", "股市上漲。", "股市下跌。", "refutes"),
    R("i1", "是否提供更多信息？", "證據不足。", "insufficient"),
]
EVAL = [
    R("e1", "台北是台灣的首都。", "台北是中華民國台灣的首都。", "supports", "G7"),   # 与 train 同组+同内容 -> 泄漏
    R("e2", "東京是日本的首都。", "東京是日本的首都。", "supports"),
]

def main():
    audit = ad.audit(TRAIN, text_field="evidence")
    conflict = ad.conflict_report(TRAIN, text_field="evidence")
    leak = ad.leakage_audit({"train": TRAIN, "eval": EVAL})
    io.open("train.jsonl", "w", encoding="utf-8", newline="\n").write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in TRAIN))
    io.open("eval.jsonl", "w", encoding="utf-8", newline="\n").write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in EVAL))
    out = {"workbench_version": VER, "note": "DEMO: synthetic dataset with PLANTED defects; purpose=tool efficacy, NOT real data conclusions",
           "audit": audit, "conflict": {"n": conflict["n"], "flagged": conflict["flagged"], "by_reason": conflict["by_reason"], "items": conflict["items"]},
           "leakage": leak}
    io.open("audit.json", "w", encoding="utf-8", newline="\n").write(json.dumps(out, ensure_ascii=False, indent=2))

    lc = audit["label_counts"]
    spec = {"title": "YUEJIAN Eval · 数据审计工作台（S2，演示）",
            "subtitle": "DEMO: synthetic dataset with PLANTED defects; audit tools should DETECT them; not real conclusions",
            "blocks": [
              {"type": "text", "title": "摘要",
               "text": "工作台 %s；train=%d / eval=%d；audit.verdict=%s；重复id=%d；近重组=%d；缺失 evidence=%d；标签不均衡=%s；冲突短名单=%d；跨集泄漏(group=%d, content=%d)。数据集为自撰合成、植入已知缺陷，仅验证审计工具**能检出**，非真实数据结论。"
                 % (VER, len(TRAIN), len(EVAL), audit["verdict"], audit["duplicate_id_count"], audit["near_duplicate_groups"],
                    audit["missing"].get("evidence", 0), audit["imbalanced"], conflict["flagged"],
                    leak["group_across_splits"], leak["content_across_splits"])},
              {"type": "table", "title": "① 基础审计（audit_data.audit）",
               "columns": ["指标", "值"],
               "rows": [["n", audit["n"]], ["verdict", audit["verdict"]], ["duplicate_id_count", audit["duplicate_id_count"]],
                        ["near_duplicate_groups", audit["near_duplicate_groups"]], ["missing_evidence", audit["missing"].get("evidence", 0)],
                        ["imbalanced", str(audit["imbalanced"])], ["label_counts", json.dumps(lc, ensure_ascii=False)]]},
              {"type": "table", "title": "② 冲突短名单（conflict_report；仅审计不重标）",
               "columns": ["id", "label", "reasons"],
               "rows": [[x["id"], x["label"], ",".join(x["reasons"])] for x in conflict["items"]]},
              {"type": "table", "title": "③ 跨集泄漏（leakage_audit）",
               "columns": ["key", "count"],
               "rows": [["group_across_splits", leak["group_across_splits"]], ["content_across_splits", leak["content_across_splits"]],
                        ["id_across_splits", leak["id_across_splits"]], ["verdict", leak["verdict"]]]},
            ]}
    rh.write_report(spec, "report.html")
    print(json.dumps({"train": len(TRAIN), "eval": len(EVAL), "audit_verdict": audit["verdict"],
                      "dup_id": audit["duplicate_id_count"], "near_dup": audit["near_duplicate_groups"],
                      "missing_evidence": audit["missing"].get("evidence", 0), "imbalanced": audit["imbalanced"],
                      "conflict_flagged": conflict["flagged"], "conflict_by_reason": conflict["by_reason"],
                      "leak_group": leak["group_across_splits"], "leak_content": leak["content_across_splits"]},
                     ensure_ascii=False, indent=2))
    print("WROTE train.jsonl eval.jsonl audit.json report.html")
    print("AUDITWB_DONE")

if __name__ == "__main__":
    main()
