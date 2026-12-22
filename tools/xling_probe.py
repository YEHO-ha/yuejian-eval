"""Cross-condition consistency probe (A/B on the SAME items, e.g. same evidence + zh vs yue claim).

Answers the question the multilingual workbench actually needs:
"if I only change the language of the claim (or of the evidence), how much does the system move,
 and is the movement symmetric or does it only ever lose?"

Input: two prediction files with the same `id` set, each row {id, probs:[...], gold?}.
Decoding: 3-class argmax (a 3-labelled `order` is used if present, else supports/refutes/insufficient).

Output: per-side accuracy & per-class recall, agreement, a 4-way transition table
(both_right / a_right_b_wrong / a_wrong_b_right / both_wrong) and the delta in pp.
Torch-free, no ML deps.
"""
import argparse
import json

DEFAULT_LABELS = ("supports", "refutes", "insufficient")


def _load(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def _pred(row, labels):
    order = row.get("order") or list(labels)
    probs = row["probs"]
    return order[max(range(len(probs)), key=lambda i: probs[i])]


def compare_conditions(rows_a, rows_b, labels=DEFAULT_LABELS):
    a = {r["id"]: r for r in rows_a}
    b = {r["id"]: r for r in rows_b}
    ids = [i for i in a if i in b]
    if not ids:
        raise ValueError("no shared ids between the two prediction files")

    def side(d):
        pred = {i: _pred(d[i], labels) for i in ids}
        gold = {i: (d[i].get("gold") or d[i].get("expected")) for i in ids}
        known = [i for i in ids if gold[i] in labels]
        acc = round(sum(pred[i] == gold[i] for i in known) / len(known), 4) if known else None
        per = {}
        for c in labels:
            n = sum(1 for i in known if gold[i] == c)
            per[c] = round(sum(1 for i in known if gold[i] == c and pred[i] == c) / n, 4) if n else None
        return pred, gold, {"n": len(known), "acc": acc, "recall": per}

    pa, ga, sa = side(a)
    pb, gb, sb = side(b)
    known = [i for i in ids if ga[i] in labels and gb[i] in labels]
    trans = {
        "both_right": sum(1 for i in known if pa[i] == ga[i] == pb[i]),
        "a_right_b_wrong": sum(1 for i in known if pa[i] == ga[i] != pb[i]),
        "a_wrong_b_right": sum(1 for i in known if pa[i] != ga[i] == pb[i]),
        "both_wrong": sum(1 for i in known if pa[i] != ga[i] and pb[i] != gb[i]),
    }
    return {
        "n_common": len(ids),
        "a": sa,
        "b": sb,
        "agreement": round(sum(1 for i in ids if pa[i] == pb[i]) / len(ids), 4),
        "delta_pp": round((sb["acc"] - sa["acc"]) * 100, 2) if sa["acc"] is not None and sb["acc"] is not None else None,
        "transitions": trans,
        "asymmetry": trans["a_right_b_wrong"] - trans["a_wrong_b_right"],
    }


def render_md(rep, title="跨条件一致性探针"):
    a, b = rep["a"], rep["b"]
    lines = ["# %s" % title, "",
             "| 侧 | n | 准确率 | supports 召回 | refutes 召回 | insufficient 召回 |",
             "|---|---:|---:|---:|---:|---:|"]
    for name, s in (("A", a), ("B", b)):
        r = s["recall"]
        fmt = lambda v: "—" if v is None else "%.4f" % v
        lines.append("| %s | %d | %s | %s | %s | %s |" % (
            name, s["n"], fmt(s["acc"]), fmt(r.get("supports")), fmt(r.get("refutes")), fmt(r.get("insufficient"))))
    t = rep["transitions"]
    lines += ["", "一致性 **%.4f**，Δ(B−A) **%+.2f pp**，不对称度（A 对 B 错 − A 错 B 对）= **%d**" % (
        rep["agreement"], rep["delta_pp"] or 0.0, rep["asymmetry"]), "",
        "转移表：两边都对 %d / A 对 B 错 **%d** / A 错 B 对 **%d** / 两边都错 %d" % (
            t["both_right"], t["a_right_b_wrong"], t["a_wrong_b_right"], t["both_wrong"]), "",
        "> 读法：不对称度显著为正说明「换条件后单向掉分」，不是随机波动。"]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="cross-condition consistency probe")
    ap.add_argument("--a", required=True, help="baseline predictions (e.g. zh claim)")
    ap.add_argument("--b", required=True, help="shifted predictions (e.g. yue claim)")
    ap.add_argument("--out")
    ap.add_argument("--md")
    ap.add_argument("--title", default="跨条件一致性探针")
    args = ap.parse_args(argv)
    rep = compare_conditions(_load(args.a), _load(args.b))
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if args.out:
        json.dump(rep, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if args.md:
        open(args.md, "w", encoding="utf-8").write(render_md(rep, args.title))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
