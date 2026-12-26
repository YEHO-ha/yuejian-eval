# -*- coding: utf-8 -*-
"""Software P0 one-click full pipeline (r620):
claim+evidence -> REAL relation forward (g25) -> unknown routing -> char highlight (span model) -> model compare (g22) -> single HTML dashboard.
Uses existing local_backend + span_backend (NO new CLI). Loads relation models first, frees, then span model (memory-safe).
Honest: zh CFEVER natural + yue D40K constructed; illustrative pipeline, NOT a capability/Cantonese claim.
"""
import json, os, time, statistics, html, hashlib
import yuejian_tools
from local_backend import LocalRelationAdapter
from span_backend import HFCharSpanBackend

OUT = "/tmp/yj_soft/SOFT_PIPE4500"; os.makedirs(OUT, exist_ok=True)
M_G25 = "/data/audio/yehaochuan/v84work/g25s4500_s17"   # NEW: validated-best 4500-step checkpoint
M_G22 = "/data/audio/yehaochuan/v84work/g25_joint_s17"  # compare arm = OLD checkpoint (upgrade delta)
M_SPAN = "/data/audio/yehaochuan/v84work/l05_m1_span_reload"
PROMPT = os.path.join(os.path.dirname(yuejian_tools.__file__), "data", "span_w02", "prompt_qa_prompt_cn.txt")
CONF_UNK = 0.90  # routing threshold

# ---- 20 mixed cases (zh CFEVER 10 + yue D40K 10) ----
cf = [json.loads(l) for l in open("/tmp/yj_soft/evalgen/cfever_nat_test.jsonl", encoding="utf-8")]
cases = []
for want in ("supports", "refutes"):
    got = 0
    for r in cf:
        if got >= 5: break
        if r.get("expected") == want:
            cases.append(dict(id="zh-" + str(r["id"]), lang="zh", gold=want, answer=r["claim"], evidence=[{"text": r["evidence"]}])); got += 1
d40k = []
with open("/data/audio/yehaochuan/v84work/d40k_v4_train.jsonl", encoding="utf-8") as f:
    for l in f:
        d40k.append(json.loads(l))
        if len(d40k) >= 20000: break
RMAP = {"supported": "supports", "conflict_with_selected_record": "refutes"}
for rel, g in (("supported", "supports"), ("conflict_with_selected_record", "refutes")):
    got = 0
    for r in d40k:
        if got >= 5: break
        if r.get("relation") == rel and isinstance(r.get("context"), list) and r.get("answer"):
            cases.append(dict(id="yue-" + str(r["id"])[:16], lang="yue", gold=g, answer=r["answer"],
                              evidence=[{"text": c} for c in r["context"]])); got += 1

t0 = time.perf_counter(); hs = hashlib.sha256()
# ---- Stage 1+2: relation forward g25 + g22 ----
a25 = LocalRelationAdapter(M_G25); a22 = LocalRelationAdapter(M_G22)
dev = getattr(a25, "device", None) or "cuda"
for c in cases:
    s = {"answer": c["answer"], "evidence": c["evidence"]}
    r1 = a25.predict(s); r2 = a22.predict(s)
    hs.update(json.dumps([round(x, 6) for x in r1["scores"]] + [round(x, 6) for x in r2["scores"]]).encode())
    c["p25"] = r1["relation"]; c["c25"] = round(max(r1["scores"]), 4)
    c["p22"] = r2["relation"]
    c["agree"] = (c["p25"] == c["p22"])
    c["routed_uncertain"] = (c["c25"] < CONF_UNK)  # unknown routing
del a25, a22
import torch; torch.cuda.empty_cache()
# ---- Stage 3: char highlight (span model) ----
bk = HFCharSpanBackend(M_SPAN, prompt_path=PROMPT, device="cuda", min_prob=0.5)
span_dev = getattr(bk, "device", "cuda")
for c in cases:
    res = bk.predict({"answer": c["answer"], "evidence": c["evidence"]})
    c["spans"] = res.get("spans", []); c["span_status"] = res.get("status"); c["span_cov"] = res.get("coverage")
elapsed = time.perf_counter() - t0
n = len(cases)
acc25 = sum(c["p25"] == c["gold"] for c in cases)/n
acc22 = sum(c["p22"] == c["gold"] for c in cases)/n
receipt = dict(task="Software service-arm-A upgrade: pipeline with validated-best g25s4500_s17 (NEW) vs g25_joint_s17 (OLD compare arm)",
    models=dict(g25=M_G25, g22=M_G22, span=M_SPAN), device=dev, span_device=span_dev, n=n, conf_unknown_threshold=CONF_UNK,
    acc_g25=round(acc25,4), acc_g22=round(acc22,4),
    agreement_rate=round(sum(c["agree"] for c in cases)/n,4),
    n_routed_uncertain=sum(c["routed_uncertain"] for c in cases),
    n_with_span=sum(1 for c in cases if c["spans"]), total_spans=sum(len(c["spans"]) for c in cases),
    elapsed_sec=round(elapsed,2), logits_sha256=hs.hexdigest(),
    note="real 3-model forward (g25,g22,span) on one GPU; sequential load; single self-contained dashboard. zh natural+yue constructed(natural_gold=False). ILLUSTRATIVE pipeline, NOT capability/Cantonese claim.",
    per_case=[dict(id=c["id"],lang=c["lang"],gold=c["gold"],p25=c["p25"],c25=c["c25"],p22=c["p22"],agree=c["agree"],routed_uncertain=c["routed_uncertain"],span_status=c["span_status"],span_cov=c["span_cov"],n_spans=len(c["spans"])) for c in cases])
json.dump(receipt, open(os.path.join(OUT, "pipeline_receipt.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def render(ans, spans):
    spans = sorted([s for s in spans if 0 <= s["start"] < s["end"] <= len(ans)], key=lambda s: s["start"])
    out=[]; cur=0
    for s in spans:
        if s["start"] < cur: continue
        out.append(html.escape(ans[cur:s["start"]])); out.append('<mark title="p=%s">%s</mark>'%(s.get("prob"),html.escape(ans[s["start"]:s["end"]]))); cur=s["end"]
    out.append(html.escape(ans[cur:])); return "".join(out)

P=["<!doctype html><meta charset=utf-8><title>粤鉴AI 全链路工作台</title>",
   "<style>body{font-family:sans-serif;max-width:1000px;margin:2rem auto}mark{background:#ffd54f}.c{border:1px solid #ddd;border-radius:8px;padding:12px;margin:12px 0}.m{color:#777;font-size:12px}.ok{color:#2e7d32}.bad{color:#c62828}.u{color:#e65100;font-weight:bold}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:4px 8px}</style>",
   "<h1>粤鉴AI 全链路工作台（claim+证据 → 真实前向 → 未知路由 → 字符高亮 → 模型对比）</h1>",
   "<p class=m>models g25/g22/span · device=%s · n=%d · acc g25=%.2f / g22=%.2f · 一致率=%.2f · 未知路由=%d · 有span=%d/%d · %.1fs</p>"%(
     dev,n,acc25,acc22,sum(c['agree'] for c in cases)/n,sum(c['routed_uncertain'] for c in cases),sum(1 for c in cases if c['spans']),n,elapsed)]
for c in cases:
    cls="ok" if c["p25"]==c["gold"] else "bad"
    P.append('<div class=c><div class=m>%s · %s · gold=%s · g25=<b class=%s>%s</b>(%.2f) · g22=%s · %s · span=%s/%s</div>'
             '<div><b>claim:</b> %s</div><div class=m>evidence: %s</div></div>'
             %(c["id"],c["lang"],c["gold"],cls,c["p25"],c["c25"],c["p22"],
               ("<span class=u>⚠未知→队列</span>" if c["routed_uncertain"] else "auto"),
               c["span_status"],len(c["spans"]),
               render(c["answer"],c["spans"]),html.escape(" ".join(e["text"] for e in c["evidence"])[:160])))
P.append("<h3>汇总表</h3><table><tr><th>id</th><th>lang</th><th>gold</th><th>g25</th><th>conf</th><th>g22</th><th>一致</th><th>路由</th><th>spans</th></tr>")
for c in cases:
    P.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%.2f</td><td>%s</td><td>%s</td><td>%s</td><td>%d</td></tr>"%(
      c["id"],c["lang"],c["gold"],c["p25"],c["c25"],c["p22"],"✔" if c["agree"] else "✘","未知" if c["routed_uncertain"] else "auto",len(c["spans"])))
P.append("</table>")
open(os.path.join(OUT,"pipeline_dashboard.html"),"w",encoding="utf-8").write("\n".join(P))
print(json.dumps({k:v for k,v in receipt.items() if k!="per_case"},ensure_ascii=False,indent=2))
