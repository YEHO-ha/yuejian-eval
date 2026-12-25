"""Relation-level evidence-count stress (K distractors) for the YueJian workbench — the relation twin of
`span_evid_stress` (character localization). Research grounding (SELECTION_PREREQ_20261225): "use ALL
retrieved evidence" collapses relation accuracy as soon as ONE distractor is mixed in (devN03v2b 600,
g25s4500: acc .807->.402 at K=2, both mean and most-confident aggregators), while a training-free
answer-COVERAGE top-1 selector recovers to ~oracle (.80-.81).

ML-free & offline: per-(claim,evidence) relation probabilities are INJECTED (a prob dump), so CI runs a
deterministic synthetic demo, and any real relation backend can feed it.

Input dump (JSONL, one row = one claim with K candidate evidences):
  {"id": str, "claim": str, "gold": "supports|refutes|insufficient",
   "candidates": [ {"pid": str, "text": str, "correct": bool, "probs": [p_sup, p_ref, p_ins]}, ... ]}
probs order is FIXED: ["supports", "refutes", "insufficient"] (each row = 3 floats summing ~1).

Arms per K (K = number of candidate evidences considered, correct + first K-1 distractors as listed):
  oracle     : the CORRECT candidate's argmax (K-independent upper bound)
  all_mean   : per-class MEAN of the K candidates' probs -> argmax   ("use all evidence", average)
  all_maxcf  : the candidate with the highest top-prob -> its argmax  ("use most confident evidence")
  selected   : the answer-COVERAGE top-1 candidate -> argmax          (training-free selector)
Report accuracy vs gold per arm per K, plus selector_acc.

CLI: python tools/rel_evid_stress.py --demo [--K 1,2,3,4,5] [--out r.json]
     python tools/rel_evid_stress.py --dump my_prob_dump.jsonl --K 1,2,3,4,5
"""
import argparse
import json
import random
import re
import sys

LABELS = ["supports", "refutes", "insufficient"]
_TOKEN = re.compile(r"[0-9A-Za-z_]+|[\u3400-\u9fff]")


def _tokens(s):
    return _TOKEN.findall((s or "").lower())


def coverage(claim, text):
    """Fraction of the claim's content tokens that also occur in the evidence text (0..1)."""
    ct = [t for t in _tokens(claim) if len(t) >= 2 or re.match(r"[\u3400-\u9fff]", t)]
    if not ct:
        ct = _tokens(claim)
    if not ct:
        return 0.0
    ts = set(_tokens(text))
    return sum(1 for t in ct if t in ts) / len(ct)


def _argmax(pv):
    best = 0
    for k in range(1, len(pv)):
        if pv[k] > pv[best]:
            best = k
    return LABELS[best]


def _norm_prob(pv):
    p = list(pv or [])
    if len(p) < 3:
        p = p + [0.0] * (3 - len(p))
    p = p[:3]
    return p


def row_arms(row, K):
    """Return (oracle_correct, all_mean_correct, all_maxcf_correct, selected_correct, selector_hit)."""
    cands = row.get("candidates") or []
    if not cands:
        return None
    gold = row.get("gold")
    used = cands[:max(1, K)]
    correct = None
    for c in cands:
        if c.get("correct"):
            correct = c
            break
    if correct is None:
        return None
    pc = _norm_prob(correct.get("probs"))
    oracle_ok = _argmax(pc) == gold
    # all_mean
    used_p = [_norm_prob(c.get("probs")) for c in used]
    mean = [sum(p[k] for p in used_p) / len(used_p) for k in range(3)]
    all_mean_ok = _argmax(mean) == gold
    # all_maxcf
    jcf = max(range(len(used_p)), key=lambda t: max(used_p[t]))
    all_maxcf_ok = _argmax(used_p[jcf]) == gold
    # selected: coverage top-1 (tie-break prefer correct)
    best_cov = -1.0
    sel_idx = 0
    for t, c in enumerate(used):
        cv = coverage(row.get("claim", ""), c.get("text", ""))
        if cv > best_cov or (cv == best_cov and c is correct):
            best_cov = cv
            sel_idx = t
    selected_ok = _argmax(used_p[sel_idx]) == gold
    hit = used[sel_idx] is correct
    return (oracle_ok, all_mean_ok, all_maxcf_ok, selected_ok, hit)


def run(rows, K_list):
    """Aggregate accuracy per arm per K. Returns report dict."""
    acc = {K: {"oracle": [], "all_mean": [], "all_maxcf": [], "selected": [], "hit": []} for K in K_list}
    for r in rows:
        for K in K_list:
            arms = row_arms(r, K)
            if arms is None:
                continue
            o, am, ac, se, hit = arms
            acc[K]["oracle"].append(o)
            acc[K]["all_mean"].append(am)
            acc[K]["all_maxcf"].append(ac)
            acc[K]["selected"].append(se)
            acc[K]["hit"].append(1 if hit else 0)

    def m(xs):
        return round(sum(xs) / len(xs), 4) if xs else 0.0

    curve = {}
    for K in K_list:
        curve[str(K)] = {
            "oracle": m(acc[K]["oracle"]),
            "all_mean": m(acc[K]["all_mean"]),
            "all_maxcf": m(acc[K]["all_maxcf"]),
            "selected": m(acc[K]["selected"]),
            "selector_acc": m(acc[K]["hit"]),
            "n": len(acc[K]["selected"]),
        }
    return {"n": len([r for r in rows if r.get("candidates")]), "curve": curve}


def synthetic_demo(n=12, seed=17, n_distract=4):
    """Deterministic relation prob dump: correct candidate supports the claim (high p_sup, covers claim);
    distractors are refutes-leaning with no claim coverage. Exercises the whole pipeline ML-free."""
    rng = random.Random(seed)
    vocab = ["alpha", "beta", "gamma", "delta", "omega", "sigma", "theta", "kappa",
             "river", "market", "signal", "engine", "orbit", "cable", "token", "matrix"]
    rows = []
    for i in range(n):
        claim = " ".join(rng.choice(vocab) for _ in range(12))
        gold = "supports"
        correct = {"pid": "c", "text": claim, "correct": True,
                   "probs": [0.62, 0.20, 0.18]}
        cands = [correct]
        for d in range(n_distract):
            dtext = " ".join(rng.choice(vocab) for _ in range(12))
            cands.append({"pid": "d%d" % d, "text": dtext, "correct": False,
                          "probs": [0.02, 0.96, 0.02]})
        rows.append({"id": "demo%d" % i, "claim": claim, "gold": gold, "candidates": cands})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="Relation-level evidence-count stress (K distractors)")
    ap.add_argument("--dump", default=None, help="JSONL relation prob dump (schema in module docstring)")
    ap.add_argument("--demo", action="store_true", help="run the deterministic synthetic demo")
    ap.add_argument("--K", default="1,2,3,4,5")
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
