"""Export a row-level probability dump from a trained span artefact (optional tool, needs torch/transformers).

Why this exists: the scientific artefacts (L24 English, L26-L29 Cantonese) are token-classification models that emit
per-character span probabilities, while the workbench service pipeline consumes one probability vector per ROW. This
tool is the bridge, so a report produced here is on the same statistic (max character probability inside the answer)
that the reported row-level FPR / recall numbers use.

    python tools/span_dump.py --ckpt a.pt[,b.pt,c.pt] --data rows.jsonl --out probs.jsonl [--maxlen 1024]

Multiple checkpoints are ensembled by averaging per-character probabilities - shipped Cantonese artefacts are 3-seed
means, so a single seed would not reproduce the documented numbers.
"""
import argparse
import json
import os

ORDER = ["no_span", "span"]


def row_prob(char_probs):
    """Row score from per-character span probabilities: the max. Pure function, no torch needed."""
    vals = [float(p) for p in char_probs if p is not None]
    return max(vals) if vals else 0.0


def row_record(rid, gold_has_span, char_probs):
    p = min(max(row_prob(char_probs), 0.0), 1.0)
    return {"id": str(rid), "gold": "span" if gold_has_span else "no_span",
            "order": list(ORDER), "probs": [round(1.0 - p, 6), round(p, 6)]}


def _build(r, tok, maxlen):
    ctx = r.get("context")
    if ctx is None:
        ctx = r.get("evidence")
    if isinstance(ctx, str):
        ctx = [ctx]
    ctx = ctx or []
    ans = r["answer"]
    prefix = "question: " + (r.get("question") or r.get("claim") or "") + "\ncontext: " + \
             "\n".join(str(x) for x in ctx) + "\nanswer: "
    enc = tok(prefix + ans, return_offsets_mapping=True, truncation=True, max_length=maxlen, return_tensors="pt")
    return {"ids": enc["input_ids"][0], "am": enc["attention_mask"][0],
            "offsets": enc["offset_mapping"][0], "a0": len(prefix)}


def dump(ckpts, data_path, out_path, maxlen=2048, batch=8, device=None):
    import torch
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
    states = [torch.load(p, map_location=dev, weights_only=False) for p in ckpts]
    mdir = states[0]["model_dir"]
    mlen = int(states[0].get("maxlen", maxlen))
    tok = AutoTokenizer.from_pretrained(mdir)
    models = []
    for st in states:
        m = AutoModelForTokenClassification.from_pretrained(mdir, torch_dtype=torch.float32).to(dev)
        m.load_state_dict(st["state_dict"])
        m.eval()
        models.append(m)
    rows = [json.loads(l) for l in open(data_path, encoding="utf-8-sig") if l.strip()]
    out = []
    for i in range(0, len(rows), batch):
        chunk = rows[i:i + batch]
        exs = [_build(r, tok, mlen) for r in chunk]
        ml = max(e["ids"].shape[0] for e in exs)
        ids = torch.zeros((len(chunk), ml), dtype=torch.long)
        am = torch.zeros((len(chunk), ml), dtype=torch.long)
        for j, e in enumerate(exs):
            n = e["ids"].shape[0]
            ids[j, :n] = e["ids"]
            am[j, :n] = e["am"]
        acc, with_torch = None, torch.no_grad()
        with with_torch:
            for m in models:
                q = torch.softmax(m(input_ids=ids.to(dev), attention_mask=am.to(dev)).logits.float(), -1)[:, :, 1]
                q = q.cpu().numpy()
                acc = q if acc is None else acc + q
        p1 = acc / float(len(models))
        for j, (r, e) in enumerate(zip(chunk, exs)):
            vals = []
            for t in range(e["ids"].shape[0]):
                s, en = int(e["offsets"][t][0]), int(e["offsets"][t][1])
                if en > s and s >= e["a0"]:
                    vals.append(float(p1[j][t]))
            out.append(row_record(r.get("id", "r%d" % (i + j)), bool(r.get("spans")), vals))
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        for rec in out:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Row-level probability dump from span artefacts (see module docstring)")
    ap.add_argument("--ckpt", required=True, help="one checkpoint, or several comma separated (ensembled)")
    ap.add_argument("--data", required=True, help="raw rows jsonl with id/question|claim/context|evidence/answer/spans")
    ap.add_argument("--out", required=True, help="destination probs jsonl")
    ap.add_argument("--maxlen", type=int, default=2048)
    ap.add_argument("--batch", type=int, default=8)
    a = ap.parse_args(argv)
    got = dump([p for p in a.ckpt.split(",") if p], a.data, a.out, a.maxlen, a.batch)
    pos = sum(1 for r in got if r["gold"] == "span")
    print("wrote %s  rows=%d  gold_span=%d  ckpts=%d" % (os.path.abspath(a.out), len(got), pos, len(a.ckpt.split(","))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
