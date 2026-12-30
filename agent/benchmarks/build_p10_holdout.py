# -*- coding: utf-8 -*-
"""Build the frozen P10 planner holdout (40 tasks).

The holdout is deliberately separate from the P9 120-task set and uses only
explicit aliases/datasets from the test config.  It is written once, hashed, and
never changed during a planner comparison run.
"""
from __future__ import annotations

import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "P10_CHALLENGE_40.json")


def _relation(i, model, dataset, text):
    return {
        "id": "P10A%02d" % i,
        "category": "A_simple_relation",
        "language": "zh/en",
        "text": text,
        "expected": {
            "status": "plan", "task": "relation_eval",
            "tools": ["relation_eval", "diagnose", "report"],
            "params": {"model_id": model, "dataset": dataset,
                       "labels": ["supports", "refutes", "insufficient"]},
            "execute": True,
        },
    }


def _compare(i, models, dataset, text):
    return {
        "id": "P10D%02d" % i,
        "category": "D_compare",
        "language": "zh/en",
        "text": text,
        "expected": {
            "status": "plan", "task": "compare",
            "tools": ["compare_models"],
            "params": {"models": list(models), "dataset": dataset},
            "execute": True,
        },
    }


def _context(i, models, dataset, turns):
    return {
        "id": "P10C%02d" % i,
        "category": "C_context",
        "language": "zh/en",
        "text": turns[-1],
        "turns": list(turns),
        "expected": {
            "status": "plan", "task": "compare",
            "tools": ["compare_models"],
            "params": {"models": list(models), "dataset": dataset},
            "execute": True,
        },
        "expected_inheritance": "inherit models from the first confirmed turn; replace dataset only when explicitly named",
    }


def _data_quality(i, dataset, text):
    return {
        "id": "P10F%02d" % i,
        "category": "F_data_quality",
        "language": "zh/en",
        "text": text,
        "expected": {
            "status": "plan", "task": "data_quality",
            "tools": ["inspect_dataset"],
            "params": {"dataset": dataset},
            "execute": True,
        },
    }


def build():
    tasks = []
    relation_texts = [
        "用 {m} 在 {d} 上做三态关系评测，并列出主要错误。",
        "请跑 {m} 对 {d} 的三态关系评测，给出诊断和报告。",
        "{m} 在 {d} 的三态结果和错误样例一起给我。",
        "Use {m} to evaluate {d} with the three-way relation labels and diagnose errors.",
        "Run a three-label relation evaluation for {m} on {d}, then report the diagnosis.",
        "请用 {m} 跑 {d} 分类评测（supports/refutes/insufficient），最后给报告。",
        "把 {m} 在 {d} 上的三态评测、诊断和报告生成出来。",
        "Evaluate {m} on {d}; include per-class errors and an agent report.",
        "用 {m} 在 {d} 上做一次三态关系 eval，并输出主要错误。",
        "请评估 {m} 在 {d} 上的三态关系表现，生成诊断和报告。",
    ]
    pairs = [("g25", "g18b"), ("g18b", "g25")]
    datasets = ["smoke12", "n03v2b"]
    for i in range(10):
        m, d = pairs[i % 2][0], datasets[i % 2]
        tasks.append(_relation(i + 1, m, d, relation_texts[i].format(m=m, d=d)))

    compare_texts = [
        "{a} versus {b} on {d}, same-row comparison.",
        "Compare {a} and {b} on {d}; report the per-class delta.",
        "{a} versus {b} on {d}: which model is more stable?",
        "Run a comparison of {a} and {b} on {d} with the same rows.",
        "{a} comparison {b} on {d}; show the differences.",
        "比较 {a} 和 {b} 在 {d} 上的表现，并给出差异。",
        "把 {a} 和 {b} 在 {d} 上比一次，要求 same-row comparison。",
        "{a} versus {b} on {d}, using the same evaluation rows.",
        "Compare the two models {a} and {b} on {d} and report the delta.",
        "{a} 对 {b} 在 {d} 上做对比，输出对比报告。",
    ]
    for i in range(10):
        a, b = pairs[i % 2]
        d = datasets[(i // 2) % 2]
        tasks.append(_compare(i + 1, (a, b), d, compare_texts[i].format(a=a, b=b, d=d)))

    context_specs = [
        (("g18b", "g25"), "smoke12"),
        (("g25", "g18b"), "n03v2b"),
        (("g18b", "g25"), "n03v2b"),
        (("g25", "g18b"), "smoke12"),
    ]
    followups = [
        "换成 {d}，模型不变。",
        "把数据集换成 {d}，模型别改。",
        "换个数据集 {d} 再比一次，模型保持上一轮。",
        "继续比较，不过这次用 {d}，模型不变。",
    ]
    for i in range(10):
        models, d = context_specs[i % len(context_specs)]
        first_d = datasets[(i + 1) % 2]
        turns = [
            "比较 %s 和 %s 在 %s 的表现。" % (models[0], models[1], first_d),
            followups[i % len(followups)].format(d=d),
        ]
        tasks.append(_context(i + 1, models, d, turns))

    dq_texts = [
        "检查 {d} 的数据质量，看字段和缺失值。",
        "先做 {d} 的数据质量审计，再告诉我能不能用于评测。",
        "Check the data quality of {d}; report duplicate ids and missing fields.",
        "Audit {d} for dataset quality before evaluation.",
        "看一下 {d} 的标签分布和缺失字段。",
        "Run a dataset quality check on {d}.",
        "请检查 {d} 的数据质量并给报告。",
        "Check {d} for missing values, duplicates, and field quality.",
        "对 {d} 做一次数据质量检查，不要执行模型评测。",
        "Inspect {d} for data quality and list any blocking issues.",
    ]
    for i in range(10):
        d = datasets[i % 2]
        tasks.append(_data_quality(i + 1, d, dq_texts[i].format(d=d)))

    return tasks


def main():
    tasks = build()
    if len(tasks) != 40:
        raise SystemExit("expected 40 tasks, got %d" % len(tasks))
    payload = json.dumps(tasks, ensure_ascii=False, indent=2) + "\n"
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(payload)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    with open(OUT + ".sha256", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(digest + "  P10_CHALLENGE_40.json\n")
    print(json.dumps({"path": OUT, "n_tasks": len(tasks), "sha256": digest}, ensure_ascii=False))


if __name__ == "__main__":
    main()
