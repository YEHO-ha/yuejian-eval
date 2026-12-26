# -*- coding: utf-8 -*-
"""Run the workbench user-flow (audit -> stratified eval by lang -> compare -> report_html)
in-process using the INSTALLED yuejian_tools, capturing a clean UTF-8 log.
Usage: PYTHONPATH=<installed-target> python _run_flow.py <out_log_name>
"""
import io, os, sys, json, platform, contextlib
E = os.path.dirname(os.path.abspath(__file__))
os.chdir(E)
logname = sys.argv[1] if len(sys.argv) > 1 else "run.log"
import yuejian_eval
from yuejian_tools import audit_data as A, stratified_eval as SE, compare_models as C, report_html as R

buf = []
def emit(s=""):
    buf.append(s)

def run(fn, argv, label):
    s = io.StringIO()
    try:
        with contextlib.redirect_stdout(s):
            rc = fn(argv)
    except SystemExit as e:
        rc = e.code
    emit("[%s] rc=%s" % (label, rc))
    txt = s.getvalue().strip()
    if txt:
        emit(txt[:1500])

emit("=== YUEJIAN Eval user-flow run ===")
emit("python %s | %s" % (platform.python_version(), platform.platform()))
emit("yuejian_eval %s @ %s" % (yuejian_eval.__version__, yuejian_eval.__file__))
emit("")
run(A.main,  ["--data", "cases.jsonl", "--out", "audit.json"], "1 audit_data")
run(SE.main, ["--probs", "preds_modelA.jsonl", "--data", "cases.jsonl", "--by", "lang", "--mode", "argmax", "--out", "strat_A.json"], "2 stratified_eval(A,by=lang)")
run(SE.main, ["--probs", "preds_modelB.jsonl", "--data", "cases.jsonl", "--by", "lang", "--mode", "argmax", "--out", "strat_B.json"], "3 stratified_eval(B,by=lang)")
run(C.main,  ["--model", "A=preds_modelA.jsonl", "--model", "B=preds_modelB.jsonl", "--out", "cmp.json"], "4 compare_models")
run(R.main,  ["report_spec.json", "--out", "report.html"], "5 report_html")

# summary
a = json.load(open("audit.json", encoding="utf-8"))
sA = json.load(open("strat_A.json", encoding="utf-8"))["strata"]
sB = json.load(open("strat_B.json", encoding="utf-8"))["strata"]
c = json.load(open("cmp.json", encoding="utf-8"))
emit("")
emit("--- SUMMARY ---")
emit("audit: n=%d verdict=%s label_counts=%s dup=%d missing=%s" % (a["n"], a["verdict"], a["label_counts"], a["duplicate_id_count"], a["missing"]))
emit("acc by lang: " + ", ".join("%s A=%.3f B=%.3f" % (k, sA[k]["accuracy"], sB[k]["accuracy"]) for k in ["zh","yue","en"]))
emit("overall: A acc=%.4f mf=%.4f | B acc=%.4f mf=%.4f" % (c["A"]["acc"], c["A"]["macro_f1"], c["B"]["acc"], c["B"]["macro_f1"]))
emit("report.html self-contained: %s" % (("no external refs" if "http" not in open("report.html",encoding="utf-8").read() else "HAS EXTERNAL REFS")))
open(os.path.join(E, logname), "w", encoding="utf-8", newline="\n").write("\n".join(buf) + "\n")
print("WROTE", logname, "| summary ok")
