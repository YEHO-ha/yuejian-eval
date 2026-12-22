import json
import os

SR = r"C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\_server_run"
OUT = r"C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\yuejian-eval\examples\compose_demo"
os.makedirs(OUT, exist_ok=True)

zh_gold = {json.loads(l)["id"]: json.loads(l) for l in open(os.path.join(SR, "out_n03_q15.jsonl"), encoding="utf-8")}
cant_gold = {json.loads(l)["id"]: json.loads(l) for l in open(os.path.join(SR, "out_g11_hard.jsonl"), encoding="utf-8")}

samples, pzh, pyue = [], [], []
for rid, r in zh_gold.items():
    samples.append({"id": rid, "lang": "zh", "reference": {"relation": r["gold"]}})
    pzh.append({"id": rid, "pred": r["pred"]})
for rid, r in cant_gold.items():
    samples.append({"id": rid, "lang": "yue", "reference": {"relation": r["gold"]}})
    pyue.append({"id": rid, "pred": r["pred"]})

def dump(name, rows):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
        for x in rows:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")

dump("samples.jsonl", samples)
dump("pred_zh.jsonl", pzh)
dump("pred_yue.jsonl", pyue)
print("samples", len(samples), "zh", len(pzh), "yue", len(pyue))
