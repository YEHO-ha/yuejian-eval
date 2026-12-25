"""W04 real user-operation receipt: a user brings their OWN samples + two prediction files,
then runs the installed wheel end-to-end (highlight/evidence -> compare -> export) and we assert
the artifacts are real. Run with PYTHONPATH=<installed target> and sys.executable from a neutral cwd.

  python scripts/w04_user_receipt.py --out scripts/w04_receipt.json
Writes a JSON receipt with exact commands, exit codes, byte sizes and boolean checks.
"""
import argparse, json, os, subprocess, sys, tempfile, hashlib


def w(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(65536), b""):
            h.update(b)
    return h.hexdigest()


def run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    return {"cmd": " ".join(cmd), "exit": p.returncode,
            "stdout": (p.stdout or ""),
            "stdout_tail": (p.stdout or "")[-400:], "stderr_tail": (p.stderr or "")[-400:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="scripts/w04_receipt.json")
    a = ap.parse_args()
    d = tempfile.mkdtemp(prefix="w04_")
    # ---- the user's OWN small labelled file (relation + char spans) ----
    a1 = "公司计划在明年完成A项目。"
    a2 = "董事会否决了该提案。"
    a3 = "具体金额尚未披露。"
    samples = [
        {"id": "s1", "group_id": "g1", "lang": "zh", "question": "A项目是否明年完成？",
         "answer": a1, "evidence": [{"id": "e1", "text": a1}],
         "reference": {"relation": "refutes", "evidence_ids": None,
                       "spans": [{"start": 5, "end": 12, "text": a1[5:12]}]}},
        {"id": "s2", "group_id": "g2", "lang": "zh", "question": "提案是否通过？",
         "answer": a2, "evidence": [{"id": "e1", "text": a2}],
         "reference": {"relation": "supports", "evidence_ids": ["e1"], "spans": []}},
        {"id": "s3", "group_id": "g3", "lang": "zh", "question": "金额是多少？",
         "answer": a3, "evidence": [{"id": "e1", "text": a3}],
         "reference": {"relation": "insufficient", "evidence_ids": None, "spans": None}},
    ]
    smp = os.path.join(d, "my_samples.jsonl")
    w(smp, samples)
    # v1: wrong s2 relation + wrong s1 span ; v2: fixes both but breaks s3 (-> 1 fix + 1 regress)
    v1 = [
        {"id": "s1", "status": "completed", "relation": "refutes", "evidence_ids": [],
         "spans": [{"start": 6, "end": 12, "text": a1[6:12]}]},
        {"id": "s2", "status": "completed", "relation": "refutes", "evidence_ids": ["e1"], "spans": []},
        {"id": "s3", "status": "completed", "relation": "insufficient", "evidence_ids": [], "spans": []},
    ]
    v2 = [
        {"id": "s1", "status": "completed", "relation": "refutes", "evidence_ids": [],
         "spans": [{"start": 5, "end": 12, "text": a1[5:12]}]},
        {"id": "s2", "status": "completed", "relation": "supports", "evidence_ids": ["e1"], "spans": []},
        {"id": "s3", "status": "completed", "relation": "supports", "evidence_ids": [], "spans": []},
    ]
    p1 = os.path.join(d, "preds_v1.jsonl"); w(p1, v1)
    p2 = os.path.join(d, "preds_v2.jsonl"); w(p2, v2)

    html = os.path.join(d, "workbench_report.html")
    rep = os.path.join(d, "summary.md")
    san = os.path.join(d, "sanitized.json")
    wb = os.path.join(d, "studio_wb.html")
    py = sys.executable
    cmds = []
    cmds.append(run([py, "-m", "yuejian_eval", "--version"], d))
    cmds.append(run([py, "-m", "yuejian_eval", smp, "--predictions", p2, "--baseline", p1,
                     "--html", html, "--include-text", "--report", rep, "--report-format", "md"], d))
    cmds.append(run([py, "-m", "yuejian_tools.studio_workbench", "sanitize",
                     "--samples", smp, "--preds", p2, "--out", san], d))
    cmds.append(run([py, "-m", "yuejian_tools.studio_workbench", "build", wb], d))

    checks = {}
    ok_all = all(c["exit"] == 0 for c in cmds)
    checks["all_exit_0"] = ok_all
    if os.path.exists(html):
        h = open(html, encoding="utf-8").read()
        checks["html_has_mark"] = "<mark" in h
        checks["html_has_baseline"] = ("基线" in h and "回归" in h)
        checks["html_no_remote"] = ("http://" not in h and "https://" not in h
                                    and "<script src" not in h and "<link " not in h)
        checks["html_bytes"] = os.path.getsize(html)
    else:
        checks["html_has_mark"] = False; checks["html_no_remote"] = False; checks["html_bytes"] = 0
    if os.path.exists(rep):
        t = open(rep, encoding="utf-8").read(); low = t.lower()
        checks["report_bytes"] = os.path.getsize(rep)
        checks["report_has_metric"] = ("f1" in low or "macro" in low or "准确" in t)
    else:
        checks["report_bytes"] = 0; checks["report_has_metric"] = False
    # baseline regression lives in the eval JSON (stdout) + HTML 基线 pane, not the md summary
    ev = cmds[1]["stdout"]
    checks["stdout_has_regression"] = ('"regression"' in ev)
    if os.path.exists(san):
        j = json.load(open(san, encoding="utf-8"))
        checks["sanitize_samples"] = len(j.get("samples", []))
        checks["sanitize_has_sha"] = bool(j.get("inputs", {}).get("samples_sha256"))
        checks["sanitize_has_metrics"] = bool(j.get("relation_metrics"))
        checks["sanitize_no_text"] = not any("answer" in s for s in j.get("samples", []))
    else:
        checks["sanitize_samples"] = 0; checks["sanitize_has_sha"] = False
        checks["sanitize_has_metrics"] = False; checks["sanitize_no_text"] = False
    checks["studio_wb_bytes"] = os.path.getsize(wb) if os.path.exists(wb) else 0

    passed = (ok_all and checks.get("html_has_mark") and checks.get("html_no_remote")
              and checks.get("html_has_baseline") and checks.get("report_has_metric")
              and checks.get("stdout_has_regression")
              and checks.get("sanitize_has_sha") and checks.get("sanitize_has_metrics")
              and checks.get("sanitize_no_text") and checks.get("studio_wb_bytes", 0) > 0)
    receipt = {"passed": passed, "temp_dir": d, "commands": cmds, "checks": checks,
               "inputs_sha256": {"samples": sha(smp), "preds_v1": sha(p1), "preds_v2": sha(p2)}}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(receipt, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
