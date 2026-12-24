"""Controlled counterfactual stress sets: local contradictions you can PROVE, and their audit.

Two manipulations, both applied to a *gold-SUPPORTS* pair whose claim shares the token with the evidence:

  number    - change one number in the evidence (claim keeps the original)  -> gold becomes `refutes`
  direction - flip one direction word in the evidence (增长<->下降 ...)      -> gold becomes `refutes`

Each manipulated row is emitted together with an untouched CONTROL row from the same source, so the two arms
are paired: control tells you how well the model accepts that kind of claim at all, alter tells you whether it
notices the contradiction. These rows are CONTROLLED (synthetic), never to be reported as natural data.

Row contract in: {"id", "claim", "evidence": str | [{"text": ...}], "label"?: "supports"}
Row contract out: {"id", "shape": "<kind>_control" | "<kind>_alter", "expected", "claim", "evidence", "uid"?}

Usage:
  python tools/counterfactual_build.py build CORPUS.jsonl OUT.jsonl [--kinds number,direction] [--per-kind 300]
  python tools/counterfactual_build.py audit PAIRS.jsonl PREDS.jsonl
"""
import argparse
import json
import random
import re

CN_DIGIT = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
NUM_RE = re.compile(r"[0-9]+(?:\.[0-9]+)?")

DIRECTION_PAIRS = [
    ("增长", "下降"), ("下降", "增长"), ("增加", "减少"), ("减少", "增加"),
    ("上升", "下跌"), ("下跌", "上升"), ("提高", "降低"), ("降低", "提高"),
    ("扩大", "缩小"), ("缩小", "扩大"), ("高于", "低于"), ("低于", "高于"),
    ("超过", "低于"), ("多于", "少于"), ("少于", "多于"), ("大于", "小于"), ("小于", "大于"),
    # traditional forms (the CFEVER corpus is traditional Chinese)
    ("增長", "下降"), ("下降", "增長"), ("增加", "減少"), ("減少", "增加"),
    ("上升", "下跌"), ("下跌", "上升"), ("提高", "降低"), ("降低", "提高"),
    ("擴大", "縮小"), ("縮小", "擴大"), ("高於", "低於"), ("低於", "高於"),
    ("超過", "低於"), ("多於", "少於"), ("少於", "多於"), ("大於", "小於"), ("小於", "大於"),
]


def numerals(text):
    return NUM_RE.findall(text or "")


def perturb_number(text, token):
    """Replace the first `token` with a different value of the same style; None if not applicable."""
    if not token or token not in (text or ""):
        return None
    if re.fullmatch(r"[0-9]+", token):
        v = int(token)
        new = str(v + 1 if v < 9 else (v * 2 if v else 3))
    elif re.fullmatch(r"[0-9]+\.[0-9]+", token):
        new = "%.1f" % (float(token) * 2 + 0.3)
    elif len(token) == 1 and token in CN_DIGIT:
        nv = (CN_DIGIT[token] + 1) % 10 or 1
        new = {v: k for k, v in CN_DIGIT.items()}[nv]
    else:
        return None
    out = text.replace(token, new, 1)
    return out if out != text else None


def _bigrams(s):
    s = re.sub(r"\s+", "", s or "")
    return {s[i:i + 2] for i in range(len(s) - 1)}


def _overlap(a, b):
    ba = _bigrams(a)
    return len(ba & _bigrams(b)) / max(1, len(ba))


def flip_direction(claim, evidence, min_overlap=0.5, max_claim_len=60):
    """Flip one direction word inside the evidence sentence that plausibly supports the claim.

    Guards (all required, otherwise returns None): the word occurs exactly once in claim and in that
    sentence, the antonym is absent from the sentence, and the sentence overlaps the claim enough to be the
    same proposition - so the flip lands on the claimed statement instead of a nearby one.
    """
    if len(claim or "") > max_claim_len:
        return None
    sents = [s for s in re.split(r"[。；！？;!?]", evidence or "") if s.strip()]
    for a, b in DIRECTION_PAIRS:
        if (claim or "").count(a) != 1:
            continue
        for s in sents:
            if s.count(a) == 1 and b not in s and _overlap(claim, s) >= min_overlap:
                new_s = s.replace(a, b, 1)
                new_ev = evidence.replace(s, new_s, 1)
                if new_ev != evidence:
                    return new_ev, "%s->%s" % (a, b)
    return None


def _ev_text(row):
    ev = row.get("evidence")
    if isinstance(ev, list):
        return "\n".join((e.get("text", "") if isinstance(e, dict) else str(e)) for e in ev)
    return ev or ""


def _ev_out(text, row):
    ev = row.get("evidence")
    if isinstance(ev, list) and ev and isinstance(ev[0], dict):
        return [{"text": text, "page_title": ev[0].get("page_title", "")}]
    return [{"text": text}]


def build(rows, kinds=("number", "direction"), per_kind=300, seed=17, max_claim_len=60):
    """Emit paired control/alter rows for each requested manipulation kind."""
    rng = random.Random(seed)
    out = []
    for kind in kinds:
        made = 0
        pool = [r for r in rows if (r.get("label") or "supports") == "supports"]
        rng.shuffle(pool)
        for r in pool:
            if made >= per_kind:
                break
            claim = r.get("claim", "")
            ev = _ev_text(r)
            if not claim or not ev:
                continue
            if kind == "number":
                common = [t for t in numerals(claim) if t in ev]
                if not common:
                    continue
                new_ev = perturb_number(ev, common[0])
                token = common[0]
                if not new_ev:
                    continue
            elif kind == "direction":
                got = flip_direction(claim, ev, max_claim_len=max_claim_len)
                if not got:
                    continue
                new_ev, token = got
            else:
                raise ValueError("unknown kind: " + kind)
            uid = r.get("uid") or r.get("id") or str(made)
            base = {"uid": uid, "claim": claim, kind + "_token": token,
                    "source": r.get("source") or r.get("split") or ""}
            out.append({**base, "id": "ctl-%s-%s" % (kind, uid), "shape": kind + "_control",
                        "expected": "supports", "evidence": _ev_out(ev, r)})
            out.append({**base, "id": "alt-%s-%s" % (kind, uid), "shape": kind + "_alter",
                        "expected": "refutes", "evidence": _ev_out(new_ev, r)})
            made += 1
        if made < per_kind:
            pass  # quiet: callers report made counts from the output
    return out


def audit(pairs, preds):
    """Accuracy per arm and, crucially, the paired control-vs-alter gap."""
    rep = {"arms": {}, "n": len(pairs)}
    by = {}
    for p in pairs:
        by.setdefault(p["shape"], []).append(p)
    for shape, ps in sorted(by.items()):
        n = len(ps)
        ok = sum(1 for p in ps if (preds.get(p["id"]) or {}).get("relation") == p["expected"])
        conf = {}
        for p in ps:
            got = (preds.get(p["id"]) or {}).get("relation", "missing")
            conf[got] = conf.get(got, 0) + 1
        rep["arms"][shape] = {"n": n, "correct": ok,
                              "accuracy": round(ok / n, 4) if n else None, "pred_dist": conf}
    gaps = {}
    for kind in sorted({s.rsplit("_", 1)[0] for s in by}):
        c, a = by.get(kind + "_control"), by.get(kind + "_alter")
        if not c or not a:
            continue
        ca = rep["arms"][kind + "_control"]["accuracy"]
        aa = rep["arms"][kind + "_alter"]["accuracy"]
        gaps[kind] = {"control_acc": ca, "alter_acc": aa,
                      "detection_gap_pp": round((aa - ca) * 100, 1) if ca is not None and aa is not None else None}
    rep["paired_gap"] = gaps
    return rep


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build and audit controlled counterfactual stress sets.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="CORPUS OUT")
    b.add_argument("--corpus", default=None)
    b.add_argument("--out", default=None)
    b.add_argument("--kinds", default="number,direction")
    b.add_argument("--per-kind", type=int, default=300)
    b.add_argument("--seed", type=int, default=17)
    b.add_argument("--max-claim-len", type=int, default=60)
    b.add_argument("pos", nargs="*")
    a = sub.add_parser("audit", help="PAIRS PREDS")
    a.add_argument("pos", nargs="*")
    ns = ap.parse_args(argv)
    if ns.cmd == "build":
        corpus = ns.corpus or (ns.pos[0] if ns.pos else None)
        out = ns.out or (ns.pos[1] if len(ns.pos) > 1 else None)
        if not corpus or not out:
            ap.error("build needs CORPUS and OUT")
        rows = _load(corpus)
        pairs = build(rows, kinds=[k.strip() for k in ns.kinds.split(",") if k.strip()],
                      per_kind=ns.per_kind, seed=ns.seed, max_claim_len=ns.max_claim_len)
        with open(out, "w", encoding="utf-8") as fh:
            for p in pairs:
                fh.write(json.dumps(p, ensure_ascii=False) + "\n")
        counts = {}
        for p in pairs:
            counts[p["shape"]] = counts.get(p["shape"], 0) + 1
        print(json.dumps({"n": len(pairs), "shapes": counts, "out": out}, ensure_ascii=False))
        return 0 if pairs else 1
    if ns.cmd == "audit":
        if len(ns.pos) < 2:
            ap.error("audit needs PAIRS and PREDS")
        print(json.dumps(audit(_load(ns.pos[0]), {r["id"]: r for r in _load(ns.pos[1])}),
                         ensure_ascii=False, indent=2))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
