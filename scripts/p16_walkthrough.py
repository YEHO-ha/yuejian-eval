# -*- coding: utf-8 -*-
"""P16 installed-wheel real-Chrome walkthrough: core workbenches, sample detail, dark/light and feedback."""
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


def wait(ws, expr, timeout=30, interval=0.3):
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


CONTRAST_JS = r"""
(function(){
  function parse(c){var m=String(c).match(/\d+(\.\d+)?/g); if(!m)return null; return m.slice(0,3).map(Number);}
  function lum(rgb){var a=rgb.map(function(v){v/=255;return v<=0.04045?v/12.92:Math.pow((v+0.055)/1.055,2.4)});return .2126*a[0]+.7152*a[1]+.0722*a[2];}
  function ratio(a,b){var l1=lum(a),l2=lum(b);return (Math.max(l1,l2)+.05)/(Math.min(l1,l2)+.05);}
  var out={};
  [['body','body'],['p14box','.p14-box'],['p14input','.p14-input'],['p14btn','.p14-btn.primary'],['p14msg','.p14-msg']].forEach(function(x){
    var el=document.querySelector(x[1]); if(!el)return; var s=getComputedStyle(el);
    var bg=s.backgroundColor, fg=s.color; if(!bg||bg==='rgba(0, 0, 0, 0)')bg=getComputedStyle(document.body).backgroundColor;
    out[x[0]]={bg:bg,fg:fg,ratio:+ratio(parse(bg),parse(fg)).toFixed(2)};
  });
  return out;
})()
"""


def run(base_url, out_dir, chrome, dataset_file, pred_a, pred_b):
    os.makedirs(out_dir, exist_ok=True)
    port = _free_port()
    profile = tempfile.mkdtemp(prefix="yj_p16_chrome_")
    proc = subprocess.Popen([chrome, "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--remote-debugging-port=%d" % port,
                             "--user-data-dir=%s" % profile, "--window-size=1600,1100", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    trace = {"schema": "yuejian.p16_walkthrough.v1", "base_url": base_url,
             "screenshots": [], "steps": [], "status": "FAILED"}
    try:
        pages = _wait_chrome(port, timeout=40)
        target = next((p for p in pages if p.get("type") == "page"), pages[0])
        ws = WS(target["webSocketDebuggerUrl"])
        ws.call("Page.enable"); ws.call("Runtime.enable"); ws.call("DOM.enable")
        ws.call("Page.navigate", {"url": base_url})
        wait(ws, "document.querySelectorAll('.page').length===14 && !!document.querySelector('#p15DataIntro')", timeout=20)
        time.sleep(0.5)
        trace["steps"].append({"step": "home", "nav": _eval(ws, "Array.from(document.querySelectorAll('#pagenav>button')).map(x=>x.innerText).join(' / ')"),
                               "primary_entries": _eval(ws, "document.querySelectorAll('#pagenav>button').length")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "01_home_dark.png")))

        # Real dataset import.
        _eval(ws, "showPage('datasets')")
        time.sleep(0.4)
        _eval(ws, "document.querySelector('#p14DsAlias').value='real_dev2'")
        set_file(ws, "#p14DsFile", dataset_file)
        _eval(ws, "uploadDataset14()")
        wait(ws, "document.querySelector('#p14DsStatus').innerText.indexOf('已导入')>=0", timeout=60)
        trace["steps"].append({"step": "dataset_import", "status": _eval(ws, "document.querySelector('#p14DsStatus').innerText")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "02_dataset_import_dark.png")))

        # Real data governance + full issue stats/pagination.
        _eval(ws, "document.querySelector('#p14DataDataset').value='real_dev2'; document.querySelector('#p15ScanMode').value='quick'; runDataDiag14()")
        wait(ws, "document.querySelector('#p14DataResult').innerText.indexOf('问题总数')>=0", timeout=90)
        trace["steps"].append({"step": "data_governance", "result": _eval(ws, "document.querySelector('#p14DataResult').innerText.slice(0,900)")})
        _eval(ws, "document.querySelector('#p14DataResult').scrollIntoView({block:'start'})")
        time.sleep(0.3)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "03_data_governance_dark.png")))

        # Two real model prediction imports + real evaluations.
        _eval(ws, "showPage('models')")
        time.sleep(0.4)
        for alias, path in (("real_s17", pred_a), ("real_s29", pred_b)):
            _eval(ws, "document.querySelector('#p14PredAliasName').value='%s'; document.querySelector('#p14PredDataset').value='real_dev2'" % alias)
            set_file(ws, "#p14PredFile", path)
            _eval(ws, "uploadPredictions14()")
            wait(ws, "document.querySelector('#p14PredStatus').innerText.indexOf('已导入')>=0", timeout=60)
            _eval(ws, "document.querySelector('#p14RunDataset').value='real_dev2'; document.querySelector('#p14RunPrediction').value='%s'; runWorkbench14()" % alias)
            wait(ws, "document.querySelector('#p14RunStatus').innerText.indexOf('完成')>=0", timeout=90)
        trace["steps"].append({"step": "prediction_imports", "status": _eval(ws, "document.querySelector('#p14RunStatus').innerText")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "04_prediction_import_dark.png")))

        # Model diagnosis with both real runs.
        _eval(ws, "showPage('results')")
        wait(ws, "document.querySelectorAll('#p14DiagRuns option').length>=2", timeout=30)
        _eval(ws, "var o=document.querySelectorAll('#p14DiagRuns option'); for(var i=0;i<o.length;i++){o[i].selected=true;} runModelDiag14()")
        wait(ws, "document.querySelector('#p14DiagResult').innerText.indexOf('比较协议')>=0", timeout=120)
        trace["steps"].append({"step": "model_diagnostics", "result": _eval(ws, "document.querySelector('#p14DiagResult').innerText.slice(0,1000)")})
        _eval(ws, "document.querySelector('#p14DiagResult').scrollIntoView({block:'start'})")
        time.sleep(0.3)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "05_model_diagnostics_dark.png")))

        # Claim verification: number absent from evidence must not be refutes.
        _eval(ws, "showPage('compare')")
        time.sleep(0.4)
        _eval(ws, "document.querySelector('#p14ClaimAnswer').value='某公司2023年营业收入同比增长6.8%。'")
        _eval(ws, "document.querySelector('#p14ClaimEvidence').value='公司发布年度报告，营业收入保持增长，未披露具体增速。'")
        _eval(ws, "runClaimCheck14()")
        wait(ws, "document.querySelector('#p14ClaimResult').innerText.indexOf('claim')>=0", timeout=40)
        trace["steps"].append({"step": "claim_check", "result": _eval(ws, "document.querySelector('#p14ClaimResult').innerText.slice(0,900)")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "06_claim_check_dark.png")))

        # YueJian specialty pipeline: explicit method and rule fallback, never a fake real model.
        _eval(ws, "showPage('compare')")
        time.sleep(0.4)
        _eval(ws, "document.querySelector('#p14ClaimAnswer').value='某公司2023年营业收入同比增长6.8%。'; document.querySelector('#p14ClaimEvidence').value='公司发布年度报告，营业收入保持增长，未披露具体增速。'; runYueJian15('baseline')")
        wait(ws, "document.querySelector('#p15YjResult').innerText.indexOf('规则回退')>=0 || document.querySelector('#p15YjResult').innerText.indexOf('RULE_HEURISTIC')>=0", timeout=60)
        trace["steps"].append({"step": "yuejian_pipeline", "result": _eval(ws, "document.querySelector('#p15YjResult').innerText.slice(0,1200)")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "06b_yuejian_pipeline_dark.png")))

        # Review queue with original row detail.
        _eval(ws, "showPage('errors')")
        time.sleep(0.4)
        _eval(ws, "document.querySelector('#p14ErrDataset').value='real_dev2'; loadReviews14('#p14ErrDataset','#p14ErrBox')")
        wait(ws, "document.querySelector('#p14ErrBox').innerText.indexOf('NEAR_DUPLICATE')>=0 || document.querySelector('#p14ErrBox').innerText.indexOf('CONFLICT_SIGNAL')>=0", timeout=30)
        trace["steps"].append({"step": "review_queue", "result": _eval(ws, "document.querySelector('#p14ErrBox').innerText.slice(0,700)")})
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "07_review_queue_dark.png")))

        # Contrast and light-theme verification.
        trace["font_info"] = _eval(ws, "({body:getComputedStyle(document.body).fontSize,h1:getComputedStyle(document.querySelector('h1')||document.body).fontSize,bodyFamily:getComputedStyle(document.body).fontFamily})")
        trace["core_ui"] = _eval(ws, "({pages:document.querySelectorAll('.page').length,nav:document.querySelectorAll('#pagenav>button').length,tables:document.querySelectorAll('table,.p14-table').length,charts:document.querySelectorAll('svg,canvas').length,feedback:Array.from(document.querySelectorAll('.p14-msg')).filter(x=>x.innerText.trim()).length})")
        trace["contrast_dark"] = _eval(ws, CONTRAST_JS)
        _eval(ws, "document.body.classList.add('light')")
        time.sleep(0.3)
        trace["contrast_light"] = _eval(ws, CONTRAST_JS)
        trace["screenshots"].append(_shot(ws, os.path.join(out_dir, "08_home_light.png")))
        _eval(ws, "showPage('datasets'); document.body.classList.remove('light')")
        time.sleep(0.2)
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
    ap.add_argument("--pred-a", required=True)
    ap.add_argument("--pred-b", required=True)
    args = ap.parse_args(argv)
    trace = run(args.base_url, args.out_dir, args.chrome, args.dataset, args.pred_a, args.pred_b)
    print(json.dumps({"status": trace.get("status"), "steps": [x["step"] for x in trace.get("steps", [])],
                      "screenshots": len(trace.get("screenshots", [])), "contrast_dark": trace.get("contrast_dark"),
                      "contrast_light": trace.get("contrast_light")}, ensure_ascii=False, indent=2))
    return 0 if trace.get("status") == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
