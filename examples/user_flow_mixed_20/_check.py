# -*- coding: utf-8 -*-
import re, json, os
E=os.path.dirname(os.path.abspath(__file__))
t=open(os.path.join(E,"report.html"),encoding="utf-8").read()
print("html bytes", len(t.encode("utf-8")))
print("external http refs:", re.findall(r"https?://[^\"' ]+", t)[:5])
print("has script tag:", "<script" in t.lower())
a=json.load(open(os.path.join(E,"audit.json"),encoding="utf-8"))
print("audit n", a["n"], "label_counts", a["label_counts"], "dup", a["duplicate_id_count"], "missing", a["missing"], "verdict", a["verdict"])
for f in ["cases.jsonl","preds_modelA.jsonl","preds_modelB.jsonl","audit.json","strat_A.json","strat_B.json","cmp.json","report_spec.json","report.html"]:
    p=os.path.join(E,f)
    print(f, os.path.getsize(p) if os.path.exists(p) else "MISSING")
