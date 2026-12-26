# -*- coding: utf-8 -*-
import json, os
E=os.path.dirname(os.path.abspath(__file__))
def L(n): return json.load(open(os.path.join(E,n),encoding="utf-8"))
aud=L("audit.json"); sA=L("strat_A.json")["strata"]; sB=L("strat_B.json")["strata"]; cmp=L("cmp.json")
langs=["zh","yue","en"]
blocks=[]
blocks.append({"type":"text","title":"数据审计 (Data audit)",
  "text":f"n={aud['n']}，重复id={aud['duplicate_id_count']}，缺失字段行={sum(1 for v in aud.get('missing',{}).values() if v) if isinstance(aud.get('missing'),dict) else 'n/a'}，近重复组={aud['near_duplicate_groups']}，verdict={aud['verdict']}。标签分布={aud.get('label_counts')}。"})
blocks.append({"type":"table","title":"按语种准确率（model A / model B）",
  "columns":["语种","n","acc(A)","acc(B)"],
  "rows":[[lg, sA[lg]["n"], sA[lg]["accuracy"], sB[lg]["accuracy"]] for lg in langs]})
blocks.append({"type":"bars","title":"总体 accuracy / macro-F1（A vs B）",
  "data":{"A acc":cmp["A"]["acc"],"A macroF1":cmp["A"]["macro_f1"],"B acc":cmp["B"]["acc"],"B macroF1":cmp["B"]["macro_f1"]},"max":1.0})
blocks.append({"type":"table","title":"逐类召回（A vs B）",
  "columns":["类别","recall(A)","recall(B)"],
  "rows":[["supports",cmp["A"]["recall_supports"],cmp["B"]["recall_supports"]],
          ["refutes",cmp["A"]["recall_refutes"],cmp["B"]["recall_refutes"]],
          ["insufficient",cmp["A"]["recall_insufficient"],cmp["B"]["recall_insufficient"]]]})
blocks.append({"type":"text","title":"说明 (Honest note)",
  "text":"合成演示数据（self-authored-demo，非金标）；预测概率为演示用、非真实模型输出。本报告演示工作台流程：数据审计→按语种统一评测→多模型对比→离线可视化。不代表任何模型真实能力。"})
spec={"title":"YUEJIAN Eval · 中粤英混合用户流程演示 (21 cases)","subtitle":"data audit → unified eval by language → model compare → offline report","blocks":blocks}
json.dump(spec,open(os.path.join(E,"report_spec.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)
print("spec written; blocks",len(blocks))
