# -*- coding: utf-8 -*-
"""独立校验一键工作台 + golden 漂移守卫：index.json 里所有示例必须 PASS、无 FAIL、示例数>=5；
若存在 golden.json，则**发现示例集必须与 golden 完全一致**（防静默丢示例/未登记新增）；index.html 干净。"""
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
# golden drift guard
cur = sorted(r["example"] for r in idx.get("results", []))
if os.path.exists("golden.json"):
    g = json.load(io.open("golden.json", encoding="utf-8"))
    exp = sorted(g.get("expected_examples", []))
    missing = [x for x in exp if x not in cur]
    extra = [x for x in cur if x not in exp]
    if missing: errs.append("golden missing examples (silently dropped?): %s" % missing)
    if extra: errs.append("unregistered new examples (update golden.json): %s" % extra)
    if g.get("require_all_pass") and not idx.get("all_pass"): errs.append("golden require_all_pass but not all pass")
else:
    errs.append("golden.json missing (drift guard inactive)")
if "<script" in html.lower(): errs.append("index.html has <script>")
if re.search(r'(src|href)\s*=\s*["\']https?://', html, re.I): errs.append("index.html external network resource")
print(json.dumps({"n_examples": idx.get("n_examples"), "n_pass": idx.get("n_pass"), "n_fail": idx.get("n_fail"),
                  "all_pass": idx.get("all_pass"), "golden_set_match": not any("golden" in e for e in errs),
                  "examples": [(r["example"], r["status"]) for r in idx.get("results", [])]}, ensure_ascii=False, indent=2))
if errs:
    print("CHECK_FAIL: %d" % len(errs))
    for e in errs: print("  -", e)
    sys.exit(1)
print("CHECK_PASS: %d/%d examples PASS, golden set match, index.html clean" % (idx["n_pass"], idx["n_examples"]))
