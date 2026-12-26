# -*- coding: utf-8 -*-
import io, os, sys, json, platform, contextlib
E=os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
import yuejian_eval
from yuejian_tools import compare_models as C, service_pipeline as P
buf=[]
def emit(s=""): buf.append(s)
def run(fn, argv, label):
    s=io.StringIO()
    try:
        with contextlib.redirect_stdout(s): rc=fn(argv)
    except SystemExit as e: rc=e.code
    emit("[%s] rc=%s"%(label,rc)); t=s.getvalue().strip()
    if t: emit(t[:1500])
emit("=== Canto model selection (CONTROLLED/translated Cantonese, NOT natural) ===")
emit("python %s | %s | yuejian_eval %s"%(platform.python_version(),platform.platform(),yuejian_eval.__version__))
run(C.main,["--model","g05v4=probs_g05v4_yue.jsonl","--model","g25s4500=probs_s4500_s17_yue.jsonl","--out","cmp_canto.json"],"compare_models")
run(P.main,["--probs","probs_g05v4_yue.jsonl","--conf","0.9","--margin","0.5","--out","pipeline_g05v4.json"],"service_pipeline g05v4")
run(P.main,["--probs","probs_s4500_s17_yue.jsonl","--conf","0.9","--margin","0.5","--out","pipeline_g25.json"],"service_pipeline g25s4500")
c=json.load(open("cmp_canto.json",encoding="utf-8"))
emit(""); emit("--- SUMMARY ---")
for m in ("g05v4","g25s4500"):
    d=c[m]; emit("%-9s n=%d acc=%.4f mF=%.4f Rsup=%.3f Rref=%.3f Rins=%.3f"%(m,d["n"],d["acc"],d["macro_f1"],d["recall_supports"],d["recall_refutes"],d["recall_insufficient"]))
open(os.path.join(E,"run_controlled.log"),"w",encoding="utf-8",newline="\n").write("\n".join(buf)+"\n")
print("WROTE run_controlled.log")
