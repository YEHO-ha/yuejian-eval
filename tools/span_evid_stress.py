"""Character-localization evidence-count stress (K distractors) for the YueJian workbench.

Research grounding (EVIDSTRESS_20261225): for char-span localization, "feed ALL retrieved evidence"
collapses as soon as ONE distractor is mixed in (char AP .529->.279 at K=1, further down with K),
while selecting the passage whose text best COVERS the answer (coverage top-1) recovers it to ~oracle
(selector_acc .98). This module productises that measured failure mode + its training-free fix.

ML-free & offline: the per-passage per-char probabilities are INJECTED (a char-prob dump), so CI runs
a deterministic synthetic demo, and any real span backend (span_backend / span_dump) can feed it.

Input dump (JSONL, one row = one localized answer):
  {"id": str, "answer": str, "gold_spans": [[start,end],...],
   "passages": [ {"pid": str, "text": str, "correct": bool, "char_probs": [float]*len(answer)}, ... ]}
char_probs are probabilities that each answer char is hallucinated/baseless (same length as answer).

Arms per K (K = number of passages considered, correct + first K-1 distractors in listed order):
  oracle   : char probs from the CORRECT passage (K-independent upper bound)
  all      : per-char MAX over the K passages  ("use all retrieved evidence")
  selected : coverage top-1 passage's char probs  (training-free selector)

CLI: python tools/span_evid_stress.py --demo [--K 1,2,3,4] [--out r.json]
     python tools/span_evid_stress.py --dump my_dump.jsonl --K 1,2,3,4
"""
import argparse
import json
import random
import re
import sys

_TOKEN = re.compile(r"[0-9A-Za-z_]+|[\u3400-\u9fff]")


def _tokens(s):
    return _TOKEN.findall((s or "").lower())


def coverage(answer, passage):
    """Fraction of the answer's content tokens that also occur in the passage (0..1)."""
    at = [t for t in _tokens(answer) if len(t) >= 2 or re.match(r"[\u3400-\u9fff]", t)]
    if not at:
        at = _tokens(answer)
    if not at:
        return 0.0
    ps = set(_tokens(passage))
    return sum(1 for t in at if t in ps) / len(at)


def _gold_mask(answer, spans):
    m = [False] * len(answer)
    for se in (spans or []):
        a, b = int(se[0]), int(se[1])
        for i in range(max(0, a), min(len(answer), b)):
            m[i] = True
    return m


def _fit(probs, answer):
    """Pad/trim char probs to len(answer)."""
    p = list(probs or [])
    n = len(answer)
    if len(p) < n:
        p = p + [0.0] * (n - len(p))
    return p[:n]


def char_ap(probs, gold):
    idx = [i for i, g in enumerate(gold)]  # full-answer valid mask
    if not idx:
        return 0.0
    order = sorted(idx, key=lambda i: -probs[i])
    tp = fp = 0
    prec = []
    for i in order:
        if gold[i]:
            tp += 1
        else:
            fp += 1
        prec.append(tp / (tp + fp))
    npos = sum(1 for g in gold if g)
    if npos == 0 or tp == 0:
        return 0.0
    ap = 0.0
    prev = 0
    tp = 0
    for k, i in enumerate(order):
        if gold[i]:
            tp += 1
            rec = tp / npos
            ap += prec[k] * (rec - prev)
            prev = rec
    return float(ap)


def best_f1(probs, gold, thresholds=None):
    if thresholds is None:
        thresholds = [round(0.05 * i, 2) for i in range(1, 20)]
    best = 0.0
    for t in thresholds:
        tp = fp = fn = 0
        for p, g in zip(probs, gold):
            d = p >= t
            if d and g:
                tp += 1
            elif d and not g:
                fp += 1
            elif (not d) and g:
                fn += 1
        P = tp / (tp + fp) if tp + fp else 0.0
        R = tp / (tp + fn) if tp + fn else 0.0
        F = 2 * P * R / (P + R) if P + R else 0.0
        if F > best:
            best = F
    return best


def row_arms(row, K):
    """Return (oracle_ap, oracle_f1, all_ap, all_f1, sel_ap, sel_f1, selector_hit) for one row at K."""
    ans = row.get("answer") or ""
    if not ans:
        return None
    gold = _gold_mask(ans, row.get("gold_spans"))
    passages = row.get("passages") or []
    used = passages[:max(1, K)]
    correct = None
    for p in passages:
        if p.get("correct"):
            correct = p
            break
    if correct is None or not used:
        return None
    pc = _fit(correct.get("char_probs"), ans)
    o_ap, o_f1 = char_ap(pc, gold), best_f1(pc, gold)
    allp = [0.0] * len(ans)
    best_cov = -1.0
    selp = pc
    hit = False
    for p in used:
        pp = _fit(p.get("char_probs"), ans)
        allp = [max(a, b) for a, b in zip(allp, pp)]
        c = coverage(ans, p.get("text", ""))
        # tie-break: prefer the correct passage on equal coverage
        if c > best_cov or (c == best_cov and p is correct):
            best_cov = c
            selp = pp
            hit = bool(p is correct)
    a_ap, a_f1 = char_ap(allp, gold), best_f1(allp, gold)
    s_ap, s_f1 = char_ap(selp, gold), best_f1(selp, gold)
    return (o_ap, o_f1, a_ap, a_f1, s_ap, s_f1, hit)


def run(rows, K_list):
    """Aggregate mean char AP/F1 per arm per K, plus selector accuracy. Returns report dict."""
    n_by_k = {}
    acc = {K: {"oracle_ap": [], "oracle_f1": [], "all_ap": [], "all_f1": [],
               "sel_ap": [], "sel_f1": [], "hit": []} for K in K_list}
    oracle_seen = {"ap": [], "f1": []}
    for r in rows:
        for K in K_list:
            arms = row_arms(r, K)
            if arms is None:
                continue
            o_ap, o_f1, a_ap, a_f1, s_ap, s_f1, hit = arms
            acc[K]["oracle_ap"].append(o_ap); acc[K]["oracle_f1"].append(o_f1)
            acc[K]["all_ap"].append(a_ap); acc[K]["all_f1"].append(a_f1)
            acc[K]["sel_ap"].append(s_ap); acc[K]["sel_f1"].append(s_f1)
            acc[K]["hit"].append(1 if hit else 0)
    n_by_k = {K: len(acc[K]["all_ap"]) for K in K_list}

    def m(xs):
        return round(sum(xs) / len(xs), 4) if xs else 0.0
    out = {"n": len([r for r in rows if r.get("answer")]),
           "curve": {}}
    for K in K_list:
        out["curve"][str(K)] = {
            "oracle_AP": m(acc[K]["oracle_ap"]), "oracle_F1": m(acc[K]["oracle_f1"]),
            "all_AP": m(acc[K]["all_ap"]), "all_F1": m(acc[K]["all_f1"]),
            "sel_AP": m(acc[K]["sel_ap"]), "sel_F1": m(acc[K]["sel_f1"]),
            "selector_acc": m(acc[K]["hit"]), "n": n_by_k[K],
        }
    return out


def synthetic_demo(n=12, seed=17, n_distract=4):
    """Deterministic synthetic dump: correct passage probs spike on gold span; distractors are noise.
    Building the rows exercises the whole pipeline without any model."""
    rng = random.Random(seed)
    rows = []
    vocab = ["alpha", "beta", "gamma", "delta", "omega", "sigma", "theta", "kappa",
             "river", "market", "signal", "engine", "orbit", "cable", "token", "matrix"]
    for i in range(n):
        L = 60
        answer = " ".join(rng.choice(vocab) for _ in range(L))
        gs = rng.randrange(5, L - 10)
        ge = gs + rng.randrange(3, 8)
        # char spans in the flat string
        words = answer.split()
        starts = []
        pos = 0
        for w in words:
            starts.append(pos)
            pos += len(w) + 1
        a0 = starts[gs]
        a1 = starts[ge - 1] + len(words[ge - 1])
        gold = [[a0, a1]]
        # correct passage: overlaps most answer words
        correct_text = " ".join(words)
        cp = [0.02] * len(answer)
        for j in range(a0, a1):
            cp[j] = 0.9
        passages = [{"pid": "c", "text": correct_text, "correct": True, "char_probs": cp}]
        for d in range(n_distract):
            dtext = " ".join(rng.choice(vocab) for _ in range(L))
            dp = [round(rng.random(), 3) for _ in range(len(answer))]
            passages.append({"pid": "d%d" % d, "text": dtext, "correct": False, "char_probs": dp})
        rows.append({"id": "demo%d" % i, "answer": answer, "gold_spans": gold, "passages": passages})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="Character-localization evidence-count stress (K distractors)")
    ap.add_argument("--dump", default=None, help="JSONL char-prob dump (schema in module docstring)")
    ap.add_argument("--demo", action="store_true", help="run the deterministic synthetic demo")
    ap.add_argument("--K", default="1,2,3,4")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    K_list = [int(x) for x in args.K.split(",") if x.strip()]
    if args.demo:
        rows = synthetic_demo()
    elif args.dump:
        rows = [json.loads(l) for l in open(args.dump, encoding="utf-8-sig") if l.strip()]
    else:
        print("provide --dump FILE or --demo", file=sys.stderr)
        return 2
    rep = run(rows, K_list)
    rep["source"] = "demo" if args.demo else args.dump
    print(json.dumps(rep, ensure_ascii=False))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
