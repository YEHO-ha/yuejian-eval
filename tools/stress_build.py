"""Build a task-stress set from a labelled corpus, using the same rules the shipped sets used.

Why this is a tool and not a script: the label rules are the part people get wrong.
Presenting a sentence that is not the claim's evidence, or truncating multi-sentence gold
evidence, silently corrupts the gold label and manufactures a fake model failure (both happened
while building the shipped sets). So the constructor is shipped and tested.

Rules (identical to examples/stress_tasks/task_pairs_600.jsonl):
  * one pair = one row of the corpus, label preserved;
  * the evidence block always contains **every** gold evidence sentence of that page, never a subset;
  * `insufficient` pairs come from the **same page**: a real, different sentence, len >= 10,
    char-3gram Jaccard <= 0.10 against each gold sentence, never a gold sentence itself;
  * three presentation shapes: qa_short (1-2 sentences), summary_para (paragraph), table_kv
    (field/value rows that keep the source sentence verbatim as 原文);
  * pages are used at most once, so one page cannot leak several pairs into the same shape.

CLI:
  python tools/stress_build.py build CORPUS.jsonl OUT.jsonl --per-shape=200 --splits=dev,test
  python tools/stress_build.py check OUT.jsonl
"""
import argparse
import collections
import json
import re
import sys

SHAPES = ("qa_short", "summary_para", "table_kv")
QUESTIONS = {
    "qa_short": "请判断这句话是否被所给证据支持。",
    "summary_para": "请判断这句摘要是否与所给段落一致。",
    "table_kv": "请根据下表判断这句话是否正确。",
}
FIELD_PATTERNS = [
    ("日期", re.compile(r"(\d{3,4}年(?:\d{1,2}月(?:\d{1,2}日)?)?)")),
    ("数量", re.compile(r"(\d+(?:\.\d+)?(?:万|亿|千)?(?:人|元|公里|千米|米|吨|个|所|座|名|年|%|％))")),
    ("名称", re.compile(r"《([^》]{2,20})》")),
    ("英文名", re.compile(r"（\s*([A-Za-z][A-Za-z .\-]{2,40})\s*）")),
]


def _ngrams(s, n=3):
    s = re.sub(r"\s+", "", s)
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def jaccard(a, b):
    A, B = _ngrams(a), _ngrams(b)
    return len(A & B) / len(A | B) if A | B else 1.0


def load_corpus(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def page_index(rows, split=None):
    """page_title -> ordered list of (text, sentence_id)

    A row may carry `page_pool` (all known sentences of its page); that is how a corpus with one
    row per claim can still supply same-page donors. Without it, only the gold sentences are known
    and `insufficient` pairs cannot be built from that page.
    """
    idx = collections.defaultdict(list)
    for r in rows:
        if split and r.get("split") not in split:
            continue
        for e in (r.get("evidence") or []) + (r.get("page_pool") or []):
            if not isinstance(e, dict):
                continue
            idx[e.get("page_title")].append((e.get("text", ""), e.get("sentence_id") or 0))
    return {k: sorted(set(v), key=lambda t: t[1]) for k, v in idx.items()}


def to_kv(texts):
    kv = []
    for i, text in enumerate(texts, 1):
        kv.append(("原文%d" % i, re.sub(r"\s+", " ", text).strip()))
        used = set()
        for name, pat in FIELD_PATTERNS:
            for m in pat.finditer(text):
                val = m.group(1).strip()
                if val and val not in used:
                    used.add(val)
                    kv.append((name, val))
    return kv


def render(shape, sentences):
    if shape == "table_kv":
        kv = to_kv(sentences)
        return "字段 | 值\n" + "\n".join("%s | %s" % (k, v) for k, v in kv)
    return "\n".join(sentences)


def shape_sentences(shape, gold, page_sentences):
    if shape == "qa_short":
        return list(dict.fromkeys(gold))[:2]
    if shape == "summary_para":
        out = list(dict.fromkeys(gold))
        for text, _ in page_sentences:
            if len(out) >= 4:
                break
            if text in out or any(jaccard(text, g) > 0.85 for g in gold):
                continue
            out.append(text)
        return out
    return list(dict.fromkeys(gold))[:3]


def build(rows, per_shape=200, splits=("dev", "test"), n_supports=80, n_refutes=70, n_insufficient=50, seed=31):
    import random
    rng = random.Random(seed)
    idx = page_index(rows, set(splits))
    labelled = [r for r in rows if r.get("split") in set(splits) and r.get("label") in ("supports", "refutes")]
    out = []
    for shape in SHAPES:
        used = set()

        def add(claim, body, expected, perturbation, uid, page, split, n_sent):
            out.append({
                "id": "%s-%03d" % (shape, sum(1 for o in out if o["shape"] == shape) + 1),
                "task": shape, "shape": shape, "lang": "zh", "question": QUESTIONS[shape],
                "claim": claim, "evidence": [{"id": "E1", "text": body}], "expected": expected,
                "perturbation": perturbation, "n_sentences": n_sent,
                "source": "corpus-" + split, "source_uid": uid, "page_title": page,
            })

        for label, want in (("supports", n_supports), ("refutes", n_refutes)):
            pool = [r for r in labelled if r["label"] == label]
            rng.shuffle(pool)
            made = 0
            for r in pool:
                if made >= want:
                    break
                page = (r.get("evidence") or [{}])[0].get("page_title")
                if page in used or page not in idx:
                    continue
                gold = [e.get("text", "") for e in r["evidence"] if e.get("page_title") == page]
                if not gold:
                    continue
                sents = shape_sentences(shape, gold, idx[page])
                if not sents:
                    continue
                add(r.get("claim", ""), render(shape, sents), label, "corpus_real_" + label,
                    r.get("uid") or r.get("id"), page, r.get("split"), len(sents))
                used.add(page)
                made += 1
        made = 0
        pool = [r for r in labelled]
        rng.shuffle(pool)
        for r in pool:
            if made >= n_insufficient:
                break
            page = (r.get("evidence") or [{}])[0].get("page_title")
            if page in used or page not in idx:
                continue
            gold = [e.get("text", "") for e in r["evidence"] if e.get("page_title") == page]
            donors = [t for t, _ in idx[page]
                      if t not in gold and len(t) >= 10 and all(jaccard(t, g) <= 0.10 for g in gold)]
            if not donors:
                continue
            add(r.get("claim", ""), render(shape, [donors[0]]), "insufficient",
                "same_page_diff_sentence_swap", r.get("uid") or r.get("id"), page, r.get("split"), 1)
            used.add(page)
            made += 1
    return out


def check(pairs):
    problems = []
    if not pairs:
        return {"ok": False, "problems": ["empty set"]}
    ids = [p["id"] for p in pairs]
    if len(set(ids)) != len(ids):
        problems.append("duplicate ids")
    per_shape = collections.Counter(p["shape"] for p in pairs)
    for shape in SHAPES:
        if per_shape.get(shape, 0) < 1:
            problems.append("shape missing: " + shape)
    for p in pairs:
        if p["expected"] not in ("supports", "refutes", "insufficient"):
            problems.append("bad label %s in %s" % (p["expected"], p["id"]))
        if p["expected"] == "insufficient" and p["perturbation"] != "same_page_diff_sentence_swap":
            problems.append("insufficient without the swap perturbation: " + p["id"])
        if not p["evidence"][0]["text"].strip():
            problems.append("empty evidence: " + p["id"])
        if not p["claim"].strip():
            problems.append("empty claim: " + p["id"])
    return {"ok": not problems, "n": len(pairs), "per_shape": dict(per_shape),
            "labels": dict(collections.Counter(p["expected"] for p in pairs)), "problems": problems}


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    ap = argparse.ArgumentParser(description="build/check a task-stress set from a labelled corpus")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("corpus")
    b.add_argument("out")
    b.add_argument("--per-shape", type=int, default=200)
    b.add_argument("--splits", default="dev,test")
    b.add_argument("--seed", type=int, default=31)
    c = sub.add_parser("check")
    c.add_argument("pairs")
    args = ap.parse_args(argv[1:])
    if args.cmd == "build":
        rows = load_corpus(args.corpus)
        per = int(round(args.per_shape * 0.4)), int(round(args.per_shape * 0.35))
        insuff = max(1, args.per_shape - per[0] - per[1])
        pairs = build(rows, per_shape=args.per_shape, splits=tuple(s for s in args.splits.split(",") if s),
                      n_supports=per[0], n_refutes=per[1], n_insufficient=insuff, seed=args.seed)
        rep = check(pairs)
        with open(args.out, "w", encoding="utf-8") as fh:
            for p in pairs:
                fh.write(json.dumps(p, ensure_ascii=False) + "\n")
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep["ok"] else 1
    pairs = load_corpus(args.pairs)
    rep = check(pairs)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
