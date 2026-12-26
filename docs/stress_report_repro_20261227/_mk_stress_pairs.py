# -*- coding: utf-8 -*-
import json
labels=["supports","refutes","insufficient"]
def load(p): return {json.loads(l)["id"]:json.loads(l) for l in open(p,encoding='utf-8') if l.strip()}
base=load("/tmp/yj_soft/probs_g25s4500_s17_dev2.jsonl")
def dump(pm,name):
    with open(f"/tmp/yj_soft/stress_pairs_{name}.jsonl","w",encoding='utf-8') as f:
        for i,r in pm.items():
            pred=labels[max(range(3),key=lambda k:r["probs"][k])]
            f.write(json.dumps({"id":i,"expected":base[i]["gold"],"predicted":pred,"kind":name,"lang":"zh"},ensure_ascii=False)+"\n")
# baseline
dump(base,"baseline")
for v in ["trunc50","revsent","dropfirst"]:
    dump(load(f"/tmp/yj_soft/probs_s17_{v}.jsonl"),v)
# combined: baseline + all perturbations with kind tag
with open("/tmp/yj_soft/stress_pairs_combined.jsonl","w",encoding='utf-8') as f:
    for name,pm in [("baseline",base)]+[(v,load(f"/tmp/yj_soft/probs_s17_{v}.jsonl")) for v in ["trunc50","revsent","dropfirst"]]:
        for i,r in pm.items():
            pred=labels[max(range(3),key=lambda k:r["probs"][k])]
            f.write(json.dumps({"id":i,"expected":base[i]["gold"],"predicted":pred,"kind":name,"lang":"zh"},ensure_ascii=False)+"\n")
print("dumps written")
import os
for n in ["baseline","trunc50","revsent","dropfirst","combined"]:
    print(n, os.path.getsize(f"/tmp/yj_soft/stress_pairs_{n}.jsonl"))
