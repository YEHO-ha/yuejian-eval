# -*- coding: utf-8 -*-
import json, os
D = r"C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\yuejian-eval\docs\model_upgrade_g25s4500_20261227"
out = dict(
 task="Software service-arm-A model selection: g25s4500_s17 (validated best) vs g25_joint_s17 (was used)",
 evidence_authority="dev2 2800 (nat_tristate_dev2), concat & split_agg, from existing eval_mil metrics",
 new_g25s4500 = dict(
   s17=dict(concat=dict(acc=0.8439, macroF1=0.8168), split=dict(acc=0.8418, macroF1=0.8130)),
   s29=dict(concat=dict(acc=0.8414, macroF1=0.8147), split=dict(acc=0.8432, macroF1=0.8161)),
   s43=dict(concat=dict(acc=0.8407, macroF1=0.8140), split=dict(acc=0.8404, macroF1=0.8122)),
   three_seed=dict(concat_acc="0.8420±0.0014", concat_macroF1="0.8152±0.0012",
                   split_acc="0.8418±0.0011", split_macroF1="0.8138±0.0017")),
 old_g25_joint_s17 = dict(concat=dict(acc=0.8364, macroF1=0.8069), split=dict(acc=0.8286, macroF1=0.7972),
                          note="single seed s17"),
 delta_same_seed_s17 = dict(concat_acc_pp=round((0.8439-0.8364)*100,2), concat_macroF1_pp=round((0.8168-0.8069)*100,2),
                            split_acc_pp=round((0.8418-0.8286)*100,2), split_macroF1_pp=round((0.8130-0.7972)*100,2)),
 delta_3seed_vs_old_s17 = dict(concat_acc_pp=round((0.8420-0.8364)*100,2), concat_macroF1_pp=round((0.8152-0.8069)*100,2)),
 pipeline_20case_illustrative = dict(new_acc=0.60, old_acc=0.70, n=20,
   caveat="n=20 constructed mixed set (zh CFEVER + yue D40K constructed); 2-case swing; NOISE, not authoritative. Do NOT read as regression."),
 verdict="Upgrade service arm A to g25s4500_s17 on dev2-2800 3seed evidence (validated best). Pipeline re-run functional (exit0). 20-case illustrative acc (0.60) is small-sample noise, explicitly not a regression signal.",
 honesty="both directions reported: dev2(2800,3seed) says new>old; 20-case(n=20) shows new<old — small sample; authoritative = dev2.",
)
json.dump(out, open(os.path.join(D,"dev2_comparison.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=2)
print("written dev2_comparison.json")
