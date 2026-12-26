# -*- coding: utf-8 -*-
"""Author a compliant, synthetic, mixed-language (zh/yue/en) 21-case bundle +
two illustrative prediction sets (modelA / modelB), for the workbench user-flow demo.
All text is self-authored demo content (license: self-authored-demo); NOT gold data.
Predicted probabilities are ILLUSTRATIVE (hand-designed to show a cross-language tradeoff).
"""
import json, os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)))
labels = ["supports", "refutes", "insufficient"]

# (id, lang, claim, evidence, label)  -- label is a DEMO reference, not authoritative gold
Z = [
 ("zh01","zh","该公司2023年营收同比增长15%。","财报显示，公司2023年度营业收入较上年增长15.2%。","supports"),
 ("zh02","zh","研究发现该药物可完全治愈糖尿病。","临床试验仅显示该药物有助于控制血糖，未发现治愈证据。","refutes"),
 ("zh03","zh","这栋楼高约100米。","资料未提及该建筑的具体高度。","insufficient"),
 ("zh04","zh","该市人口已超过两千万。","统计局数据显示常住人口为1200万。","refutes"),
 ("zh05","zh","该产品通过了国家质量认证。","检测报告显示产品符合国家标准并取得认证编号。","supports"),
 ("zh06","zh","明天全市将普降暴雨。","预报称局部地区有中到大雨，未提全市暴雨。","insufficient"),
 ("zh07","zh","该公司已申请破产保护。","公告确认公司已向法院提交破产保护申请。","supports"),
]
Y = [
 ("yue01","yue","呢間公司舊年賺咗好多錢。","財報話營業額上升一成半，盈利增加。","supports"),
 ("yue02","yue","佢話隻藥可以斷尾醫好糖尿病。","臨床試驗只係話控制到血糖，冇講斷尾。","refutes"),
 ("yue03","yue","嗰棟樓大概一百米高。","資料冇提過棟樓有幾高。","insufficient"),
 ("yue04","yue","呢個市已經有二千萬人。","統計數字話常住人口千二萬。","refutes"),
 ("yue05","yue","個產品攞到國家認證。","檢測報告話符合國標，仲有認證編號。","supports"),
 ("yue06","yue","聽日成個市都會落暴雨。","預報話局部有中到大雨，冇講全市暴雨。","insufficient"),
 ("yue07","yue","公司已經申請咗破產保護。","公告確認公司向法院交咗破產保護申請。","supports"),
]
E = [
 ("en01","en","Company X revenue grew 15% year over year in 2023.","The annual report shows revenue increased 15.2% versus the prior year.","supports"),
 ("en02","en","The drug completely cures diabetes.","The trial only showed improved glucose control; no cure was observed.","refutes"),
 ("en03","en","The tower is about 100 meters tall.","Sources do not state the height of the building.","insufficient"),
 ("en04","en","The city population exceeds 20 million.","Census data reports a resident population of 12 million.","refutes"),
 ("en05","en","The product passed national quality certification.","Test report shows compliance with national standards and a certificate number.","supports"),
 ("en06","en","It will rain heavily citywide tomorrow.","The forecast calls for moderate-to-heavy rain in some areas, not citywide.","insufficient"),
 ("en07","en","The company filed for bankruptcy protection.","A filing confirms the company submitted a bankruptcy protection request to the court.","supports"),
]
allc = Z + Y + E
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT,"cases.jsonl"),"w",encoding="utf-8",newline="\n") as f:
    for cid,lang,claim,ev,lab in allc:
        f.write(json.dumps({"id":cid,"lang":lang,"claim":claim,"evidence":ev,"label":lab,
                            "license":"self-authored-demo","provenance":"synthetic demo, not gold"},ensure_ascii=False)+"\n")

# wrong-prediction plan: which (case index) each model gets wrong
# A: weak on yue(2), ok others; B: better on yue, weaker on zh/en
wrongA = {1, 8, 10, 12, 19}   # indices into allc (0-based)
wrongB = {0, 1, 4, 5, 6, 15, 16, 19, 20}  # B: strong on yue, weaker on zh/en (tradeoff vs A)
def make_preds(wrong, fname):
    with open(os.path.join(OUT,fname),"w",encoding="utf-8",newline="\n") as f:
        for i,(cid,lang,claim,ev,lab) in enumerate(allc):
            li = labels.index(lab)
            if i in wrong:
                w = labels[(li+1)%3]  # a wrong label
                probs=[0.15,0.15,0.15]; probs[labels.index(w)]=0.55; probs[li]=0.30
                s=sum(probs); probs=[round(p/s,4) for p in probs]
            else:
                probs=[0.1,0.1,0.1]; probs[li]=0.8
                s=sum(probs); probs=[round(p/s,4) for p in probs]
            f.write(json.dumps({"id":cid,"order":labels,"probs":probs,"gold":lab},ensure_ascii=False)+"\n")
make_preds(wrongA,"preds_modelA.jsonl")
make_preds(wrongB,"preds_modelB.jsonl")
print("wrote cases(21) + preds_A + preds_B ; wrongA",len(wrongA),"wrongB",len(wrongB))
