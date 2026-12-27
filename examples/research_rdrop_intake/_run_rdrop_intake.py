# -*- coding: utf-8 -*-
"""Reproduce research r663 R-Drop vs plain@4500 A/B (seed 17, dev2) THROUGH the shipped
yuejian_tools.compare_models tool. Example-only (no version bump). Dev2 = half-natural Chinese
development set, NOT an independent test; used here only to demo research->software intake."""
import io, os, sys, json, platform, contextlib, importlib.util, re

E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
REPO = os.path.abspath(os.path.join(E, "..", ".."))

def load_tool(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(REPO, rel))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def version():
    try:
        txt = io.open(os.path.join(REPO, "pyproject.toml"), encoding="utf-8").read()
        return re.search(r'^version\s*=\s*"([^"]+)"', txt, re.M).group(1)
    except Exception:
        return "unknown"

C = load_tool("compare_models", os.path.join("tools", "compare_models.py"))
buf = []
def emit(s=""): buf.append(s)
def run(fn, argv, label):
    s = io.StringIO()
    try:
        with contextlib.redirect_stdout(s):
            rc = fn(argv)
    except SystemExit as e:
        rc = e.code
    emit("[%s] rc=%s" % (label, rc)); t = s.getvalue().strip()
    if t: emit(t[:1500])

emit("=== Research->Software intake: R-Drop vs plain@4500 (dev2, seed 17) via shipped compare_models ===")
emit("python %s | %s | yuejian_eval %s" % (platform.python_version(), platform.platform(), version()))
run(C.main, ["--model", "g330_45_s17=probs_g330_45_s17_dev2.jsonl",
             "--model", "g330rd_45_s17=probs_g330rd_45_s17_dev2.jsonl",
             "--out", "cmp_rdrop.json"], "compare_models")
c = json.load(open("cmp_rdrop.json", encoding="utf-8"))
emit(""); emit("--- SUMMARY (dev2 2800, seed17) ---")
for m in ("g330_45_s17", "g330rd_45_s17"):
    d = c[m]
    emit("%-14s n=%d acc=%.4f mF=%.4f Rsup=%.3f Rref=%.3f Rins=%.3f"
         % (m, d["n"], d["acc"], d["macro_f1"], d["recall_supports"], d["recall_refutes"], d["recall_insufficient"]))
open(os.path.join(E, "run_rdrop.log"), "w", encoding="utf-8", newline="\n").write("\n".join(buf) + "\n")
print("\n".join(buf))
print("WROTE run_rdrop.log + cmp_rdrop.json")
