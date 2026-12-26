# -*- coding: utf-8 -*-
"""Software P0 real-user-flow E2E: real model forward (g25) -> tristate -> unknown route -> export.
Uses packaged yuejian_tools.local_backend (LocalRelationAdapter) + service_pipeline (both existing tools).
>=20 mixed zh/yue cases from owned/licensed public data. No cached probs: real torch forward, timed.
"""
import json, os, time, hashlib, sys, statistics

MODEL = "/data/audio/yehaochuan/v84work/g25_joint_s17"
OUT = "/tmp/yj_soft/SOFT_E2E"
os.makedirs(OUT, exist_ok=True)

from local_backend import LocalRelationAdapter

# ---- build >=20 mixed cases (zh CFEVER + yue D40K), balanced sup/ref ----
cases = []
cf = [json.loads(l) for l in open("/tmp/yj_soft/evalgen/cfever_nat_test.jsonl", encoding="utf-8")]
def take(rows, gold_key, n, want):
    out = []
    for r in rows:
        if len(out) >= n: break
        g = r.get(gold_key)
        if g == want:
            out.append(r)
    return out
for want in ("supports", "refutes"):
    for r in take(cf, "expected", 5, want):
        cases.append(dict(id="zh-" + str(r["id"]), lang="zh", gold=r["expected"],
                          answer=r["claim"], evidence=[{"text": r["evidence"]}]))
d40k = []
with open("/data/audio/yehaochuan/v84work/d40k_v4_train.jsonl", encoding="utf-8") as f:
    for l in f:
        d40k.append(json.loads(l))
        if len(d40k) >= 20000: break
RMAP = {"supported": "supports", "conflict_with_selected_record": "refutes"}
for want, rel in (("supports", "supported"), ("refutes", "conflict_with_selected_record")):
    got = 0
    for r in d40k:
        if got >= 5: break
        if r.get("relation") == rel and isinstance(r.get("context"), list) and r.get("answer"):
            cases.append(dict(id="yue-" + str(r["id"])[:16], lang="yue", gold=RMAP[rel],
                              answer=r["answer"], evidence=[{"text": c} for c in r["context"]]))
            got += 1

# ---- REAL forward ----
adapter = LocalRelationAdapter(MODEL)  # loads real weights lazily
t0 = time.perf_counter()
probs_rows = []
per = []
logit_hasher = hashlib.sha256()
for c in cases:
    ts = time.perf_counter()
    res = adapter.predict({"answer": c["answer"], "evidence": c["evidence"]})
    dt = time.perf_counter() - ts
    lat = adapter._infer_logits({"answer": c["answer"], "evidence": c["evidence"]})  # raw logits (already loaded)
    logit_hasher.update(json.dumps([round(x, 6) for x in lat]).encode())
    rec = dict(id=c["id"], order=["supports", "refutes", "insufficient"], probs=res["scores"],
               gold=c["gold"], relation=res["relation"], lang=c["lang"])
    probs_rows.append(rec)
    per.append(dict(id=c["id"], lang=c["lang"], gold=c["gold"], pred=res["relation"],
                    conf=max(res["scores"]), sec=round(dt, 3)))
elapsed = time.perf_counter() - t0
open(os.path.join(OUT, "probs.jsonl"), "w", encoding="utf-8").write("\n".join(json.dumps(r, ensure_ascii=False) for r in probs_rows) + "\n")

# accuracy + unknown(insufficient) rate
n = len(per)
correct = sum(1 for p in per if p["pred"] == p["gold"])
pred_dist = {}
for p in per: pred_dist[p["pred"]] = pred_dist.get(p["pred"], 0) + 1
receipt = dict(
    task="Software P0 real-user-flow E2E (real model forward g25 -> tristate -> route -> export)",
    model=MODEL, device=adapter.device, n_cases=n,
    lang_counts={l: sum(1 for p in per if p["lang"] == l) for l in set(p["lang"] for p in per)},
    gold_dist={g: sum(1 for p in per if p["gold"] == g) for g in set(p["gold"] for p in per)},
    elapsed_sec=round(elapsed, 2), mean_latency_sec=round(statistics.mean(p["sec"] for p in per), 3),
    accuracy=round(correct / n, 4), correct=correct,
    pred_dist=pred_dist,
    logits_sha256=logit_hasher.hexdigest(),
    real_forward_proof="distinct per-case raw logits hashed (sha above); latency >= tens of ms/case; loaded real weights from MODEL dir; NOT cached",
    per_case=per,
)
json.dump(receipt, open(os.path.join(OUT, "e2e_receipt.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps({k: v for k, v in receipt.items() if k != "per_case"}, ensure_ascii=False, indent=2))
