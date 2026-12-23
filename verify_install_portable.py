# -*- coding: utf-8 -*-
"""Linux independent-install verification: install the built wheel into a clean --target and run
the workbench FROM THE INSTALLED COPY ONLY (no source tree, no ML deps).

Mirrors verify_install.py's user-flow steps where only the wheel exists:
  1 install (pip --no-deps --target)   2 import resolves inside target
  3 python -m yuejian_tools.demo        4 python -m yuejian_tools.check_examples
  5 CLI --backend-config (registry mock) -> total=36, coverage=1.0

Run: python3 linux_verify.py --wheel <whl> --work <dir>   -> prints one JSON line, exit 0 iff ok.
"""
import argparse, json, os, subprocess, sys


def run(args, cwd, env, timeout=300):
    return subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wheel", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    site = os.path.join(work, "site")
    out = os.path.join(work, "out")
    for d in (site, out):
        os.makedirs(d, exist_ok=True)
    res = {"steps": {}, "ok": False}
    py = sys.executable

    ins = run([py, "-m", "pip", "install", "--no-deps", "--target", site, a.wheel], work, dict(os.environ))
    res["steps"]["install"] = {"rc": ins.returncode}
    if ins.returncode != 0:
        res["error"] = "install_failed"; res["stderr"] = ins.stderr[-1500:]; print(json.dumps(res)); return 1

    env = dict(os.environ)
    env["PYTHONPATH"] = site
    env["PYTHONIOENCODING"] = "utf-8"

    imp = run([py, "-c", "import yuejian_eval;print(yuejian_eval.__file__)"], work, env)
    f = (imp.stdout or "").strip()
    ok_imp = bool(f) and os.path.abspath(f).startswith(os.path.abspath(site))
    res["steps"]["import_from_site"] = {"file": f, "ok": ok_imp}
    if not ok_imp:
        res["error"] = "import_not_from_site"; print(json.dumps(res)); return 1

    dm = run([py, "-m", "yuejian_tools.demo", "--out", out], work, env)
    htmls = [x for x in os.listdir(out) if x.endswith(".html")] if os.path.isdir(out) else []
    demo_ok = dm.returncode == 0 and bool(htmls)
    if htmls:
        with open(os.path.join(out, htmls[0]), encoding="utf-8") as fh:
            h = fh.read()
        low = h.lower()
        demo_ok = demo_ok and ("YueJian Studio" in h) and not any(b in low for b in ("http://", "https://", "<iframe", "<script src"))
    res["steps"]["demo"] = {"rc": dm.returncode, "html": htmls[:1], "ok": demo_ok}
    if not demo_ok:
        res["error"] = "demo_failed"; res["stderr"] = dm.stderr[-1200:]; print(json.dumps(res)); return 1

    ce = run([py, "-m", "yuejian_tools.check_examples"], work, env)
    res["steps"]["check_examples"] = {"rc": ce.returncode, "ok": ce.returncode == 0}

    # locate packaged demo examples inside the installed package
    ex = os.path.join(site, "yuejian_tools", "data", "demo", "examples.jsonl")
    cfg = os.path.join(work, "backend_mock.json")
    with open(cfg, "w", encoding="utf-8") as fh:
        json.dump({"kind": "mock", "default": {"status": "completed", "relation": "insufficient",
                                                "evidence_ids": [], "spans": []}}, fh)
    rep = os.path.join(work, "backend_report.json")
    code = "import yuejian_eval,sys;sys.exit(yuejian_eval.main())"
    be = run([py, "-c", code, ex, "--backend-config", cfg, "--report", rep], work, env)
    tot = cov = None
    if os.path.exists(rep):
        with open(rep, encoding="utf-8") as fh:
            _r = json.load(fh)
        tot, cov = _r.get("total"), _r.get("coverage")
    be_ok = be.returncode == 0 and tot == 36 and cov == 1.0
    res["steps"]["backend_cli"] = {"rc": be.returncode, "total": tot, "coverage": cov, "ok": be_ok}
    if not be_ok:
        res["error"] = "backend_cli_failed"; res["stderr"] = be.stderr[-1200:]; print(json.dumps(res)); return 1

    # service_preflight gate from installed copy (packaged demo must all-pass at .85)
    pf_cfg = os.path.join(site, "yuejian_tools", "data", "preflight_demo.json")
    pf_out = os.path.join(work, "preflight_report.json")
    pf = run([py, "-m", "yuejian_tools.service_preflight", "--config", pf_cfg,
              "--min-acc", "0.85", "--min-coverage", "0.20", "--out", pf_out], work, env, timeout=180)
    pf_all = None
    if os.path.exists(pf_out):
        with open(pf_out, encoding="utf-8") as fh:
            pf_all = json.load(fh).get("all_pass")
    pf_ok = pf.returncode == 0 and pf_all is True
    res["steps"]["preflight_cli"] = {"rc": pf.returncode, "all_pass": pf_all, "ok": pf_ok}
    if not pf_ok:
        res["error"] = "preflight_cli_failed"; res["stderr"] = pf.stderr[-1200:]; print(json.dumps(res)); return 1

    # lang_report cross-language diagnostic -> self-contained HTML from installed copy
    ca = os.path.join(site, "yuejian_tools", "data", "canto_legal")
    lr_html = os.path.join(work, "lang_report.html"); lr_json = os.path.join(work, "lang_report.json")
    lr = run([py, "-m", "yuejian_tools.lang_report",
              "--a", "g18=" + os.path.join(ca, "canto_test360_probs.jsonl"),
              "--b", "g34=" + os.path.join(ca, "canto_test360_g34arm_probs.jsonl"),
              "--min-acc", "0.85", "--html", lr_html, "--out", lr_json], work, env, timeout=180)
    lr_ok = lr.returncode == 0 and os.path.exists(lr_html)
    if lr_ok:
        with open(lr_html, encoding="utf-8") as fh:
            hh = fh.read().lower()
        lr_ok = ("http://" not in hh) and ("https://" not in hh)
    res["steps"]["lang_report"] = {"rc": lr.returncode, "ok": lr_ok}
    if not lr_ok:
        res["error"] = "lang_report_failed"; res["stderr"] = lr.stderr[-1200:]; print(json.dumps(res)); return 1

    # repro_audit: documented metrics reproduce from packaged preds
    ra_spec = os.path.join(site, "yuejian_tools", "data", "repro_spec_demo.json")
    ra_out = os.path.join(work, "repro_report.json")
    ra = run([py, "-m", "yuejian_tools.repro_audit", "--spec", ra_spec, "--out", ra_out], work, env, timeout=180)
    ra_all = None
    if os.path.exists(ra_out):
        with open(ra_out, encoding="utf-8") as fh:
            ra_all = json.load(fh).get("all_match")
    ra_ok = ra.returncode == 0 and ra_all is True
    res["steps"]["repro_audit"] = {"rc": ra.returncode, "all_match": ra_all, "ok": ra_ok}
    if not ra_ok:
        res["error"] = "repro_audit_failed"; res["stderr"] = ra.stderr[-1200:]; print(json.dumps(res)); return 1

    # audit_data --shortcut-auto: derive cues via slot_features must RUN from the installed copy
    sa_data = os.path.join(work, "sa_demo.jsonl")
    with open(sa_data, "w", encoding="utf-8") as fh:
        for r in ({"id": "1", "claim": "公司于2019年成立。", "evidence": "该公司于2020年正式成立。", "label": "refutes"},
                  {"id": "2", "claim": "公司于2019年成立。", "evidence": "该公司于2019年正式成立。", "label": "supports"}):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    sa_out = os.path.join(work, "shortcut_report.json")
    sa = run([py, "-m", "yuejian_tools.audit_data", "--data", sa_data,
              "--shortcut-auto", "--shortcut-out", sa_out], work, env, timeout=180)
    sa_rep = None
    if os.path.exists(sa_out):
        with open(sa_out, encoding="utf-8") as fh:
            sa_rep = json.load(fh)
    sa_ok = (sa.returncode == 0 and sa_rep is not None
             and sa_rep.get("risk_fields") == ["num_mismatch"])
    res["steps"]["shortcut_auto"] = {"rc": sa.returncode,
                                     "risk_fields": (sa_rep or {}).get("risk_fields"), "ok": bool(sa_ok)}
    if not sa_ok:
        res["error"] = "shortcut_auto_failed"; res["stderr"] = sa.stderr[-1200:]; print(json.dumps(res)); return 1

    # error_decomp: bucket share + ceiling must RUN from the installed copy
    ed_data = os.path.join(work, "ed_demo.jsonl")
    with open(ed_data, "w", encoding="utf-8") as fh:
        for r in ({"uid": "1", "gold": "refutes", "pred": "supports", "claim": "A公司于2019年成立", "evidence": "A公司于2020年成立"},
                  {"uid": "2", "gold": "supports", "pred": "supports", "claim": "B公司于2018年成立", "evidence": "B公司于2018年成立"}):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    ed_out = os.path.join(work, "error_decomp_report.json")
    edr = run([py, "-m", "yuejian_tools.error_decomp", "--data", ed_data, "--out", ed_out], work, env, timeout=180)
    ed_rep = None
    if os.path.exists(ed_out):
        with open(ed_out, encoding="utf-8") as fh:
            ed_rep = json.load(fh)
    ed_ok = (edr.returncode == 0 and ed_rep is not None and ed_rep.get("n") == 2
             and ed_rep.get("total_errors") == 1)
    res["steps"]["error_decomp"] = {"rc": edr.returncode, "n": (ed_rep or {}).get("n"),
                                    "errors": (ed_rep or {}).get("total_errors"), "ok": bool(ed_ok)}
    if not ed_ok:
        res["error"] = "error_decomp_failed"; res["stderr"] = edr.stderr[-1200:]; print(json.dumps(res)); return 1

    # ab_seeds: arm x seed paired McNemar + verdict must RUN from the installed copy
    ab_files = {}
    for arm, wrong in (("A", 0), ("B", 12)):
        names = []
        for k in range(3):
            p = os.path.join(work, "ab_%s%d.jsonl" % (arm, k))
            with open(p, "w", encoding="utf-8") as fh:
                for i in range(40):
                    pred = "refutes" if (arm == "B" and i < wrong) else "supports"
                    fh.write(json.dumps({"uid": str(i), "gold": "supports", "pred": pred}) + "\n")
            names.append(p)
        ab_files[arm] = names
    ab_out = os.path.join(work, "ab_seeds_report.json")
    abr = run([py, "-m", "yuejian_tools.ab_seeds",
               "--arm", "A=" + ",".join(ab_files["A"]),
               "--arm", "B=" + ",".join(ab_files["B"]),
               "--json-out", ab_out], work, env, timeout=180)
    ab_rep = None
    if os.path.exists(ab_out):
        with open(ab_out, encoding="utf-8") as fh:
            ab_rep = json.load(fh)
    ab_pair = (ab_rep or {}).get("pairs", {}).get("A vs B", {})
    ab_ok = (abr.returncode == 0 and ab_rep is not None and ab_rep.get("n") == 40
             and ab_pair.get("mean_delta_pp") == -30.0 and ab_pair.get("verdict") == "significant")
    res["steps"]["ab_seeds"] = {"rc": abr.returncode, "n": (ab_rep or {}).get("n"),
                                "delta_pp": ab_pair.get("mean_delta_pp"),
                                "verdict": ab_pair.get("verdict"), "ok": bool(ab_ok)}
    if not ab_ok:
        res["error"] = "ab_seeds_failed"; res["stderr"] = abr.stderr[-1200:]; print(json.dumps(res)); return 1

    res["ok"] = all(s.get("ok", s.get("rc") == 0) for s in res["steps"].values())
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
