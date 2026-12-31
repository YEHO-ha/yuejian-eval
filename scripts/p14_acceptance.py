# -*- coding: utf-8 -*-
"""P14 real-Chrome click acceptance over the existing Studio workbench.

Requires a running localhost Studio and Google Chrome.  It clicks the real P14
panels, uploads real files through the browser file input, runs the real
backend endpoints and saves PNG screenshots plus a JSON trace.  It exits
non-zero if any expected result is missing.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
TOOLS_DIR = os.path.join(TOOLS, "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from ui_click_acceptance import WS, _free_port, _wait_chrome, _eval, _shot  # noqa: E402


def _wait_until(ws, expression, timeout=25, interval=0.25):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            last = _eval(ws, expression)
            if last:
                return last
        except Exception as exc:
            last = str(exc)
        time.sleep(interval)
    raise RuntimeError("timeout waiting for %s (last=%r)" % (expression, last))


def _set_file(ws, selector, path):
    doc = ws.call("DOM.getDocument", {"depth": -1})["result"]["root"]["nodeId"]
    node = ws.call("DOM.querySelector", {"nodeId": doc, "selector": selector})["result"]["nodeId"]
    if not node:
        raise RuntimeError("file input not found: %s" % selector)
    ws.call("DOM.setFileInputFiles", {"nodeId": node, "files": [os.path.abspath(path)]})


def run(base_url, out_dir, chrome, dataset_file, prediction_file, timeout=120):
    os.makedirs(out_dir, exist_ok=True)
    port = _free_port()
    import tempfile
    profile = tempfile.mkdtemp(prefix="yj_p14_chrome_")
    cmd = [chrome, "--headless=new", "--disable-gpu", "--no-first-run",
           "--no-default-browser-check", "--remote-debugging-port=%d" % port,
           "--user-data-dir=%s" % profile, "--window-size=1600,1100", "about:blank"]
    import subprocess
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    trace = {"schema": "yuejian.p14_acceptance_trace.v1", "base_url": base_url,
             "screenshots": [], "steps": [], "status": "FAILED"}
    try:
        pages = _wait_chrome(port, timeout=40)
        target = next((p for p in pages if p.get("type") == "page"), pages[0])
        ws = WS(target["webSocketDebuggerUrl"])
        ws.call("Page.enable"); ws.call("Runtime.enable"); ws.call("DOM.enable")
        ws.call("Page.navigate", {"url": base_url})
        _wait_until(ws, "!!document.querySelector('#p14HomeCard')", timeout=20)
        time.sleep(0.8)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "01_home.png")))
        trace["steps"].append({"step": "home", "page": _eval(ws, "document.querySelector('.page.active').id"),
                               "workspace_loaded": bool(_eval(ws, "document.querySelector('#p14WorkspaceBox') && document.querySelector('#p14WorkspaceBox').innerText.length > 10"))})

        # Datasets: real file upload through the browser input.
        _eval(ws, "showPage('datasets')")
        time.sleep(0.5)
        _eval(ws, "document.querySelector('#p14DsAlias').value='demo'")
        _set_file(ws, "#p14DsFile", dataset_file)
        _eval(ws, "uploadDataset14()")
        _wait_until(ws, "document.querySelector('#p14DsStatus').innerText.includes('已导入')", timeout=40)
        trace["steps"].append({"step": "dataset_import", "status": _eval(ws, "document.querySelector('#p14DsStatus').innerText")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "02_dataset_import.png")))

        _eval(ws, "document.querySelector('#p14DataDataset').value='demo'; runDataDiag14()")
        _wait_until(ws, "document.querySelector('#p14DataResult').innerText.includes('行数')", timeout=60)
        trace["steps"].append({"step": "data_diagnostics", "result": _eval(ws, "document.querySelector('#p14DataResult').innerText.slice(0,700)")})
        _eval(ws, "document.querySelector('#p14DataResult').scrollIntoView({block:'start'})")
        time.sleep(0.3)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "03_data_diagnostics.png")))

        # Models: import a prediction file through the browser and run an actual evaluation.
        _eval(ws, "showPage('models')")
        time.sleep(0.5)
        _eval(ws, "document.querySelector('#p14PredAliasName').value='pred_ui'")
        _eval(ws, "document.querySelector('#p14PredDataset').value='demo'")
        _set_file(ws, "#p14PredFile", prediction_file)
        _eval(ws, "uploadPredictions14()")
        _wait_until(ws, "document.querySelector('#p14PredStatus').innerText.includes('已导入')", timeout=40)
        trace["steps"].append({"step": "prediction_import", "status": _eval(ws, "document.querySelector('#p14PredStatus').innerText")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "04_prediction_import.png")))

        _eval(ws, "document.querySelector('#p14RunDataset').value='demo'; document.querySelector('#p14RunPrediction').value='pred_ui'; runWorkbench14()")
        _wait_until(ws, "document.querySelector('#p14RunStatus').innerText.includes('完成')", timeout=60)
        trace["steps"].append({"step": "workbench_run", "status": _eval(ws, "document.querySelector('#p14RunStatus').innerText")})

        # Results: multi-run diagnostics with sample drill-down.
        _eval(ws, "showPage('results')")
        _wait_until(ws, "document.querySelectorAll('#p14DiagRuns option').length > 0", timeout=30)
        _eval(ws, "var o=document.querySelectorAll('#p14DiagRuns option'); for(var i=0;i<o.length;i++){o[i].selected=true;} runModelDiag14()")
        _wait_until(ws, "document.querySelector('#p14DiagResult').innerText.includes('比较协议')", timeout=90)
        trace["steps"].append({"step": "model_diagnostics", "result": _eval(ws, "document.querySelector('#p14DiagResult').innerText.slice(0,900)")})
        _eval(ws, "document.querySelector('#p14DiagResult').scrollIntoView({block:'start'})")
        time.sleep(0.3)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "05_model_diagnostics.png")))

        # Compare/reliability: claim extraction + evidence comparison + doubt spans.
        _eval(ws, "showPage('compare')")
        time.sleep(0.4)
        _eval(ws, "document.querySelector('#p14ClaimAnswer').value='某市2023年地区生产总值同比增长6.8%。'")
        _eval(ws, "document.querySelector('#p14ClaimEvidence').value='统计公报显示，某市2023年地区生产总值同比增长9.9%。'")
        _eval(ws, "runClaimCheck14()")
        _wait_until(ws, "document.querySelector('#p14ClaimResult').innerText.includes('claim')", timeout=40)
        trace["steps"].append({"step": "claim_check", "result": _eval(ws, "document.querySelector('#p14ClaimResult').innerText.slice(0,900)")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "06_claim_check.png")))

        # Review queue.
        _eval(ws, "showPage('errors')")
        time.sleep(0.4)
        _eval(ws, "document.querySelector('#p14ErrDataset').value='demo'; loadReviews14('#p14ErrDataset','#p14ErrBox')")
        _wait_until(ws, "document.querySelector('#p14ErrBox').innerText.includes('DUPLICATE_ID') || document.querySelector('#p14ErrBox').innerText.includes('确认')", timeout=30)
        trace["steps"].append({"step": "review_queue", "result": _eval(ws, "document.querySelector('#p14ErrBox').innerText.slice(0,600)")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "07_review_queue.png")))

        trace["status"] = "COMPLETED"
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
    ap.add_argument("--prediction", required=True)
    args = ap.parse_args(argv)
    trace = run(args.base_url, args.out_dir, args.chrome, args.dataset, args.prediction)
    print(json.dumps({"status": trace.get("status"), "steps": [x["step"] for x in trace.get("steps", [])],
                      "screenshots": len(trace.get("screenshots", []))}, ensure_ascii=False, indent=2))
    return 0 if trace.get("status") == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
