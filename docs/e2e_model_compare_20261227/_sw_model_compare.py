# -*- coding: utf-8 -*-
"""Software P0 close (r618): multi-model comparison stage.
Two real relation models (g25_joint_s17 vs g22_joint_s17), same 20 mixed zh/yue cases, real forward.
Metrics: per-model acc, agreement rate, and does DISAGREEMENT flag errors (queue value, cf research r224).
Uses existing local_backend (no new CLI).
"""
import json, os, time, statistics, html, hashlib
from local_backend import LocalRelationAdapter

OUT="/tmp/yj_soft/SOFT_MM"; os.makedirs(OUT, exist_ok=True)
M1="/data/audio/yehaochuan/v84work/g25_joint_s17"
M2="/data/audio/yehaochuan/v84work/g22_joint_s17"

# 20 mixed cases (zh CFEVER 10 + yue D40K 10), same recipe as r614
cases=[]
cf=[json.loads(l) for l in open("/tmp/yj_soft/evalgen/cfever_nat_test.jsonl",encoding="utf-8")]
for want in ("supports","refutes"):
    got=0
    for r in cf:
        if got>=5: break
        if r.get("expected")==want:
            cases.append(dict(id="zh-"+str(r["id"]),lang="zh",gold=r["expected"],answer=r["claim"],evidence=[{"text":r["evidence"]}])); got+=1
d40k=[]
with open("/data/audio/yehaochuan/v84work/d40k_v4_train.jsonl",encoding="utf-8") as f:
    for l in f:
        d40k.append(json.loads(l))
        if len(d40k)>=20000: break
RMAP={"supported":"supports","conflict_with_selected_record":"refutes"}
for want,rel in (("supports","supported"),("refutes","conflict_with_selected_record")):
    got=0
    for r in d40k:
        if got>=5: break
        if r.get("relation")==rel and isinstance(r.get("context"),list) and r.get("answer"):
            cases.append(dict(id="yue-"+str(r["id"])[:16],lang="yue",gold=RMAP[rel],answer=r["answer"],evidence=[{"text":c} for c in r["context"]])); got+=1

a1=LocalRelationAdapter(M1); a2=LocalRelationAdapter(M2)
h=hashlib.sha256(); t0=time.perf_counter(); per=[]
for c in cases:
    s={"answer":c["answer"],"evidence":c["evidence"]}
    r1=a1.predict(s); r2=a2.predict(s)
    h.update(json.dumps([round(x,6) for x in r1["scores"]]+[round(x,6) for x in r2["scores"]]).encode())
    per.append(dict(id=c["id"],lang=c["lang"],gold=c["gold"],
        p1=r1["relation"],p2=r2["relation"],c1=round(max(r1["scores"]),4),c2=round(max(r2["scores"]),4),
        agree=(r1["relation"]==r2["relation"])))
el=t0 and (time.perf_counter()-t0)
n=len(per)
acc1=sum(p["p1"]==p["gold"] for p in per)/n
acc2=sum(p["p2"]==p["gold"] for p in per)/n
agree=[p for p in per if p["agree"]]; dis=[p for p in per if not p["agree"]]
acc_agree=sum(p["p1"]==p["gold"] for p in agree)/len(agree) if agree else None
acc_dis_g25=sum(p["p1"]==p["gold"] for p in dis)/len(dis) if dis else None
acc_dis_g22=sum(p["p2"]==p["gold"] for p in dis)/len(dis) if dis else None
receipt=dict(task="Software P0 multi-model comparison (g25 vs g22), real forward, 20 mixed zh/yue",
    m1=M1,m2=M2,device=a1.device,n=n,
    acc_g25=round(acc1,4),acc_g22=round(acc2,4),
    agreement_rate=round(len(agree)/n,4),n_agree=len(agree),n_disagree=len(dis),
    acc_on_agree=round(acc_agree,4) if acc_agree is not None else None,
    acc_disagree_g25=round(acc_dis_g25,4) if acc_dis_g25 is not None else None,
    acc_disagree_g22=round(acc_dis_g22,4) if acc_dis_g22 is not None else None,
    disagreement_flags_error=("agree" if (acc_agree is not None and acc_dis_g25 is not None and acc_agree>acc_dis_g25) else "check"),
    elapsed_sec=round(el,2),mean_latency_sec=round(el/(2*n),3),logits_sha256=h.hexdigest(),
    real_forward_proof="two real models forward per case; distinct score vectors hashed",
    per_case=per)
json.dump(receipt,open(os.path.join(OUT,"model_compare_receipt.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)

P=["<!doctype html><meta charset=utf-8><title>多模型对比</title>",
   "<style>body{font-family:sans-serif;max-width:980px;margin:2rem auto}table{border-collapse:collapse;width:100%%}td,th{border:1px solid #ccc;padding:6px;font-size:13px}.ok{color:#2e7d32}.bad{color:#c62828}.dis{background:#fff3e0}.m{color:#666;font-size:13px}</style>",
   "<h1>多模型对比：g25 vs g22（真实前向，20 中粤混合）</h1>",
   "<p class=m>acc g25=%.2f · acc g22=%.2f · 一致率=%.2f (n=%d) · 一致时 acc=%.2f · 分歧时 acc(g25)=%s</p>"%(
     acc1,acc2,len(agree)/n,n,acc_agree if acc_agree is not None else -1,
     ("%.2f"%acc_dis_g25) if acc_dis_g25 is not None else "NA"),
   "<table><tr><th>id</th><th>lang</th><th>gold</th><th>g25</th><th>g22</th><th>一致</th></tr>"]
for p in per:
    P.append("<tr class=%s><td>%s</td><td>%s</td><td>%s</td><td class='%s'>%s</td><td class='%s'>%s</td><td>%s</td></tr>"%(
      "dis" if not p["agree"] else "",
      html.escape(p["id"]),p["lang"],p["gold"],
      "ok" if p["p1"]==p["gold"] else "bad",p["p1"],
      "ok" if p["p2"]==p["gold"] else "bad",p["p2"],
      "✔" if p["agree"] else "✘"))
P.append("</table>")
open(os.path.join(OUT,"model_compare.html"),"w",encoding="utf-8").write("\n".join(P))
print(json.dumps({k:v for k,v in receipt.items() if k!="per_case"},ensure_ascii=False,indent=2))
