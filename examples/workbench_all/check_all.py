# -*- coding: utf-8 -*-
"""独立校验一键工作台：index.json 里所有示例必须 PASS、无 FAIL、示例数>=5；index.html 干净。exit 1 若否。"""
import io, json, re, sys, os
E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
idx = json.load(io.open("index.json", encoding="utf-8"))
html = io.open("index.html", encoding="utf-8").read()
errs = []
if idx.get("n_examples", 0) < 5: errs.append("too few examples discovered: %d" % idx.get("n_examples", 0))
if idx.get("n_fail", 1) != 0: errs.append("has %d FAIL" % idx.get("n_fail"))
if not idx.get("all_pass"): errs.append("all_pass is not True")
for r in idx.get("results", []):
    if r["status"] != "PASS": errs.append("example FAIL: %s (run_rc=%s check_rc=%s)" % (r["example"], r["run_rc"], r["check_rc"]))
if "<script" in html.lower(): errs.append("index.html has <script>")
if re.search(r'(src|href)\s*=\s*["\']https?://', html, re.I): errs.append("index.html external network resource")
print(json.dumps({"n_examples": idx.get("n_examples"), "n_pass": idx.get("n_pass"), "n_fail": idx.get("n_fail"),
                  "all_pass": idx.get("all_pass"), "examples": [(r["example"], r["status"]) for r in idx.get("results", [])]},
                 ensure_ascii=False, indent=2))
if errs:
    print("CHECK_FAIL: %d" % len(errs))
    for e in errs: print("  -", e)
    sys.exit(1)
print("CHECK_PASS: %d/%d examples PASS, index.html clean" % (idx["n_pass"], idx["n_examples"]))
