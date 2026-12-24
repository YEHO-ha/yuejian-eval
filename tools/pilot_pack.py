"""Build a blind annotation pilot packet from an evaluation set, and score it when it comes back.

Why: the protocol says the pilot floor is 80 items, the sheets must be blind (no gold, no model hints), and the
answer key must never travel with the packet. This tool makes that mechanical instead of a promise:

  make   - pick n items (half from the model's most uncertain rows, half at random), write:
             <out>/pilot_items.jsonl   id / claim / evidence + empty label fields  (this is what annotators get)
             <out>/pilot_key.json      id -> gold + model prediction + margin      (SEALED: do not hand out)
             <out>/pilot_README.md     instructions, kappa plan, and what not to do
  check  - verify a packet on disk carries no gold/scores (leakage guard before you hand it out)
  score  - filled sheets in, gold + agreement + model-vs-expert report out

Labels are the project's three: supports / refutes / insufficient.

Usage:
  python tools/pilot_pack.py make --data data600.jsonl --probs probs600.jsonl --n 80 --out pilot/
  python tools/pilot_pack.py check --items pilot/pilot_items.jsonl
  python tools/pilot_pack.py score --sheet A=a.jsonl --sheet B=b.jsonl --key pilot/pilot_key.json
"""
import argparse
import json
import os
import random

LABELS = ("supports", "refutes", "insufficient")
FORBIDDEN_IN_ITEMS = ("gold", "label", "probs", "pred", "prediction", "scores", "expected", "margin", "relation")


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _evtext(row):
    ev = row.get("evidence")
    if isinstance(ev, list):
        return "\n".join(e.get("text", "") if isinstance(e, dict) else str(e) for e in ev)
    return ev or ""


def _top_margin(rec):
    order, probs = rec.get("order"), rec.get("probs")
    if not probs:
        return None, None
    top = max(range(len(probs)), key=lambda i: probs[i])
    second = max((i for i in range(len(probs)) if i != top), key=lambda i: probs[i])
    return order[top], probs[top] - probs[second]


def select(rows, probs, n=80, seed=17, uncertain_frac=0.5, split=None):
    """Half uncertainty-first (lowest top-1 margin), half uniform. Returns (items, key) dicts."""
    rng = random.Random(seed)
    pmap = {str(r["id"]): r for r in (probs or [])}
    cand = []
    for r in rows:
        if split and split not in str(r.get("source") or r.get("split") or ""):
            continue
        pred, margin = _top_margin(pmap.get(str(r["id"]), {}))
        cand.append({"row": r, "pred": pred, "margin": margin})
    if not cand:
        raise SystemExit("no candidate rows (check --data / --split)")

    n = min(n, len(cand))
    n_unc = int(round(n * uncertain_frac))
    with_margin = [c for c in cand if c["margin"] is not None]
    with_margin.sort(key=lambda c: c["margin"])
    picked, seen = [], set()
    for c in with_margin[:n_unc]:
        picked.append(c)
        seen.add(str(c["row"]["id"]))
    rest = [c for c in cand if str(c["row"]["id"]) not in seen]
    rng.shuffle(rest)
    picked.extend(rest[: n - len(picked)])
    picked.sort(key=lambda c: str(c["row"]["id"]))

    items, key = [], {}
    n_unc_picked = 0
    unc_ids = set()
    for c in with_margin[:n_unc]:
        unc_ids.add(str(c["row"]["id"]))
    for c in picked:
        r = c["row"]
        rid = str(r["id"])
        if rid in unc_ids:
            n_unc_picked += 1
        items.append({"id": rid, "claim": r.get("claim", ""), "evidence": _evtext(r),
                      "label": None, "confidence": None, "note": "", "annotator": ""})
        key[rid] = {"gold": r.get("gold") or r.get("expected"),
                    "model_prediction": c["pred"],
                    "model_margin": None if c["margin"] is None else round(c["margin"], 4),
                    "selection": "uncertainty" if rid in unc_ids else "random",
                    "shape": r.get("shape"), "source": r.get("source") or r.get("split")}
    return items, key, n_unc_picked


README = """# Blind annotation pilot ({n} items)

**Do not open `pilot_key.json` before you finish.** It holds the gold label and the model's own prediction;
seeing either turns the pilot into an anchoring test instead of an agreement test.

## What to do
1. Fill only `label` (supports / refutes / insufficient) and `confidence` (1 rough / 2 fairly sure / 3 sure),
   plus optional `note` and your `annotator` name. **Never edit `claim` or `evidence`.**
2. Judge by `docs/ANNOTATION_PROTOCOL.md`: core fact first; contradiction -> refutes; full coverage -> supports;
   everything else (partial coverage, same topic, needs outside knowledge) -> insufficient.
3. No model suggestion is included on purpose. If you want to measure anchoring, run a second sheet with
   suggestions enabled and compare - but the primary sheet stays blind.

## After annotating
```bash
python tools/pilot_pack.py check --items pilot_items.jsonl      # leakage guard
python tools/agreement.py fleiss --sheet A=a.jsonl --sheet B=b.jsonl
python tools/pilot_pack.py score --sheet A=a.jsonl --sheet B=b.jsonl --key pilot_key.json
```

## Reading the result (fixed before we look)
- Pilot floor is **80 items**: at kappa ~0.70 that is a 95% CI half-width of about +-0.10. Fewer items cannot
  support a conclusion either way.
- Ties (1-1-1) are not voted: they go to `unresolved` and are adjudicated by a third person or a protocol fix.
- Report kappa together with n, kappa type, number of annotators and how many items were unresolved.
- If disagreements cluster on the insufficient <-> supports boundary, revise the protocol **before** scaling up.
"""


def make(data_path, probs_path=None, n=80, out_dir="pilot", seed=17, uncertain_frac=0.5, split=None):
    rows = _load(data_path)
    probs = _load(probs_path) if probs_path else None
    items, key, n_unc = select(rows, probs, n=n, seed=seed, uncertain_frac=uncertain_frac, split=split)
    os.makedirs(out_dir, exist_ok=True)
    items_path = os.path.join(out_dir, "pilot_items.jsonl")
    key_path = os.path.join(out_dir, "pilot_key.json")
    readme_path = os.path.join(out_dir, "pilot_README.md")
    with open(items_path, "w", encoding="utf-8") as fh:
        for it in items:
            fh.write(json.dumps(it, ensure_ascii=False) + "\n")
    with open(key_path, "w", encoding="utf-8") as fh:
        json.dump({"_sealed": "answer key - do not give to annotators", "items": key}, fh,
                  ensure_ascii=False, indent=2)
    with open(readme_path, "w", encoding="utf-8") as fh:
        fh.write(README.format(n=len(items)))
    shapes = {}
    golds = {}
    for it in items:
        s = key[it["id"]]["shape"] or "unknown"
        shapes[s] = shapes.get(s, 0) + 1
        g = key[it["id"]]["gold"]
        golds[g] = golds.get(g, 0) + 1
    return {"n": len(items), "shapes": shapes, "gold_in_key": golds,
            "items": items_path, "key": key_path, "readme": readme_path,
            "uncertainty_sampled": n_unc,
            "note": "pilot_items.jsonl is blind (no gold, no predictions); keep pilot_key.json sealed"}


def check_items(path):
    """Leakage guard: the sheet handed to annotators must not carry gold or model scores."""
    rows = _load(path)
    leaks = []
    for r in rows:
        for k in FORBIDDEN_IN_ITEMS:
            if k in r and not (k == "label" and r[k] is None):
                leaks.append({"id": r.get("id"), "field": k})
    return {"n": len(rows), "clean": not leaks, "leaks": leaks[:20],
            "verdict": "clean: safe to hand out" if not leaks else "LEAK: remove these fields before handing out"}


def score(sheets, key_doc):
    """filled sheets (name -> {id: label}) + sealed key -> agreement, gold and model-vs-expert report."""
    import agreement as ag
    key = key_doc.get("items", key_doc)
    gold_map = {i: v.get("gold") for i, v in key.items() if v.get("gold") in LABELS}
    pred_map = {i: v.get("model_prediction") for i, v in key.items() if v.get("model_prediction") in LABELS}
    rep = {"agreement": ag.fleiss(sheets) if len(sheets) > 1 else {"note": "single sheet: no agreement"},
           "disagreements": ag.disagreements(sheets)[:10] if len(sheets) > 1 else []}
    if len(sheets) > 1:
        gold, unresolved = ag.majority_gold(sheets, min_agree=2)
        rep["gold"] = {"n": len(gold), "unresolved": len(unresolved), "unresolved_items": unresolved[:10]}
        expert = {g["id"]: g["gold"] for g in gold}
    else:
        only = list(sheets.values())[0]
        expert = {i: v for i, v in only.items() if v in LABELS}
        rep["gold"] = {"n": len(expert), "unresolved": 0, "note": "single annotator: not a gold set"}
    common = sorted(set(expert) & set(gold_map))
    rep["expert_vs_sealed_gold"] = {
        "n": len(common),
        "accuracy": round(sum(1 for i in common if expert[i] == gold_map[i]) / len(common), 4) if common else None,
    }
    mcommon = sorted(set(expert) & set(pred_map))
    rep["expert_vs_model"] = ag.model_vs_gold({i: pred_map[i] for i in mcommon},
                                              {i: expert[i] for i in mcommon}) if mcommon else {"n_common": 0}
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description="Blind annotation pilot packet: build, leak-check, score.")
    ap.add_argument("cmd", choices=["make", "check", "score"])
    ap.add_argument("--data", default=None)
    ap.add_argument("--probs", default=None)
    ap.add_argument("--n", type=int, default=80)
    ap.add_argument("--out", default="pilot")
    ap.add_argument("--seed", type=int, default=17)
    ap.add_argument("--uncertain-frac", type=float, default=0.5)
    ap.add_argument("--split", default=None, help="only rows whose source contains this, e.g. dev")
    ap.add_argument("--items", default=None)
    ap.add_argument("--key", default=None)
    ap.add_argument("--sheet", action="append", default=[])
    ns = ap.parse_args(argv)
    if ns.cmd == "make":
        if not ns.data:
            ap.error("make needs --data")
        print(json.dumps(make(ns.data, ns.probs, ns.n, ns.out, ns.seed, ns.uncertain_frac, ns.split),
                         ensure_ascii=False, indent=2))
        return 0
    if ns.cmd == "check":
        if not ns.items:
            ap.error("check needs --items")
        rep = check_items(ns.items)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep["clean"] else 1
    if ns.cmd == "score":
        if not ns.key or len(ns.sheet) < 1:
            ap.error("score needs --key and at least one --sheet")
        import agreement as ag
        sheets = {}
        for spec in ns.sheet:
            name, _, path = spec.partition("=")
            if not path:
                ap.error("--sheet must be NAME=path")
            sheets[name] = ag.sheet_of(_load(path))
        key_doc = json.load(open(ns.key, encoding="utf-8-sig"))
        print(json.dumps(score(sheets, key_doc), ensure_ascii=False, indent=2))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
