# -*- coding: utf-8 -*-
"""一键工作台 meta-runner（S 整合/版本回归）：发现 examples/ 下含 `_run*.py`+`_check*.py` 的示例，
逐个执行「run -> check」，汇总成 index.json + index.html（每示例 PASS/FAIL、耗时、尾部输出）。
仅标准库 + 仓库源码；用于防示例腐烂、给参赛/展示一个「一把跑通」的总览入口。"""
import os, sys, glob, json, time, subprocess, io, html as H, tempfile

E = os.path.dirname(os.path.abspath(__file__))
EX = os.path.abspath(os.path.join(E, ".."))
REPO = os.path.abspath(os.path.join(EX, ".."))
SKIP = {"_out", "data"}
PY = sys.executable

def ensure_tools_alias():
    """让 `import yuejian_tools` 在子进程可解析：在临时目录建 yuejian_tools -> REPO/tools 目录联接。"""
    alias_dir = os.path.join(tempfile.gettempdir(), "_yjwb_alias")
    link = os.path.join(alias_dir, "yuejian_tools")
    src = os.path.join(REPO, "tools")
    try:
        if not os.path.exists(link):
            os.makedirs(alias_dir, exist_ok=True)
            try:
                import _winapi; _winapi.CreateJunction(src, link)
            except Exception:
                try: os.symlink(src, link, target_is_directory=True)
                except Exception: pass
    except Exception:
        pass
    return alias_dir if os.path.isdir(link) else None

def discover():
    items = []
    for name in sorted(os.listdir(EX)):
        d = os.path.join(EX, name)
        if not os.path.isdir(d) or name in SKIP:
            continue
        runs = sorted(glob.glob(os.path.join(d, "_run*.py")))
        checks = sorted(glob.glob(os.path.join(d, "_check*.py")))
        if runs and checks:
            items.append({"example": name, "run": runs[0], "check": checks[0]})
    return items

def run_py(path, cwd, timeout=240):
    t0 = time.time()
    env = dict(os.environ)
    parts = [REPO]
    alias = ensure_tools_alias()
    if alias: parts.insert(0, alias)
    if env.get("PYTHONPATH"): parts.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(parts)
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        p = subprocess.run([PY, "-X", "utf8", path], cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
        rc = p.returncode; out = (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        rc = 124; out = "TIMEOUT"
    except Exception as e:
        rc = 1; out = "EXC: %r" % e
    return rc, out, round(time.time() - t0, 1)

def tail(s, n=1200):
    s = s.strip()
    return s[-n:]

def main():
    items = discover()
    results = []
    for it in items:
        d = os.path.dirname(it["run"])
        rrc, rout, rsec = run_py(it["run"], d)
        crc, cout, csec = run_py(it["check"], d)
        ok = (rrc == 0 and crc == 0 and "Traceback" not in (rout + cout) and "CHECK_FAIL" not in cout)
        results.append({"example": it["example"], "status": "PASS" if ok else "FAIL",
                        "run_rc": rrc, "check_rc": crc, "seconds": round(rsec + csec, 1),
                        "run_tail": tail(rout, 600), "check_tail": tail(cout, 600)})
    npass = sum(1 for r in results if r["status"] == "PASS")
    idx = {"workbench": "examples-all", "n_examples": len(results), "n_pass": npass,
           "n_fail": len(results) - npass, "all_pass": npass == len(results) and len(results) > 0, "results": results}
    io.open(os.path.join(E, "index.json"), "w", encoding="utf-8", newline="\n").write(json.dumps(idx, ensure_ascii=False, indent=2))

    rows = "".join(
        "<tr class='%s'><td>%s</td><td>%s</td><td>%d</td><td>%d</td><td>%s</td><td><pre>%s</pre></td></tr>"
        % ("ok" if r["status"] == "PASS" else "bad", H.escape(r["example"]), r["status"], r["run_rc"], r["check_rc"],
           r["seconds"], H.escape(r["check_tail"][-300:])) for r in results)
    doc = ("<!doctype html><html lang='zh'><head><meta charset='utf-8'><title>YUEJIAN Eval · 一键工作台总览</title>"
           "<style>body{font-family:system-ui,'Microsoft YaHei',sans-serif;margin:24px;color:#1c1c1c}"
           "table{border-collapse:collapse;width:100%%;font-size:13px}th,td{border:1px solid #ddd;padding:6px;vertical-align:top}"
           "th{background:#f3f6fa}tr.ok td:first-child{border-left:4px solid #1a9850}tr.bad td:first-child{border-left:4px solid #d73027}"
           "pre{margin:0;white-space:pre-wrap;max-height:120px;overflow:auto;font-size:11px;color:#444}"
           ".hd{background:#eef4ff;padding:12px;border-radius:8px;margin-bottom:14px}</style></head><body>"
           "<div class='hd'><h2>YUEJIAN Eval · 一键工作台总览</h2>"
           "<p>示例 %d 个；PASS <b>%d</b> / FAIL <b>%d</b>；%s</p>"
           "<p style='color:#666;font-size:12px'>自动发现 examples/*/（含 _run*.py+_check*.py），逐个 run→check；本页为离线总览，无外链。</p></div>"
           "<table><thead><tr><th>示例</th><th>状态</th><th>run_rc</th><th>check_rc</th><th>秒</th><th>check 尾部</th></tr></thead><tbody>%s</tbody></table>"
           "</body></html>") % (len(results), npass, len(results) - npass, "全部通过 ✅" if idx["all_pass"] else "存在失败 ❌", rows)
    io.open(os.path.join(E, "index.html"), "w", encoding="utf-8", newline="\n").write(doc)
    print(json.dumps({"n_examples": len(results), "n_pass": npass, "n_fail": len(results) - npass,
                      "examples": [(r["example"], r["status"]) for r in results]}, ensure_ascii=False, indent=2))
    print("WROTE index.json index.html")
    print("ALL_DONE" if idx["all_pass"] else "ALL_HAS_FAIL")
    sys.exit(0 if idx["all_pass"] else 1)

if __name__ == "__main__":
    main()
