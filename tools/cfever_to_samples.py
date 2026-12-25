"""CFEVER -> YueJian Eval samples 适配器（relation-only / 句级开源数据集接入）。

CFEVER、RAGTruth-NLI 等是 **句级 relation、无字符 span、也无人工证据选择标注** 的数据集。

0.5.33 及更早的本适配器为了骗过旧 schema，把 refutes 的 span 设成【整句占位】
(start=0,end=len(answer),text=answer)、supports 用空 span、insufficient 用空 evidence_ids——
**这是把关系金标伪造成 span 真值 / 把"证据不足"伪造成"没有证据"**，属于 P0 缺陷。本版按
「关系真值独立于 span 真值」重写：

  - reference.relation  = 关系金标（supports/refutes/insufficient），唯一真实的标注；
  - reference.spans          = null  —— 无人工 span 标注（未知），**不再造整句占位**；supports 也未知，
                               除非来源能证明确认空 span；
  - reference.evidence_ids   = null  —— 无人工 gold 证据选择（未知）；**insufficient ≠ 没有证据**；
  - reference.span_status / evidence_status = "unknown"  显式标注；
  - provided_evidence_ids    = 实际输入里给了的证据 id（已知，是"给了什么"，不是"金标该选什么"）；
  - relation_only = true。

下游：关系指标照常计算；span / 引用指标分母为 0 → NA（不计占位/伪标签），训练准入拒绝把 null
span 当占位 span 用。

CLI: python tools/cfever_to_samples.py IN.jsonl OUT.jsonl
（IN 字段: id, evidence(str), claim, expected|gold）
"""
import json
import sys

REL_LABELS = ("supports", "refutes", "insufficient")


def convert_one(r):
    rel = r.get("expected") or r.get("gold")
    if rel not in REL_LABELS:
        raise ValueError("bad label %r for id %r" % (rel, r.get("id")))
    ans = r["claim"]
    evid = [{"id": "e0", "text": r["evidence"]}]
    return {
        "id": r["id"],
        "group_id": r.get("group_id") or r["id"],
        "lang": r.get("lang") or "zh",
        "question": "请判断这句话是否被所给证据支持。",
        "answer": ans,
        "evidence": evid,
        # relation-only: relationship is real, but span/evidence-selection truth is UNKNOWN, not empty.
        "provided_evidence_ids": [e["id"] for e in evid],
        "relation_only": True,
        "reference": {
            "relation": rel,
            "spans": None,
            "evidence_ids": None,
            "span_status": "unknown",
            "evidence_status": "unknown",
            "relation_only": True,
        },
    }


def convert(in_path, out_path):
    n = 0
    with open(in_path, encoding="utf-8-sig") as fin, \
            open(out_path, "w", encoding="utf-8", newline="\n") as f:
        for line in fin:
            if not line.strip():
                continue
            f.write(json.dumps(convert_one(json.loads(line)), ensure_ascii=False) + "\n")
            n += 1
    return n


def main(argv):
    if len(argv) != 3:
        print("usage: cfever_to_samples.py IN.jsonl OUT.jsonl", file=sys.stderr)
        return 2
    n = convert(argv[1], argv[2])
    print("converted", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
