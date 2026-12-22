"""Per-language model composition for the YUEJIAN Eval workbench (V8 §g10-g13 finding).

A single mixed model cannot be best on every language/metric at once (see
V7_AUG3_TRAIN: augmentation lifts partial/long-evidence robustness but costs Chinese
insufficient recall). This tool composes predictions from several single-language models by
routing each sample to the model assigned to its `lang`, then reports unified metrics.

Standard library only.

CLI:
  python tools/compose.py --samples samples.jsonl \
      --pred zh=zh_preds.jsonl --pred yue=canto_preds.jsonl \
      --lang-map zh=zh,yue=yue --out composed.jsonl
"""
import argparse
import json
from collections import Counter

LABELS = ("supports", "refutes", "insufficient")


def _load_jsonl(path):
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def load_preds(path):
    out = {}
    for r in _load_jsonl(path):
        rid = r.get("id")
        pred = r.get("pred", r.get("predicted", r.get("relation")))
        if rid is None or pred is None:
            raise ValueError("prediction row needs id and pred: %r" % (r,))
        out[rid] = pred
    return out


def load_lang(path, lang_key="lang"):
    out = {}
    for r in _load_jsonl(path):
        if "id" not in r or lang_key not in r:
            raise ValueError("sample row needs id and %s: %r" % (lang_key, r))
        out[r["id"]] = r[lang_key]
    return out


def parse_lang_map(spec):
    """'zh=zh,yue=yue' -> {'zh': 'zh', 'yue': 'yue'} (sample-lang -> model-key)."""
    out = {}
    for pair in spec.split(","):
        pair = pair.strip()
        if not pair:
            continue
        if "=" not in pair:
            raise ValueError("lang-map entry must be sample_lang=model_key: %r" % pair)
        a, b = pair.split("=", 1)
        out[a.strip()] = b.strip()
    return out


def compose(preds_by_model, sample_lang, lang_map, default_model=None):
    """Return ({id: pred}, missing) routing each sample to preds_by_model[lang_map[sample_lang]].

    Samples whose language is absent from ``lang_map`` (or whose model produced no
    prediction) fall back to ``default_model`` when it is provided; otherwise they are
    reported in ``missing``.
    """
    composed = {}
    missing = []
    for rid, lang in sample_lang.items():
        key = lang_map.get(lang, default_model)
        p = preds_by_model.get(key, {}).get(rid) if key is not None else None
        if p is None:
            missing.append((rid, lang))
            continue
        composed[rid] = p
    return composed, missing


def metrics(preds, gold):
    ids = [i for i in gold if i in preds]
    if not ids:
        return {"n": 0}
    lab = [gold[i] for i in ids]
    pr = [preds[i] for i in ids]
    acc = sum(a == b for a, b in zip(lab, pr)) / len(ids)
    prf = {}
    for c in LABELS:
        tp = sum(a == c and b == c for a, b in zip(lab, pr))
        fp = sum(a != c and b == c for a, b in zip(lab, pr))
        fn = sum(a == c and b != c for a, b in zip(lab, pr))
        P = tp / (tp + fp) if tp + fp else 0.0
        R = tp / (tp + fn) if tp + fn else 0.0
        F = 2 * P * R / (P + R) if P + R else 0.0
        prf[c] = {"precision": round(P, 4), "recall": round(R, 4), "f1": round(F, 4)}
    macro = sum(v["f1"] for v in prf.values()) / len(LABELS)
    return {"n": len(ids), "accuracy": round(acc, 4), "macro_F1": round(macro, 4), "per_label": prf}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compose per-language model predictions and report unified metrics.")
    ap.add_argument("--samples", required=True, help="JSONL with id, lang, reference.relation (gold)")
    ap.add_argument("--pred", action="append", default=[], help="model_key=preds.jsonl (repeatable)")
    ap.add_argument("--lang-map", required=True, help="sample_lang=model_key,...")
    ap.add_argument("--lang-key", default="lang", help="sample field holding the language (default: lang)")
    ap.add_argument("--default", dest="default_model", default=None,
                    help="model_key used for languages absent from --lang-map (optional fallback)")
    ap.add_argument("--out", help="optional composed predictions JSONL")
    args = ap.parse_args(argv)

    preds_by_model = {}
    for spec in args.pred:
        if "=" not in spec:
            ap.error("--pred must be model_key=path")
        k, p = spec.split("=", 1)
        preds_by_model[k.strip()] = load_preds(p)
    lang_map = parse_lang_map(args.lang_map)

    sample_lang, gold = {}, {}
    for r in _load_jsonl(args.samples):
        sample_lang[r["id"]] = r[args.lang_key]
        ref = r.get("reference") or {}
        if "relation" in ref:
            gold[r["id"]] = ref["relation"]

    composed, missing = compose(preds_by_model, sample_lang, lang_map, args.default_model)
    result = metrics(composed, gold)
    result["routed"] = len(composed)
    result["missing"] = len(missing)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            for rid in composed:
                fh.write(json.dumps({"id": rid, "pred": composed[rid]}, ensure_ascii=False) + "\n")
    return 0 if result.get("n", 0) > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
