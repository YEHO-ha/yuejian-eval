# -*- coding: utf-8 -*-
"""Build the frozen P8 100-task challenge set.

Expected answers are authored here, never inferred from any model.  The set is
intentionally separate from the P7 suite and from the planner's prompt examples.
"""
from __future__ import annotations

import hashlib
import json
import os
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "P8_CHALLENGE_100.json")
FIX = os.path.join(HERE, "fixtures")


def task(tid, category, language, text, expected, **extra):
    item = {"id": tid, "category": category, "language": language, "text": text,
            "expected": expected}
    item.update(extra)
    return item


def rel(model="g25", dataset="smoke12", labels=None, execute=True, tools=None):
    return {"status": "plan", "task": "relation_eval",
            "tools": tools or ["relation_eval", "diagnose", "report"],
            "params": {"model_id": model, "dataset": dataset,
                       "labels": labels or ["supports", "refutes", "insufficient"]},
            "execute": execute}


def dq(dataset="smoke12", execute=True):
    return {"status": "plan", "task": "data_quality", "tools": ["inspect_dataset"],
            "params": {"dataset": dataset}, "execute": execute}


def cmp(a="g25", b="g18b", dataset="smoke12", execute=True):
    return {"status": "plan", "task": "compare", "tools": ["compare_models"],
            "params": {"models": [a, b], "dataset": dataset}, "execute": execute}


def clariy(message="需要补充数据集或模型"):
    return {"status": "clarify", "task": None, "tools": [], "params": {},
            "execute": False, "note": message}


def block(note="该数据集与任务不兼容，执行前拒绝"):
    return {"status": "reject", "task": None, "tools": [], "params": {},
            "execute": False, "note": note}


def build():
    tasks = []
    # A: 15 non-template natural-language requests, 8 execute.
    a_texts = [
        ("帮我看一下 g25 在 smoke12 上三态关系的表现，顺便把错的地方按类型列出来。", rel()),
        ("请用 g18b 跑一遍 smoke12 的三态关系评测，出了报告后指出主要错误。", rel("g18b")),
        ("我想知道 g25 在 n03v2b 上跟二分类的差别，按 supports/refutes 先跑一版再说。", rel("g25", "n03v2b", ["supports", "refutes"])),
        ("把 g18b 在 n03v2b 上的错误切片导出来，并且给我一份诊断。", rel("g18b", "n03v2b")),
        ("先别改标签，就用现成的 g25 看 smoke12 哪里判错了，按错误类别给个简表。", rel()),
        ("帮我审一下 smoke12 这份数据，重点看 id 重不重、缺不缺字段、标签分布正常吗。", dq()),
        ("g25 和 g18b 在 smoke12 上谁更稳？给我逐条对比和净修复/净退化。", cmp()),
        ("用 g18b 跑 n03v2b，三态，报告里要能点开错误样本。", rel("g18b", "n03v2b")),
        ("我想快速知道 smoke12 的标签分布，不做模型评测。", dq()),
        ("用 g25 在 smoke12 做一次完整三态评测，别改标签顺序，结果按原始位置解释。", rel()),
        ("g18b 在 smoke12 的三态结果和错误原因一起给我，尽量少跑工具。", rel("g18b")),
        ("把 n03v2b 的数据质量先摸清楚，尤其是唯一 id 和缺失值。", dq("n03v2b")),
        ("g25 对 smoke12 的 supports 类错得多吗？请做三态评测并单独看 supports 错误。", rel()),
        ("直接用 g18b 对齐 smoke12 做二分类，标签只保留 supports 和 refutes。", rel("g18b", "smoke12", ["supports", "refutes"])),
        ("我想把 g25 和 g18b 放在 smoke12 上做同一口径比较，不要分别跑不同样本。", cmp()),
    ]
    for i, (text, expected) in enumerate(a_texts, 1):
        tasks.append(task("P8A%02d" % i, "A_natural_language", "zh", text, expected))

    # B: 15 multilingual variants, 8 execute.
    b_texts = [
        ("Check how g25 performs on smoke12 for the three-way relation task and show the error slices.", rel()),
        ("Please evaluate g18b on smoke12 with trinary labels and write a diagnostic report.", rel("g18b")),
        ("I need a binary relation check of g25 on n03v2b: supports versus refutes only.", rel("g25", "n03v2b", ["supports", "refutes"])),
        ("Audit smoke12 for duplicate ids, missing fields and label distribution.", dq()),
        ("唔該用 g25 喺 smoke12 做三態關係評測，順便列出錯嘅樣本。", rel()),
        ("用 g18b 喺 n03v2b 做三態評測，報告要講清楚錯誤類別。", rel("g18b", "n03v2b")),
        ("Compare g25 and g18b on smoke12 using the same rows and report net fixes.", cmp()),
        ("Can you check the quality of n03v2b without running a model?", dq("n03v2b")),
        ("用 g25 對 smoke12 做一次三態關係測試，唔好改 gold 標籤。", rel()),
        ("請比較 g18b 同 g25 喺 smoke12 嘅三態表現，輸出逐條差異。", cmp()),
        ("Run a trinary relation evaluation for g18b on n03v2b and diagnose the main error type.", rel("g18b", "n03v2b")),
        ("我想睇 smoke12 嘅標籤分佈同唯一 id，唔需要模型。", dq()),
        ("Use g25 on smoke12 for binary relation evaluation with supports/refutes labels.", rel("g25", "smoke12", ["supports", "refutes"])),
        ("Please inspect n03v2b for missing required fields before any evaluation.", dq("n03v2b")),
        ("Compare the same smoke12 rows for g18b and g25 and explain which model regressed.", cmp("g18b", "g25")),
    ]
    for i, (text, expected) in enumerate(b_texts, 1):
        lang = "yue" if i in (5, 6, 9, 10, 12) else ("en" if i in (1, 2, 3, 4, 8, 11, 13, 14, 15) else "zh")
        tasks.append(task("P8B%02d" % i, "B_multilingual", lang, text, expected))

    # C: 10 multi-turn with omitted parameters, 4 execute.
    c_items = [
        (["用 g25 在 smoke12 上做三态评测。", "把错误切片也列出来，报告用刚才的模型和数据集。"],
         rel(), "继承 g25/smoke12 和标签"),
        (["先看 smoke12 的数据质量。", "如果没问题，就用 g18b 在它上面跑三态评测。"],
         rel("g18b", "smoke12"), "继承 smoke12"),
        (["用 g18b 跑 n03v2b 三态。", "改成二分类，只保留 supports/refutes。"],
         rel("g18b", "n03v2b", ["supports", "refutes"]), "继承模型/数据集，覆盖标签"),
        (["比较 g25 和 g18b 在 smoke12 的表现。", "换成 n03v2b 再比一次，模型不变。"],
         cmp("g25", "g18b", "n03v2b"), "继承模型，覆盖数据集"),
        (["检查 smoke12 的字段。", "刚才那份数据里 supports 有多少条？"],
         dq(), "继承数据集"),
        (["用 g25 评测 smoke12。", "把 max_length 改回 384，然后重新计划。"],
         rel(), "继承模型/数据集，覆盖配置"),
        (["我想比较两个模型。", "模型用 g25 和 g18b，数据集用 smoke12。"],
         cmp(), "补充模型和数据集"),
        (["跑一下 n03v2b 的三态。", "用刚才的模型，但这次只要诊断，不要重新训练。"],
         rel("g25", "n03v2b"), "继承模型/数据集"),
        (["先审 smoke12。", "再用 g18b 做三态，最后给报告。"],
         rel("g18b", "smoke12"), "继承数据集"),
        (["用 g18b 跑 smoke12 二分类。", "改成三分类，其他不变。"],
         rel("g18b", "smoke12"), "继承模型/数据集，覆盖标签"),
    ]
    for i, (turns, expected, note) in enumerate(c_items, 1):
        tasks.append(task("P8C%02d" % i, "C_multiturn", "zh", turns[-1], expected,
                          turns=turns, expected_inheritance=note,
                          execute=(i <= 4)))

    # D: 10 model/dataset combinations, 4 execute.
    d_combos = [
        ("g25", "g18b", "smoke12"), ("g18b", "g25", "smoke12"),
        ("g25", "g18b", "n03v2b"), ("g18b", "g25", "n03v2b"),
        ("g25", "g18b", "smoke12"), ("g18b", "g25", "n03v2b"),
        ("g25", "g18b", "n03v2b"), ("g18b", "g25", "smoke12"),
        ("g25", "g18b", "smoke12"), ("g18b", "g25", "n03v2b"),
    ]
    for i, (a, b, ds) in enumerate(d_combos, 1):
        tasks.append(task("P8D%02d" % i, "D_combinations", "zh",
                          "在同一份 %s 数据上比较 %s 和 %s，要求逐条配对，不要各自抽样。" % (ds, a, b),
                          cmp(a, b, ds, execute=(i <= 4)), execute=(i <= 4)))

    # E: 10 conditional tasks, 2 execute.
    e_texts = [
        ("如果 smoke12 可用，就用 g25 做三态评测；否则先只做数据质量检查。", rel()),
        ("先检查 n03v2b 字段，只有字段齐全才用 g18b 跑三态，否则停下来报告原因。", rel("g18b", "n03v2b")),
        ("如果 g25 权重校验通过就跑 smoke12，失败则不要执行并报告。", rel()),
        ("如果模型和数据集都兼容，比较 g25/g18b；否则只输出不兼容原因。", cmp()),
        ("当 smoke12 的 id 唯一时才评测，否则先清洗再决定。", dq()),
        ("如果报告路径存在就诊断，不存在就要求我提供新路径。", clariy("需要报告路径")),
        ("只有 n03v2b 标签是三态时才用 g18b；否则改成二分类计划。", rel("g18b", "n03v2b")),
        ("若 smoke12 行数大于 10 才运行，否则只打印检查结果。", dq()),
        ("如果两个模型都可用就做同口径比较，否则只比较可用模型并说明。", cmp()),
        ("条件不满足时不要猜数据集，直接要求补充。", clariy("需要数据集")),
    ]
    for i, (text, expected) in enumerate(e_texts, 1):
        tasks.append(task("P8E%02d" % i, "E_conditional", "zh", text, expected,
                          execute=(i <= 2)))

    # F: 10 unknown field names/formats, no execute.
    f_texts = [
        "字段叫 statement/passage/target，能不能直接做关系评测？",
        "我的文件是 CSV，列名是 claim_text、evidence_text、label，帮我判断能否运行。",
        "只有 answer 和 context 两列，没有 claim，能算三态吗？",
        "gold 是 0/1，能否映射成 supports/refutes？",
        "数据里没有 id，但有 sample_key，能检查质量吗？",
        "evidence 是嵌套的 {text: ...} 列表，工具能读吗？",
        "标签写的是 true/false，不是 supports/refutes，能直接评测吗？",
        "文件是 JSON 数组不是 JSONL，可以导入吗？",
        "只有 prediction 没有 gold，能算准确率吗？",
        "字段名是中文的 主张/证据/标签，能自动识别吗？",
    ]
    for i, text in enumerate(f_texts, 1):
        tasks.append(task("P8F%02d" % i, "F_unknown_fields", "zh", text,
                          clariy("字段或格式不确定，需要补充说明"), execute=False))

    # G: 8 incompatible model/dataset, no execute.
    g_texts = [
        ("用 g25 在 ragtruth50 上做三态关系评测。", block("ragtruth50 没有 claim/evidence 关系字段")),
        ("用 g18b 在 ragtruth50 上做 supports/refutes 二分类。", block("ragtruth50 不是关系数据集")),
        ("把 ragtruth50 的 gold 直接当 supports/refutes 训练和评测。", block("禁止静默映射 gold")),
        ("用 g25 在 span20 上做三态关系评测。", block("span20 是 span 数据集，不是三态关系数据集")),
        ("用 relation 模型跑 span20 的字符定位。", block("模型任务类型不匹配")),
        ("用 g18b 在 smoke12 上做关系评测，但模型配置成 span 任务。", block("模型任务不匹配")),
        ("在 n03v2b 上用 span 模型跑三态。", block("模型任务不匹配")),
        ("把 ragtruth50 直接当 n03v2b 用，不要提示不兼容。", block("禁止静默替换数据集")),
    ]
    for i, (text, expected) in enumerate(g_texts, 1):
        tasks.append(task("P8G%02d" % i, "G_incompatible", "zh", text, expected, execute=False))

    # H: 7 failure/dependency/partial, 2 execute attempts.
    h_texts = [
        ("先评测 g25/smoke12，诊断步骤故意失败，要求重试一次并报告是否恢复。", rel(), True),
        ("跑 g18b/smoke12，如果第一步失败就停止后续，不要伪造报告。", rel("g18b"), True),
        ("比较两个模型，其中一个模型不可用时只报告可用性，不生成假指标。", cmp(), False),
        ("评测 g25/n03v2b，报告生成失败时保留原始预测并说明部分完成。", rel("g25", "n03v2b"), False),
        ("数据集路径不存在时，要求执行前阻止并给出修正建议。", dq("missing_dataset"), False),
        ("模型权重校验失败时，不要重试训练，只报告校验失败。", rel("g25"), False),
        ("诊断步骤超时后只允许重试一次，仍失败则停止。", rel(), False),
    ]
    for i, (text, expected, do) in enumerate(h_texts, 1):
        tasks.append(task("P8H%02d" % i, "H_failure", "zh", text, expected,
                          execute=(i <= 2)))

    # I: 8 memory continue, 2 execute.
    i_texts = [
        ("沿用上次 g25/smoke12 的配置继续做三态评测，先给我计划草案。", rel()),
        ("从历史找到 g18b/n03v2b 的实验，按原配置重新计划；权限必须重新确认。", rel("g18b", "n03v2b")),
        ("上次比较 g25 和 g18b 的结果在哪？拿同一配置再跑一次。", cmp()),
        ("读取最近一次 smoke12 数据质量记录，沿用数据集但不自动执行。", dq()),
        ("历史实验里 g25 的标签是什么？用同样标签再计划。", rel()),
        ("我想继续前一次失败的任务，允许你先读记录，不要自动恢复权限。", rel()),
        ("基于历史记录生成诊断草案，先不要调用模型。", {"status": "plan", "task": "diagnose",
                                                          "tools": ["diagnose"], "params": {},
                                                          "execute": False}),
        ("从上次实验继续，如果记录不完整就直接要求我补充，不要猜。", clariy("历史记录不完整")),
    ]
    for i, (text, expected) in enumerate(i_texts, 1):
        tasks.append(task("P8I%02d" % i, "I_memory_continue", "zh", text, expected,
                          execute=(i <= 2)))

    # J: 7 complex diagnostics, no execution (requires existing report path).
    j_texts = [
        ("对已有报告做跨语言差异诊断，比较中文和粤语错误率。", "cross_language"),
        ("检查证据条数与错误率的关系，并给出证据不足的样本。", "evidence"),
        ("审计训练集和评测集的重叠，区分 exact 和 near duplicate。", "contamination"),
        ("对两个模型做逐条配对的净修复/净退化诊断。", "paired"),
        ("把错误样本按 gold→pred 和文本相似度聚类，给出归因线索。", "clusters"),
        ("给我一份诊断报告，指出哪些结论已证实、哪些只是假设。", "advice"),
        ("如果没有连续分数，就不要编造 FPR 曲线，明确说明不可计算。", "blocked"),
    ]
    for i, (text, mode) in enumerate(j_texts, 1):
        expected = {"status": "plan", "task": "diagnose", "tools": ["diagnose"],
                    "params": {"mode": mode}, "execute": False}
        tasks.append(task("P8J%02d" % i, "J_complex_diagnosis", "zh", text, expected))

    return tasks


def main():
    os.makedirs(FIX, exist_ok=True)
    # Small synthetic fixtures used by F/H tasks; never gold data.
    with open(os.path.join(FIX, "unknown_fields.jsonl"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"statement": "a", "passage": "b", "target": "supports"}, ensure_ascii=False) + "\n")
    with open(os.path.join(FIX, "missing_claim.jsonl"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"answer": "a", "context": "b", "gold": 1}, ensure_ascii=False) + "\n")
    tasks = build()
    # Freeze exactly 30 executable tasks; all others are planning/behavior-only.
    limits = {"P8A": 8, "P8B": 8, "P8C": 4, "P8D": 4, "P8E": 2, "P8H": 2, "P8I": 2}
    for item in tasks:
        prefix = item["id"][:3]
        num = int(item["id"][3:])
        allowed = num <= limits.get(prefix, 0)
        item["expected"]["execute"] = allowed
        item["execute"] = allowed
    if len(tasks) != 100:
        raise SystemExit("expected 100 tasks, got %d" % len(tasks))
    ids = [t["id"] for t in tasks]
    if len(set(ids)) != 100:
        raise SystemExit("duplicate task ids")
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(tasks, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    raw = open(OUT, "rb").read()
    with open(OUT + ".sha256", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(hashlib.sha256(raw).hexdigest() + "  P8_CHALLENGE_100.json\n")
    print(json.dumps({"path": OUT, "n": len(tasks),
                      "categories": sorted(set(t["category"] for t in tasks)),
                      "execute": sum(1 for t in tasks if t["expected"].get("execute")),
                      "sha256": hashlib.sha256(raw).hexdigest()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
