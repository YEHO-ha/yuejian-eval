# -*- coding: utf-8 -*-
"""Software P0 closed-loop (r616): user claim -> BM25 evidence retrieval -> REAL relation forward -> tristate.
Uses existing local_backend (no new CLI). Measures retrieval recall@3 and downstream acc (retrieved vs oracle evidence).
"""
import json, os, math, time, statistics, html, hashlib
from local_backend import LocalRelationAdapter

OUT = "/tmp/yj_soft/SOFT_RETR"; os.makedirs(OUT, exist_ok=True)
MODEL = "/data/audio/yehaochuan/v84work/g25_joint_s17"
rows = [json.loads(l) for l in open("/tmp/yj_soft/evalgen/cfever_nat_test.jsonl", encoding="utf-8")]
corpus = [(str(r["id"]), r["evidence"]) for r in rows]  # passage pool

def toks(s):
    s = "".join(ch for ch in s if not ch.isspace())
    bg = [s[i:i+2] for i in range(len(s)-1)]
    return bg if bg else [s]

# BM25 index
docs = [toks(t) for _, t in corpus]
N = len(docs); avgdl = sum(len(d) for d in docs)/max(1, N)
df = {}
for d in docs:
    for w in set(d): df[w] = df.get(w, 0)+1
idf = {w: math.log(1+(N-c+0.5)/(c+0.5)) for w, c in df.items()}
tfs = []
for d in docs:
    tf = {}
    for w in d: tf[w] = tf.get(w, 0)+1
    tfs.append(tf)
def bm25(q, k=3, k1=1.5, b=0.75):
    qt = toks(q); scores = []
    for i, tf in enumerate(tfs):
        dl = len(docs[i]); s = 0.0
        for w in qt:
            if w in tf:
                f = tf[w]; s += idf[w]*(f*(k1+1))/(f+k1*(1-b+b*dl/avgdl))
        scores.append((s, i))
    scores.sort(reverse=True)
    return [i for _, i in scores[:k]]

# 20 queries (10 sup + 10 ref)
queries = []
for want in ("supports", "refutes"):
    got = 0
    for r in rows:
        if got >= 10: break
        if r.get("expected") == want:
            queries.append(r); got += 1

adapter = LocalRelationAdapter(MODEL)
t0 = time.perf_counter(); h = hashlib.sha256()
def infer(claim, evid_texts):
    res = adapter.predict({"answer": claim, "evidence": [{"text": e} for e in evid_texts]})
    h.update(json.dumps([round(x, 6) for x in res["scores"]]).encode())
    return res

per = []; rec_hit = 0; acc_ret = 0; acc_or = 0
for r in queries:
    top = bm25(r["claim"], 3)
    ret_ids = [corpus[i][0] for i in top]
    ret_txt = [corpus[i][1] for i in top]
    hit = str(r["id"]) in ret_ids
    rec_hit += hit
    rr = infer(r["claim"], ret_txt)
    ro = infer(r["claim"], [r["evidence"]])
    acc_ret += (rr["relation"] == r["expected"])
    acc_or += (ro["relation"] == r["expected"])
    per.append(dict(id=str(r["id"]), gold=r["expected"], ret_ids=ret_ids, retrieval_hit=hit,
                    pred_retrieved=rr["relation"], pred_oracle=ro["relation"],
                    conf_retrieved=round(max(rr["scores"]), 4)))
elapsed = time.perf_counter()-t0
n = len(queries)
receipt = dict(task="Software P0 closed-loop: claim->BM25 retrieval->real relation forward->tristate",
    model=MODEL, device=adapter.device, n_queries=n, corpus_size=N,
    retrieval_recall_at3=round(rec_hit/n, 4), acc_retrieved_evidence=round(acc_ret/n, 4),
    acc_oracle_evidence=round(acc_or/n, 4), retrieval_gap_pp=round((acc_or-acc_ret)/n*100, 2),
    elapsed_sec=round(elapsed, 2), mean_latency_sec=round(statistics.mean(0 for _ in per)+elapsed/(2*n), 3),
    logits_sha256=h.hexdigest(),
    real_forward_proof="real torch forward (g25) twice per query (retrieved+oracle); device logged; distinct scores hashed",
    per_case=per)
json.dump(receipt, open(os.path.join(OUT, "retrieval_loop_receipt.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# self-contained HTML
P = ["<!doctype html><meta charset=utf-8><title>检索→真实前向 闭环</title>",
     "<style>body{font-family:sans-serif;max-width:960px;margin:2rem auto}.c{border:1px solid #ddd;border-radius:8px;padding:12px;margin:10px 0}.ok{color:#2e7d32}.bad{color:#c62828}.m{color:#888;font-size:12px}mark{background:#ffe082}</style>",
     "<h1>用户 claim → BM25 证据检索 → 真实模型前向 → 三态</h1>",
     "<p class=m>model %s · device=%s · n=%d · corpus=%d · recall@3=%.2f · acc(检索)=%.2f vs acc(金标)=%.2f（差 %.1fpp）</p>"
     % (os.path.basename(MODEL), adapter.device, n, N, rec_hit/n, acc_ret/n, acc_or/n, (acc_or-acc_ret)/n*100)]
for p, r in zip(per, queries):
    pr = 'ok' if p["pred_retrieved"]==p["gold"] else 'bad'
    po = 'ok' if p["pred_oracle"]==p["gold"] else 'bad'
    P.append('<div class=c><div class=m>id=%s · gold=%s · retrieval_hit=%s</div>'
             '<div>claim: %s</div><div>pred(检索证据)=<b class=%s>%s</b> · pred(金标证据)=<b class=%s>%s</b></div>'
             '<div class=m>retrieved passages:</div><ul>%s</ul></div>'
             % (p["id"], p["gold"], p["retrieval_hit"], html.escape(r["claim"]), pr, p["pred_retrieved"], po, p["pred_oracle"],
                "".join("<li>%s</li>" % html.escape(t[:120]) for t in [corpus[i][1] for i in bm25(r["claim"],3)])))
open(os.path.join(OUT, "retrieval_loop.html"), "w", encoding="utf-8").write("\n".join(P))
print(json.dumps({k: v for k, v in receipt.items() if k != "per_case"}, ensure_ascii=False, indent=2))
