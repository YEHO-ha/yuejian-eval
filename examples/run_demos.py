#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run all offline demos -> examples/_out/. Cross-platform: `python examples/run_demos.py`.
Uses the current interpreter (python -m yuejian_tools.<tool>). Outputs go to files (no stdout piping)."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "_out")
os.makedirs(OUT, exist_ok=True)
PY = sys.executable

# (module, extra, out_json, html_name, html_flag)  -- html_flag differs per tool
JOBS = [
    ("yuejian_tools.rel_evid_stress", ["--demo"], "rel_stress.json", None, None),
    ("yuejian_tools.span_evid_stress", ["--demo"], "span_stress.json", None, None),
    ("yuejian_tools.rerank_select", ["--demo"], "rerank_select.json", None, None),
    ("yuejian_tools.service_select_judge", ["--demo"], "service_select.json", "service_select.html", "--out"),
    ("yuejian_tools.select_riskcov", ["--demo"], "riskcov.json", "riskcov.html", "--html"),
    ("yuejian_tools.gen_judge_eval", ["--demo", "--task", "relation"], "gen_judge_rel.json", "gen_judge_rel.html", "--html"),
    ("yuejian_tools.gen_judge_eval", ["--demo", "--task", "select"], "gen_judge_sel.json", "gen_judge_sel.html", "--html"),
    ("yuejian_tools.gen_judge_eval", ["--demo", "--task", "span"], "gen_judge_span.json", "gen_judge_span.html", "--html"),
]


def main():
    ok = 0
    for mod, extra, outjson, html, htmlflag in JOBS:
        cmd = [PY, "-m", mod] + extra
        if html:
            cmd += [htmlflag, os.path.join(OUT, html)]
        print(">>", " ".join([mod] + extra + ([htmlflag, html] if html else [])))
        with open(os.path.join(OUT, outjson), "w", encoding="utf-8") as f:
            rc = subprocess.run(cmd, stdout=f).returncode
        print("   exit", rc, "->", outjson, (("+ " + html) if html else ""))
        ok += (rc == 0)
    print("\nDONE %d/%d demos OK; artifacts in %s" % (ok, len(JOBS), OUT))
    return 0 if ok == len(JOBS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
