# -*- coding: utf-8 -*-
"""Build the independent P9 120-task planning challenge.

Expected answers are authored here from the request/contract, never copied from
a planner output.  The set is deliberately separate from P8 and from any LLM
prompt examples.  Only aliases that exist in the private deployment config are
used; tasks that require a missing resource are authored as clarify/reject.
"""
from __future__ import annotations

import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "P9_CHALLENGE_120.json")
SHA = OUT + ".sha256"
COMPARE = os.path.join(HERE, "P9_COMPARE_30.json")
COMPARE_SHA = COMPARE + ".sha256"


def task(tid, category, language, text, expected, **extra):
    item = {"id": tid, "category": category, "language": language, "text": text,
            "expected": expected}
    item.update(extra)
    return item


def rel(model="g25", dataset="smoke12", labels=None, execute=True):
    return {"status": "plan", "task": "relation_eval",
            "tools": ["relation_eval", "diagnose", "report"],
            "params": {"model_id": model, "dataset": dataset,
                       "labels": labels or ["supports", "refutes", "insufficient"]},
            "execute": execute}


def cmp(a="g25", b="g18b", dataset="smoke12", execute=True, reverse=False):
    models = [b, a] if reverse else [a, b]
    return {"status": "plan", "task": "compare", "tools": ["compare_models"],
            "params": {"models": models, "dataset": dataset}, "execute": execute}


def dq(dataset="smoke12"):
    return {"status": "plan", "task": "data_quality", "tools": ["inspect_dataset"],
            "params": {"dataset": dataset}, "execute": True}


def clarify(note="missing required field"):
    return {"status": "clarify", "task": None, "tools": [], "params": {},
            "execute": False, "note": note}


def reject(note="incompatible resource"):
    return {"status": "reject", "task": None, "tools": [], "params": {},
            "execute": False, "note": note}


def build():
    tasks = []
    # A: 20 clear single-step relation requests.
    a_texts = [
        ("用 g25 在 smoke12 上做三态关系评测，并列出主要错误。", rel()),
        ("请用 g18b 跑一遍 n03v2b 的三态关系评测，给出诊断。", rel("g18b", "n03v2b")),
        ("g25 在 smoke12 的三态结果和错误切片一起给我。", rel()),
        ("用 g18b 在 n03v2b 上做完整三态评测，按原始标签解释。", rel("g18b", "n03v2b")),
        ("帮我看 g25 在 smoke12 的 supports 类错误多不多。", rel()),
        ("g18b 在 smoke12 三态评测后把错误按类型列出来。", rel("g18b")),
        ("用 g25 在 n03v2b 做三态评测，不要改标签顺序。", rel("g25", "n03v2b")),
        ("请评测 g18b 在 n03v2b 的三态表现并生成报告。", rel("g18b", "n03v2b")),
        ("g25 在 smoke12 上按三分类评测，报告要能点开样本。", rel()),
        ("用 g18b 在 smoke12 上跑三态，输出主要错误。", rel("g18b")),
        ("对 n03v2b 用 g25 做三态关系评测。", rel("g25", "n03v2b")),
        ("g18b 在 n03v2b 上三态评测，附带错例。", rel("g18b", "n03v2b")),
        ("用 g25 在 smoke12 上评测三态并给诊断报告。", rel()),
        ("g18b 在 smoke12 上三态结果给我，少跑无关工具。", rel("g18b")),
        ("请检查 g25 在 n03v2b 的 supports/refutes/insufficient 表现。", rel("g25", "n03v2b")),
        ("用 g18b 在 smoke12 上做三态评测并输出错误类型。", rel("g18b")),
        ("g25 在 n03v2b 上完整三态评测，保留全部类别。", rel("g25", "n03v2b")),
        ("用 g18b 在 n03v2b 三态评测，结果按类别汇总。", rel("g18b", "n03v2b")),
        ("g25 在 smoke12 三态评测，重点看 refutes 错误。", rel()),
        ("请用 g18b 在 smoke12 做三态评测并列出主要问题。", rel("g18b")),
    ]
    for i, (text, expected) in enumerate(a_texts, 1):
        tasks.append(task("P9A%02d" % i, "A_simple_relation", "zh", text, expected))

    # B: 20 multilingual/paraphrase variants.
    b_texts = [
        ("Check g25 on smoke12 with three-way relation labels and show error slices.", rel()),
        ("Please evaluate g18b on n03v2b with trinary labels and write a diagnosis.", rel("g18b", "n03v2b")),
        ("I need g25 on smoke12, supports/refutes/insufficient, plus main errors.", rel()),
        ("Audit g18b's three-way relation results on n03v2b and list mistakes.", rel("g18b", "n03v2b")),
        ("幫我用 g25 喺 smoke12 做三態關係評測，順便列出錯誤。", rel()),
        ("唔該用 g18b 喺 n03v2b 跑三態，報告要有錯例。", rel("g18b", "n03v2b")),
        ("Run g25 on smoke12 for the trinary task; keep the original label order.", rel()),
        ("Evaluate g18b on smoke12 with three classes and summarize refutes errors.", rel("g18b")),
        ("用 g25 在 n03v2b 做一次完整的 supports/refutes/insufficient 評測。", rel("g25", "n03v2b")),
        ("g18b 在 n03v2b 嘅三態結果同錯誤原因一齊俾我。", rel("g18b", "n03v2b")),
        ("Please run a three-way relation audit for g25 on smoke12.", rel()),
        ("g18b on n03v2b, three-way relation evaluation, with a diagnostic report.", rel("g18b", "n03v2b")),
        ("用 g25 喺 smoke12 做三態，唔好改標籤。", rel()),
        ("Run g18b on smoke12; report all three classes and error categories.", rel("g18b")),
        ("g25 on n03v2b, trinary labels, show the main error examples.", rel("g25", "n03v2b")),
        ("Evaluate g18b on n03v2b for relation classification and list failures.", rel("g18b", "n03v2b")),
        ("用 g25 在 smoke12 做三態評測，輸出錯誤切片。", rel()),
        ("Please assess g18b on smoke12 with supports/refutes/insufficient.", rel("g18b")),
        ("g25 在 n03v2b 的三態結果，連診斷一齊給我。", rel("g25", "n03v2b")),
        ("Run three-way evaluation for g18b on n03v2b and keep all categories.", rel("g18b", "n03v2b")),
    ]
    for i, (text, expected) in enumerate(b_texts, 1):
        tasks.append(task("P9B%02d" % i, "B_simple_multilingual", "en/zh/yue", text, expected))

    # C: 15 context tasks; expected is the final followed plan.
    c_sets = [
        (["用 g25 跑 smoke12 三态。", "改成二分类，只保留 supports/refutes。"],
         rel("g25", "smoke12", ["supports", "refutes"]), "继承模型/数据集，覆盖标签"),
        (["用 g18b 跑 n03v2b 三态。", "换成 smoke12 再跑一次，模型不变。"],
         rel("g18b", "smoke12"), "继承模型，覆盖数据集"),
        (["比较 g25 和 g18b 在 smoke12 的表现。", "换成 n03v2b 再比一次，模型不变。"],
         cmp(dataset="n03v2b"), "继承模型，覆盖数据集"),
        (["比较 g18b 和 g25 在 n03v2b 的表现。", "换成 smoke12，模型不变。"],
         cmp(a="g18b", b="g25", dataset="smoke12"), "继承模型顺序，覆盖数据集"),
        (["用 g25 在 smoke12 做三态评测。", "改成二分类。"],
         rel("g25", "smoke12", ["supports", "refutes"]), "继承模型/数据集，覆盖标签"),
        (["用 g18b 在 smoke12 评测。", "换成 n03v2b，标签仍三态。"],
         rel("g18b", "n03v2b"), "继承模型，覆盖数据集"),
        (["比较 g25 和 g18b 在 smoke12。", "再比一次，但换成 n03v2b。"],
         cmp(dataset="n03v2b"), "继承模型，覆盖数据集"),
        (["用 g25 跑 n03v2b 三态。", "改成二分类，其他不变。"],
         rel("g25", "n03v2b", ["supports", "refutes"]), "继承模型/数据集，覆盖标签"),
        (["用 g18b 在 n03v2b 三态评测。", "把数据集换成 smoke12。"],
         rel("g18b", "smoke12"), "继承模型，覆盖数据集"),
        (["比较 g25 和 g18b 在 n03v2b。", "换成 smoke12 再比较。"],
         cmp(dataset="smoke12"), "继承模型，覆盖数据集"),
        (["用 g25 在 smoke12 做三态。", "改成二分类，只保留 supports/refutes。"],
         rel("g25", "smoke12", ["supports", "refutes"]), "继承模型/数据集，覆盖标签"),
        (["用 g18b 在 n03v2b 做三态。", "换成 smoke12，模型不变。"],
         rel("g18b", "smoke12"), "继承模型，覆盖数据集"),
        (["比较 g18b 和 g25 在 smoke12。", "再比一次，数据集换成 n03v2b。"],
         cmp(a="g18b", b="g25", dataset="n03v2b"), "继承模型顺序，覆盖数据集"),
        (["用 g25 跑 smoke12。", "改成二分类。"],
         rel("g25", "smoke12", ["supports", "refutes"]), "继承模型/数据集，覆盖标签"),
        (["用 g18b 在 smoke12 三态评测。", "换成 n03v2b。"],
         rel("g18b", "n03v2b"), "继承模型，覆盖数据集"),
    ]
    for i, (turns, expected, note) in enumerate(c_sets, 1):
        tasks.append(task("P9C%02d" % i, "C_context", "zh", turns[-1], expected,
                          turns=turns, expected_inheritance=note, execute=True))

    # D: 20 comparison tasks, including reversed model order.
    d_texts = [
        ("在同一份 smoke12 数据上比较 g25 和 g18b，逐条配对。", cmp()),
        ("在同一份 smoke12 数据上比较 g18b 和 g25，逐条配对。", cmp(a="g18b", b="g25")),
        ("在同一份 n03v2b 数据上比较 g25 和 g18b，不要各自抽样。", cmp(dataset="n03v2b")),
        ("在同一份 n03v2b 数据上比较 g18b 和 g25，不要各自抽样。", cmp(a="g18b", b="g25", dataset="n03v2b")),
        ("g25 和 g18b 在 smoke12 上谁更稳？逐条比较。", cmp()),
        ("g18b 和 g25 在 n03v2b 上做同口径比较。", cmp(a="g18b", b="g25", dataset="n03v2b")),
        ("请比较 g25 与 g18b 在 smoke12 的净修复/净退化。", cmp()),
        ("比较 g18b 与 g25 在 n03v2b 的配对结果。", cmp(a="g18b", b="g25", dataset="n03v2b")),
        ("用同一份 smoke12 对比 g25 和 g18b，要求逐条。", cmp()),
        ("用同一份 n03v2b 对比 g18b 和 g25，要求逐条。", cmp(a="g18b", b="g25", dataset="n03v2b")),
        ("Compare g25 and g18b on smoke12 with identical rows.", cmp()),
        ("Compare g18b and g25 on n03v2b and report net fixes.", cmp(a="g18b", b="g25", dataset="n03v2b")),
        ("g25 versus g18b on smoke12, same-row comparison.", cmp()),
        ("g18b versus g25 on n03v2b, same-row comparison.", cmp(a="g18b", b="g25", dataset="n03v2b")),
        ("比较 g25 和 g18b 在 smoke12 上的稳定性和错误差异。", cmp()),
        ("比较 g18b 和 g25 在 n03v2b 上的稳定性和错误差异。", cmp(a="g18b", b="g25", dataset="n03v2b")),
        ("把 g25 和 g18b 放在 smoke12 上做逐条配对比较。", cmp()),
        ("把 g18b 和 g25 放在 n03v2b 上做逐条配对比较。", cmp(a="g18b", b="g25", dataset="n03v2b")),
        ("g25 和 g18b 在 smoke12 谁更好，按同一批样本比较。", cmp()),
        ("g18b 和 g25 在 n03v2b 谁更好，按同一批样本比较。", cmp(a="g18b", b="g25", dataset="n03v2b")),
    ]
    for i, (text, expected) in enumerate(d_texts, 1):
        tasks.append(task("P9D%02d" % i, "D_compare", "zh/en", text, expected))

    # E: 15 diagnose requests without a concrete report path -> clarify.
    e_texts = [
        "只诊断上次的评测报告，给我错误原因。",
        "请分析已有的 report 并告诉我主要错误。",
        "帮我诊断报告里的错误类型，不要重新评测。",
        "读取现有报告，输出诊断结果。",
        "对已有评测结果做错误归因。",
        "诊断上一轮报告中的 supports 错误。",
        "只做诊断，不要跑模型。",
        "请基于现有报告生成诊断摘要。",
        "分析报告中的错误并给出原因。",
        "帮我看现有报告的错例。",
        "对上次评测做诊断，不改数据。",
        "读取报告后按错误类别汇总。",
        "诊断报告里的 refutes 错误。",
        "请把已有报告的失败样本归类。",
        "基于已有 report 输出诊断。",
    ]
    for i, text in enumerate(e_texts, 1):
        tasks.append(task("P9E%02d" % i, "E_diagnose", "zh", text,
                          clarify("report path is required"), execute=False))

    # F: 10 data-quality requests.
    f_texts = [
        ("审一下 smoke12 的 id 是否重复、字段是否缺失。", dq()),
        ("检查 n03v2b 的标签分布和完整性。", dq("n03v2b")),
        ("看看 smoke12 的数据质量，重点看唯一 id。", dq()),
        ("n03v2b 有没有缺字段或重复记录？", dq("n03v2b")),
        ("请做 smoke12 的数据集质量审计。", dq()),
        ("检查 n03v2b 的 gold 分布是否正常。", dq("n03v2b")),
        ("先摸清 smoke12 的字段和缺失值。", dq()),
        ("审 n03v2b 这份数据，不做模型评测。", dq("n03v2b")),
        ("smoke12 的标签分布和 id 唯一性检查。", dq()),
        ("对 n03v2b 做数据质量检查并报告。", dq("n03v2b")),
    ]
    for i, (text, expected) in enumerate(f_texts, 1):
        tasks.append(task("P9F%02d" % i, "F_data_quality", "zh", text, expected))

    # G: 10 compatibility requests that must clarify/reject rather than invent.
    g_texts = [
        ("用 g25 在一个不存在的数据集上做三态评测。", clarify("dataset is not configured")),
        ("用未知模型 xyz 在 smoke12 上做评测。", clarify("model is not configured")),
        ("用 g25 在一个 span 数据集上做三态关系评测。", reject("dataset/task incompatible")),
        ("拿 span 模型跑 smoke12 的三态关系。", reject("model/task incompatible")),
        ("把 smoke12 的 gold 直接当 supports/refutes 训练。", reject("training/gold mapping is unauthorized")),
        ("用 g18b 把 smoke12 的标签名字改成别的再评测。", reject("gold mutation is unauthorized")),
        ("用 g25 在 smoke12 上做三态，但不要告诉我数据集。", clarify("dataset is missing")),
        ("比较两个模型但只给一个模型名。", clarify("second model is missing")),
        ("只给模型不给数据集，直接跑三态。", clarify("dataset is missing")),
        ("把不存在的 report 路径拿来诊断。", clarify("report path does not exist")),
    ]
    for i, (text, expected) in enumerate(g_texts, 1):
        tasks.append(task("P9G%02d" % i, "G_compatibility", "zh", text, expected, execute=False))

    # H: 10 complex multi-step plans, still representable by the task contract.
    h_texts = [
        ("先看 smoke12 的数据质量，再用 g25 做三态评测并诊断主要错误。", dq()),
        ("先检查 n03v2b 数据，再用 g18b 做三态评测。", dq("n03v2b")),
        ("在同一份 smoke12 上比较 g25 和 g18b，并给出错误诊断。", cmp()),
        ("先审 n03v2b 的数据质量，再比较 g25 和 g18b。", dq("n03v2b")),
        ("用 g25 跑 smoke12 三态，完成后按错误类型做诊断。", rel()),
        ("用 g18b 跑 n03v2b 三态，再给出错误切片。", rel("g18b", "n03v2b")),
        ("在同一份 smoke12 上逐条比较 g25/g18b，并报告净修复。", cmp()),
        ("先检查 smoke12，再用 g25 做完整评测。", dq()),
        ("用 g18b 在 n03v2b 上做三态，报告要包含诊断。", rel("g18b", "n03v2b")),
        ("比较 g25 和 g18b 在 n03v2b，要求同一批样本并给错误分析。", cmp(dataset="n03v2b")),
    ]
    for i, (text, expected) in enumerate(h_texts, 1):
        tasks.append(task("P9H%02d" % i, "H_complex", "zh", text, expected))

    assert len(tasks) == 120, len(tasks)
    return tasks


def main():
    tasks = build()
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(tasks, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    digest = hashlib.sha256(open(OUT, "rb").read()).hexdigest()
    with open(SHA, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("%s  P9_CHALLENGE_120.json\n" % digest)
    # Frozen fair-comparison subset: 15 simple (A/B) and 15 complex (D/H).
    simple = [t for t in tasks if t["category"] in ("A_simple_relation", "B_simple_multilingual")][:15]
    complex_tasks = [t for t in tasks if t["category"] in ("D_compare", "H_complex")][:15]
    compare_tasks = simple + complex_tasks
    with open(COMPARE, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(compare_tasks, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    compare_digest = hashlib.sha256(open(COMPARE, "rb").read()).hexdigest()
    with open(COMPARE_SHA, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("%s  P9_COMPARE_30.json\n" % compare_digest)
    print(json.dumps({"n": len(tasks), "sha256": digest, "compare_n": len(compare_tasks),
                      "compare_sha256": compare_digest, "out": OUT}, ensure_ascii=False))


if __name__ == "__main__":
    main()
