# -*- coding: utf-8 -*-
"""P17 installed-Studio real-Chrome walkthrough and responsive layout audit."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from ui_click_acceptance import WS, _free_port, _wait_chrome, _eval, _shot  # noqa: E402


def wait(ws, expr, timeout=30, interval=0.25):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            last = _eval(ws, expr)
            if last:
                return last
        except Exception as exc:
            last = str(exc)
        time.sleep(interval)
    raise RuntimeError("timeout: %s (last=%r)" % (expr, last))


def set_file(ws, selector, path):
    doc = ws.call("DOM.getDocument", {"depth": -1})["result"]["root"]["nodeId"]
    node = ws.call("DOM.querySelector", {"nodeId": doc, "selector": selector})["result"]["nodeId"]
    if not node:
        raise RuntimeError("file input not found: " + selector)
    ws.call("DOM.setFileInputFiles", {"nodeId": node, "files": [os.path.abspath(path)]})


LAYOUT_JS = r"""
(function(){
  const de=document.documentElement, b=document.body;
  return {page:(document.querySelector('.page.active')||{}).id||'',scrollWidth:de.scrollWidth,
          bodyScrollWidth:b.scrollWidth,innerWidth:window.innerWidth,
          overflow:de.scrollWidth>window.innerWidth+1,
          active:Array.from(document.querySelectorAll('#pagenav>button')).filter(x=>x.classList.contains('active')).map(x=>x.dataset.page)};
})()
"""


def run(base_url, out_dir, chrome, dataset_file, pred_a, pred_b, model_alias=None, model_dir=None):
    os.makedirs(out_dir, exist_ok=True)
    port = _free_port()
    profile = tempfile.mkdtemp(prefix="yj_p17_chrome_")
    proc = subprocess.Popen([chrome, "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--remote-debugging-port=%d" % port,
                             "--user-data-dir=%s" % profile, "--window-size=1600,1100", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    trace = {"schema": "yuejian.p17_walkthrough.v1", "base_url": base_url,
             "screenshots": [], "steps": [], "layout_audit": [], "status": "FAILED"}
    real_ok = True
    try:
        pages = _wait_chrome(port, timeout=40)
        target = next((p for p in pages if p.get("type") == "page"), pages[0])
        ws = WS(target["webSocketDebuggerUrl"])
        ws.call("Page.enable"); ws.call("Runtime.enable"); ws.call("DOM.enable")
        ws.call("Page.navigate", {"url": base_url})
        wait(ws, "document.querySelectorAll('.page').length===14 && !!document.querySelector('#p14DatasetCard')", timeout=25)
        time.sleep(0.4)
        _eval(ws, "showPage('home')")
        time.sleep(0.3)
        trace["steps"].append({"step": "home", "nav": _eval(ws, "Array.from(document.querySelectorAll('#pagenav>button')).map(x=>x.innerText).join(' / ')")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "01_home_dark.png")))

        _eval(ws, "showPage('datasets')")
        time.sleep(0.3)
        _eval(ws, "document.querySelector('#p14DsAlias').value='real_dev2'")
        set_file(ws, "#p14DsFile", dataset_file)
        _eval(ws, "uploadDataset14()")
        wait(ws, "document.querySelector('#p14DsStatus').innerText.indexOf('已导入')>=0", timeout=60)
        time.sleep(0.3)
        trace["steps"].append({"step": "dataset_import", "status": _eval(ws, "document.querySelector('#p14DsStatus').innerText")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "02_dataset_import_dark.png")))

        _eval(ws, "document.querySelector('#p14DataDataset').value='real_dev2'; document.querySelector('#p15ScanMode').value='quick'; runDataDiag14()")
        wait(ws, "document.querySelector('#p14DataResult').innerText.indexOf('问题总数')>=0", timeout=120)
        wait(ws, "document.querySelector('#p14ReviewBox').innerText.indexOf('共')>=0 || document.querySelector('#p14ReviewBox').innerText.indexOf('没有')>=0", timeout=30)
        trace["steps"].append({"step": "data_governance", "result": _eval(ws, "document.querySelector('#p14DataResult').innerText.slice(0,900)"),
                               "review_result": _eval(ws, "document.querySelector('#p14ReviewBox').innerText.slice(0,500)")})
        _eval(ws, "document.querySelector('#p14DataResult').scrollIntoView({block:'start'})")
        time.sleep(0.3)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "03_data_governance_dark.png")))

        _eval(ws, "showPage('models')")
        time.sleep(0.3)
        for alias, path in (("real_s17", pred_a), ("real_s29", pred_b)):
            _eval(ws, "document.querySelector('#p14PredAliasName').value='%s'; document.querySelector('#p14PredDataset').value='real_dev2'" % alias)
            set_file(ws, "#p14PredFile", path)
            _eval(ws, "uploadPredictions14()")
            wait(ws, "document.querySelector('#p14PredStatus').innerText.indexOf('已导入')>=0", timeout=60)
            wait(ws, "document.querySelector('#p14RunPrediction') && document.querySelector('#p14RunPrediction').value==='%s'" % alias, timeout=30)
            _eval(ws, "document.querySelector('#p14RunDataset').value='real_dev2'; document.querySelector('#p14RunPrediction').value='%s'; void runWorkbench14()" % alias)
            wait(ws, "document.querySelector('#p14RunStatus').innerText.indexOf('完成')>=0", timeout=120)
        trace["steps"].append({"step": "prediction_imports", "status": _eval(ws, "document.querySelector('#p14RunStatus').innerText")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "04_prediction_import_dark.png")))

        _eval(ws, "showPage('results')")
        wait(ws, "document.querySelectorAll('#p14DiagRuns option').length>=2", timeout=30)
        _eval(ws, "var o=Array.from(document.querySelectorAll('#p14DiagRuns option')); var a=o.find(x=>x.text.indexOf('real_s17')>=0), b=o.find(x=>x.text.indexOf('real_s29')>=0); if(a&&b){o.forEach(x=>x.selected=(x===a||x===b));}else{o.forEach(x=>x.selected=true);} runModelDiag14()")
        wait(ws, "document.querySelector('#p14DiagResult').innerText.indexOf('比较协议')>=0", timeout=120)
        trace["steps"].append({"step": "model_diagnostics", "result": _eval(ws, "document.querySelector('#p14DiagResult').innerText.slice(0,1000)"),
                               "has_matrix": _eval(ws, "document.querySelector('#p14DiagResult').innerText.indexOf('混淆矩阵')>=0"),
                               "has_error_chart": _eval(ws, "document.querySelectorAll('#p14DiagResult .p14-bar-row').length>0")})
        _eval(ws, "document.querySelector('#p14DiagResult').scrollIntoView({block:'start'})")
        time.sleep(0.3)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "05_model_diagnostics_dark.png")))
        _eval(ws, "var e=document.querySelector('#p14SampleErrors'); if(e){e.checked=true; filterSamples14();}")
        time.sleep(0.3)
        _eval(ws, "var r=document.querySelector('#p14SampleTable tbody tr'); if(r)r.click()")
        time.sleep(0.4)
        error_detail = _eval(ws, "!!document.querySelector('#p14SampleDetail') && document.querySelector('#p14SampleDetail').innerText.indexOf('claim 原文')>=0 && document.querySelector('#p14SampleDetail').innerText.indexOf('evidence 原文')>=0")
        trace["steps"].append({"step": "model_error_sample", "has_claim_and_evidence": bool(error_detail),
                               "detail": _eval(ws, "document.querySelector('#p14SampleDetail').innerText.slice(0,500)")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "05b_error_sample_dark.png")))

        _eval(ws, "showPage('compare')")
        time.sleep(0.3)
        _eval(ws, "document.querySelector('#p14ClaimAnswer').value='某公司2023年营业收入同比增长6.8%。'")
        _eval(ws, "document.querySelector('#p14ClaimEvidence').value='公司发布年度报告，营业收入保持增长，未披露具体增速。'")
        _eval(ws, "runClaimCheck14()")
        wait(ws, "document.querySelector('#p14ClaimResult').innerText.indexOf('claim')>=0", timeout=40)
        trace["steps"].append({"step": "claim_check", "result": _eval(ws, "document.querySelector('#p14ClaimResult').innerText.slice(0,900)"),
                               "has_json_wall": _eval(ws, "document.querySelector('#p14ClaimResult').innerText.indexOf('{\"')>=0")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "06_claim_check_dark.png")))

        _eval(ws, "document.querySelector('#p14ClaimAnswer').value='某公司2023年营业收入同比增长6.8%。'; document.querySelector('#p14ClaimEvidence').value='公司发布年度报告，营业收入保持增长，未披露具体增速。'; runYueJian15('baseline')")
        wait(ws, "document.querySelector('#p15YjResult').innerText.indexOf('规则回退')>=0 || document.querySelector('#p15YjResult').innerText.indexOf('RULE_HEURISTIC')>=0", timeout=60)
        trace["steps"].append({"step": "yuejian_pipeline", "result": _eval(ws, "document.querySelector('#p15YjResult').innerText.slice(0,1200)"),
                               "has_object_object": _eval(ws, "document.querySelector('#p15YjResult').innerText.indexOf('[object Object]')>=0")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "06b_yuejian_pipeline_dark.png")))

        if model_alias and model_dir:
            _eval(ws, "showPage('models')")
            _eval(ws, "document.querySelector('#p14ModelAlias').value='%s'; document.querySelector('#p14ModelPath').value='%s'; document.querySelector('#p14ModelTask').value='relation_eval'; importModel14()" % (model_alias, model_dir))
            wait(ws, "document.querySelector('#p14ModelStatus').innerText.indexOf('已登记')>=0", timeout=60)
            trace["steps"].append({"step": "model_register", "status": _eval(ws, "document.querySelector('#p14ModelStatus').innerText")})
            trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "06a_model_register_dark.png")))
            _eval(ws, "showPage('compare')")
            wait(ws, "Array.from(document.querySelectorAll('#p15YjModel option')).some(x=>x.value==='%s')" % model_alias, timeout=40)
            _eval(ws, "document.querySelector('#p15YjModel').value='%s'; loadYueJianStatus15()" % model_alias)
            wait(ws, "document.querySelector('#p15YjBadge') && document.querySelector('#p15YjBadge').innerText.indexOf('真实模型可用')>=0", timeout=60)
            _eval(ws, "document.querySelector('#p14ClaimAnswer').value='某公司2023年营业收入同比增长6.8%。'; document.querySelector('#p14ClaimEvidence').value='公司发布年度报告，营业收入同比增长6.8%。'; void runYueJian15('model')")
            wait(ws, "document.querySelector('#p15YjResult').innerText.indexOf('REAL_MODEL')>=0 || document.querySelector('#p15YjResult').innerText.indexOf('规则回退')>=0", timeout=300)
            actual = _eval(ws, "document.querySelector('#p15YjResult').innerText.indexOf('REAL_MODEL')>=0 && document.querySelector('#p15YjResult').innerText.indexOf('规则回退')<0")
            trace["steps"].append({"step": "real_model_gui", "result": _eval(ws, "document.querySelector('#p15YjResult').innerText.slice(0,1200)"),
                                   "real": actual})
            trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "06c_yuejian_real_model_dark.png")))
            if not actual:
                real_ok = False
        else:
            trace["steps"].append({"step": "real_model_gui", "status": "BLOCKED_REAL_MODEL_NOT_PROVIDED"})

        _eval(ws, "showPage('datasets')")
        time.sleep(0.2)
        _eval(ws, "document.querySelector('#p14ReviewDataset').value='real_dev2'; loadReviews14()")
        time.sleep(0.8)
        _eval(ws, "var b=document.querySelector('#p14ReviewBox button'); if(b)b.click()")
        time.sleep(0.8)
        trace["steps"].append({"step": "data_review_detail", "has_detail": _eval(ws, "!!document.querySelector('#p15RowDetailBox') && (document.querySelector('#p15RowDetailBox').innerText.indexOf('行号')>=0 || document.querySelector('#p15RowDetailBox').innerText.indexOf('row_key')>=0)")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "07_data_review_detail_dark.png")))
        _eval(ws, "document.querySelector('#p14ReviewExport').click()")
        wait(ws, "document.querySelector('#p14-toast').innerText.indexOf('已导出')>=0", timeout=40)
        trace["steps"].append({"step": "data_review_export", "status": _eval(ws, "document.querySelector('#p14-toast').innerText")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "07b_data_review_export_dark.png")))

        # Reliability report: answer-level tab -> select a real run -> export JSON report.
        _eval(ws, "showPage('compare')")
        time.sleep(0.3)
        _eval(ws, "p14ClaimTab('answer',document.querySelectorAll('#p14ClaimCard .p14-tab')[2])")
        time.sleep(0.3)
        _eval(ws, "var s=document.querySelector('#p14AnswerRuns'); if(s&&s.options.length>1){s.selectedIndex=1;}")
        _eval(ws, "void runAnswerLevel14()")
        wait(ws, "document.querySelector('#p14AnswerResult').innerText.indexOf('answer_level')>=0", timeout=60)
        trace["steps"].append({"step": "reliability_report", "result": _eval(ws, "document.querySelector('#p14AnswerResult').innerText.slice(0,700)")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "09_reliability_report_dark.png")))
        _eval(ws, "void exportReliability14()")
        wait(ws, "document.querySelector('#p14AnswerResult').innerText.indexOf('报告已生成')>=0", timeout=60)
        trace["steps"].append({"step": "reliability_report_export", "status": _eval(ws, "document.querySelector('#p14AnswerResult').innerText.slice(0,500)")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "09b_reliability_report_export_dark.png")))

        # Responsive audit: all core pages x four widths x two themes.
        widths = [1280, 1440, 1600, 1920]
        page_names = ["home", "datasets", "models", "results", "compare", "errors"]
        for theme in ("dark", "light"):
            _eval(ws, "document.body.classList.%s('light')" % ("add" if theme == "light" else "remove"))
            for width in widths:
                ws.call("Emulation.setDeviceMetricsOverride", {"width": width, "height": 1100, "deviceScaleFactor": 1, "mobile": False})
                for page in page_names:
                    _eval(ws, "showPage('%s')" % page)
                    time.sleep(0.12)
                    audit = _eval(ws, LAYOUT_JS)
                    audit.update({"width": width, "theme": theme, "page_name": page})
                    trace["layout_audit"].append(audit)
        ws.call("Emulation.clearDeviceMetricsOverride")
        _eval(ws, "document.body.classList.add('light'); showPage('home')")
        time.sleep(0.3)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "08_home_light.png")))
        _eval(ws, "document.body.classList.remove('light')")
        page_by_file = {
            "01_home_dark.png": ("home", "dark"), "02_dataset_import_dark.png": ("datasets", "dark"),
            "03_data_governance_dark.png": ("datasets", "dark"), "04_prediction_import_dark.png": ("models", "dark"),
            "05_model_diagnostics_dark.png": ("results", "dark"), "05b_error_sample_dark.png": ("results", "dark"),
            "06_claim_check_dark.png": ("compare", "dark"), "06a_model_register_dark.png": ("models", "dark"),
            "06b_yuejian_pipeline_dark.png": ("compare", "dark"), "06c_yuejian_real_model_dark.png": ("compare", "dark"),
            "07_data_review_detail_dark.png": ("datasets", "dark"), "07b_data_review_export_dark.png": ("datasets", "dark"),
            "08_home_light.png": ("home", "light"), "09_reliability_report_dark.png": ("compare", "dark"),
            "09b_reliability_report_export_dark.png": ("compare", "dark"),
        }
        trace["screenshot_map"] = []
        for path in trace["screenshots"]:
            name = os.path.basename(path)
            page, theme = page_by_file.get(name, ("unknown", "dark"))
            trace["screenshot_map"].append({"file": name, "page": page, "theme": theme})
        trace["status"] = "COMPLETED" if real_ok else "BLOCKED_REAL_MODEL"
        return trace
    finally:
        try:
            proc.terminate(); proc.wait(timeout=5)
        except Exception:
            proc.kill()
        with open(os.path.join(out_dir, "acceptance.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(trace, fh, ensure_ascii=False, indent=2)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--chrome", required=True)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--pred-a", required=True)
    ap.add_argument("--pred-b", required=True)
    ap.add_argument("--model-alias", default="")
    ap.add_argument("--model-dir", default="")
    args = ap.parse_args(argv)
    trace = run(args.base_url, args.out_dir, args.chrome, args.dataset, args.pred_a, args.pred_b,
                args.model_alias or None, args.model_dir or None)
    overflows = [x for x in trace.get("layout_audit", []) if x.get("overflow")]
    print(json.dumps({"status": trace.get("status"), "steps": [x.get("step") for x in trace.get("steps", [])],
                      "screenshots": len(trace.get("screenshots", [])),
                      "layout_checks": len(trace.get("layout_audit", [])),
                      "layout_overflows": len(overflows),
                      "object_object": any(x.get("has_object_object") for x in trace.get("steps", []) if isinstance(x, dict)),
                      "json_wall": any(x.get("has_json_wall") for x in trace.get("steps", []) if isinstance(x, dict))},
                     ensure_ascii=False, indent=2))
    return 0 if trace.get("status") == "COMPLETED" and not overflows else 1


if __name__ == "__main__":
    raise SystemExit(main())
