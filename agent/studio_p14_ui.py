# -*- coding: utf-8 -*-
"""P14 Studio UI fragment: imports, diagnostics, review and claim verification.

The fragment is injected into the existing 14-page Studio shell.  It does not
create a second application and it does not replace the existing pages; it adds
a focused workbench area to the pages the user already has.
"""
from __future__ import annotations

P14_STYLE = r"""
<style id="p14-style">
.p14-card{margin-top:14px;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px;color:var(--fg)}
.p14-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px}
.p14-box{border:1px solid var(--border-subtle,var(--line));border-radius:10px;padding:10px;background:var(--surface-raised,var(--panel2));color:var(--text-primary,var(--fg))}
.p14-box h4{margin:0 0 6px;font-size:14px}
.p14-inline{display:flex;gap:8px;flex-wrap:wrap;align-items:end}
.p14-inline label{font-size:12px;color:var(--text-muted,var(--mut))}
.p14-input,.p14-select{max-width:360px;width:100%;padding:7px 9px;border:1px solid var(--border-strong,var(--line));border-radius:7px;background:var(--surface-input,var(--bg));color:var(--text-primary,var(--fg))}
.p14-select[multiple]{min-height:86px}
.p14-btn{cursor:pointer;border:1px solid var(--border-strong,var(--line));background:var(--surface-raised,var(--panel2));color:var(--text-primary,var(--fg));border-radius:7px;padding:7px 10px}
.p14-btn.primary{background:var(--accent,var(--acc));color:var(--accent-contrast,#00131f);border-color:var(--accent,var(--acc));font-weight:700}
.p14-btn.danger{background:color-mix(in srgb,var(--danger,var(--bad)) 12%,var(--surface-raised,var(--panel2)));color:var(--danger,var(--bad));border-color:var(--danger,var(--bad))}
.p14-table{width:100%;border-collapse:collapse;font-size:12px;color:var(--text-primary,var(--fg))}
.p14-table th,.p14-table td{border-bottom:1px solid var(--border-subtle,var(--line));padding:6px 7px;text-align:left;vertical-align:top}
.p14-table th{color:var(--text-muted,var(--mut))}
.p14-table tr:hover{background:var(--surface-hover,var(--panel2));cursor:pointer}
.p14-pill{display:inline-block;padding:2px 7px;border-radius:999px;background:color-mix(in srgb,var(--accent,var(--acc)) 16%,var(--surface-raised,var(--panel2)));color:var(--accent-text,var(--acc));font-size:11px}
.p14-ok{color:var(--success,var(--ok))}.p14-warn{color:var(--warning,var(--warn))}.p14-bad{color:var(--danger,var(--bad))}
.p14-scroll{max-height:420px;overflow:auto;border:1px solid var(--border-subtle,var(--line));border-radius:8px}
.p14-msg{font-size:12px;color:var(--text-secondary,var(--mut));margin-top:6px}
.p14-mark{background:color-mix(in srgb,var(--warning,var(--warn)) 35%,transparent);border-radius:3px;padding:0 1px;color:var(--text-primary,var(--fg))}
.p14-doubt{background:color-mix(in srgb,var(--danger,var(--bad)) 26%,transparent);border-bottom:2px solid var(--danger,var(--bad));border-radius:3px;padding:0 1px;color:var(--text-primary,var(--fg))}
.p14-detail{white-space:pre-wrap;background:var(--surface-page,var(--bg));border:1px solid var(--border-subtle,var(--line));border-radius:8px;padding:10px;font-size:12px;max-height:300px;overflow:auto;color:var(--text-primary,var(--fg))}
.p14-tabs{display:flex;gap:6px;margin:8px 0}
.p14-tab{padding:5px 10px;border-radius:7px;background:var(--surface-raised,var(--panel2));cursor:pointer;font-size:12px;color:var(--text-secondary,var(--mut))}
.p14-tab.active{background:var(--accent,var(--acc));color:var(--accent-contrast,#00131f)}
details.p14-raw{margin-top:8px} details.p14-raw pre{max-height:240px;overflow:auto;background:var(--surface-page,var(--bg));color:var(--text-primary,var(--fg));padding:8px;border-radius:6px}
</style>
"""

P14_HTML = r"""
<div id="p14-toast" class="p14-msg"></div>
"""

P14_SCRIPT = r"""
<script>
(function(){
const P14={bootstrap:null,runReport:null,dataReport:null,claim:null,review:null};
const $14=s=>document.querySelector(s);
function esc14(s){return String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function fmt(x){return x==null?'—':(typeof x==='number'?Number(x).toFixed(4):String(x));}
function pct14(x){return x==null?'—':(100*Number(x)).toFixed(2)+'%';}
function toast14(msg,bad){const el=$14('#p14-toast'); if(!el)return; el.textContent=msg; el.className='p14-msg '+(bad?'p14-bad':'p14-ok');}
async function api14(path,opt){
  const r=await fetch(path,opt||{});
  let data={}; try{data=await r.json();}catch(e){data={ok:false,error:'响应不是 JSON'};}
  if(!r.ok||data.ok===false){const err=new Error(data.message||data.error||('HTTP '+r.status)); err.data=data; throw err;}
  return data;
}
function html14(sel,value){const el=$14(sel); if(el)el.innerHTML=value;}
function opts14(items,valueKey,labelKey){
  return (items||[]).map(x=>`<option value="${esc14(x[valueKey])}">${esc14(x[labelKey])}</option>`).join('');
}
async function loadBootstrap14(){
  try{
    P14.bootstrap=await api14('/api/agent/bootstrap');
    if(!P14.bootstrap.runs||!P14.bootstrap.runs.length){
      try{const h=await api14('/api/agent/history'); P14.bootstrap.runs=h.runs||[];}catch(e){}
    }
    renderResources14();
  }catch(e){toast14('工作区加载失败：'+e.message,true);}
}
function renderResources14(){
  const b=P14.bootstrap||{};
  const datasets=b.datasets||[];
  const models=b.models||[];
  const runs=(b.runs||[]);
  const preds=b.predictions||[];
  const dsOpts='<option value="">选择数据集…</option>'+opts14(datasets,'alias','alias');
  ['#p14DataDataset','#p14PredDataset','#p14ClaimDataset','#p14ReviewDataset','#p14RunDataset'].forEach(sel=>{const el=$14(sel); if(el)el.innerHTML=dsOpts;});
  const modelOpts='<option value="">选择模型…</option>'+opts14(models,'alias','alias');
  ['#p14RunModels','#p14RunModel'].forEach(sel=>{const el=$14(sel); if(el)el.innerHTML=modelOpts;});
  const predOpts='<option value="">选择已导入预测…</option>'+opts14(preds,'alias','alias');
  const pe=$14('#p14PredAlias'); if(pe)pe.innerHTML=predOpts;
  const pr=$14('#p14RunPrediction'); if(pr)pr.innerHTML='<option value="">不选</option>'+opts14(preds,'alias','alias');
  const runOpts=(runs||[]).map(x=>`<option value="${esc14(x.id||x.run_id)}">${esc14((x.model||x.task||x.id)+' · '+(x.status||''))}</option>`).join('');
  ['#p14DiagRuns'].forEach(sel=>{const el=$14(sel); if(el)el.innerHTML=runOpts;});
  const ws=(b.workspace||{}); 
  const wsBox=$14('#p14WorkspaceBox');
  if(wsBox) wsBox.innerHTML=`<div class="p14-grid"><div class="p14-box"><h4>工作区</h4><div class="tiny muted">${esc14(ws.root||'')}</div><div>数据集 ${datasets.length} · 模型 ${models.length} · 预测 ${preds.length}</div></div><div class="p14-box"><h4>版本</h4><div>${esc14(b.version||'')}</div><div class="tiny muted">导入后即可直接运行，无需填写内部实验目录</div></div></div>`;
  fillMoreSelects14();
}
function ensureSections14(){
  const add=(pageId,id,html)=>{const page=document.querySelector(pageId); if(page&&!document.getElementById(id)){const sec=document.createElement('section'); sec.className='card p14-card'; sec.id=id; sec.innerHTML=html; page.appendChild(sec);}};
  add('#page-home','p14HomeCard',`<h3>三个核心工作台 · 直接导入与执行</h3><div id="p14WorkspaceBox" class="notice">加载中…</div><div class="p14-inline" style="margin-top:10px"><button class="p14-btn primary" onclick="openProductMode('model_diagnosis')">模型诊断</button><button class="p14-btn" onclick="openProductMode('data_diagnosis')">数据治理</button><button class="p14-btn" onclick="openProductMode('reliability')">可靠性评测</button><button class="p14-btn" onclick="loadBootstrap14()">刷新工作区</button></div>`);
  add('#page-datasets','p14DatasetCard',`
    <h3>导入数据 · 数据治理</h3>
    <div class="p14-grid">
      <div class="p14-box"><h4>1. 上传数据集</h4><div class="p14-inline"><div><label>别名</label><input id="p14DsAlias" class="p14-input" placeholder="my_data"></div><div><label>文件 .jsonl/.json/.csv</label><input id="p14DsFile" type="file" accept=".jsonl,.json,.csv"></div><button class="p14-btn primary" onclick="uploadDataset14()">导入</button></div><div id="p14DsStatus" class="p14-msg"></div></div>
      <div class="p14-box"><h4>2. 选择并体检</h4><div class="p14-inline"><div><label>数据集</label><select id="p14DataDataset" class="p14-select"></select></div><div><label>可选训练集（污染审计）</label><select id="p14DataTrain" class="p14-select"><option value="">不提供</option></select></div><button class="p14-btn primary" onclick="runDataDiag14()">开始体检</button></div><div id="p14DataStatus" class="p14-msg"></div></div>
    </div>
    <div id="p14DataResult" class="notice" style="margin-top:10px">还没有体检结果。</div>
    <div class="p14-grid" style="margin-top:10px"><div class="p14-box"><h4>版本比较</h4><div class="p14-inline"><div><label>版本 A</label><select id="p14VerA" class="p14-select"></select></div><div><label>版本 B</label><select id="p14VerB" class="p14-select"></select></div><button class="p14-btn" onclick="compareVersions14()">比较</button></div><div id="p14VerResult" class="p14-msg"></div></div>
    <div class="p14-box"><h4>复核队列</h4><div class="p14-inline"><div><label>数据集 ID</label><input id="p14ReviewDataset" class="p14-input" placeholder="体检时的 dataset_id"></div><button class="p14-btn" onclick="loadReviews14()">加载</button><button class="p14-btn" onclick="exportReviews14()">导出</button></div><div id="p14ReviewStatus" class="p14-msg"></div></div></div>
    <div id="p14ReviewBox" class="p14-scroll" style="margin-top:10px"></div>`);
  add('#page-models','p14ModelCard',`
    <h3>导入自己的模型</h3><div class="p14-grid"><div class="p14-box"><h4>本地模型目录</h4><div class="p14-inline"><div><label>别名</label><input id="p14ModelAlias" class="p14-input" placeholder="my_nli"></div><div><label>模型目录（含 config.json）</label><input id="p14ModelPath" class="p14-input" placeholder="C:\\models\\my-nli"></div><div><label>任务</label><select id="p14ModelTask" class="p14-select"><option value="text_classification">文本分类</option><option value="nli">NLI 三态</option><option value="span_eval">Span</option></select></div><button class="p14-btn primary" onclick="importModel14()">登记</button></div><div id="p14ModelStatus" class="p14-msg"></div></div>
    <div class="p14-box"><h4>外部预测文件</h4><div class="p14-inline"><div><label>别名</label><input id="p14PredAliasName" class="p14-input" placeholder="my_model_preds"></div><div><label>关联数据集</label><select id="p14PredDataset" class="p14-select"></select></div><div><label>predictions .jsonl</label><input id="p14PredFile" type="file" accept=".jsonl,.json"></div><button class="p14-btn primary" onclick="uploadPredictions14()">导入</button></div><div id="p14PredStatus" class="p14-msg"></div></div></div>
    <div class="p14-box" style="margin-top:10px"><h4>直接运行实际评测</h4><div class="p14-inline"><div><label>数据集</label><select id="p14RunDataset" class="p14-select"></select></div><div><label>模型</label><select id="p14RunModel" class="p14-select"></select></div><div><label>已导入预测（可选）</label><select id="p14RunPrediction" class="p14-select"><option value="">不选</option></select></div><button class="p14-btn primary" onclick="runWorkbench14()">执行评测</button></div><div id="p14RunStatus" class="p14-msg"></div></div>`);
  add('#page-results','p14DiagCard',`
    <h3>模型诊断 · 逐样本审阅</h3><div class="p14-inline"><div><label>运行记录（可多选）</label><select id="p14DiagRuns" class="p14-select" multiple></select></div><div><label>高置信阈值</label><input id="p14DiagConf" class="p14-input" value="0.9" style="max-width:90px"></div><button class="p14-btn primary" onclick="runModelDiag14()">开始诊断</button></div><div id="p14DiagStatus" class="p14-msg"></div><div id="p14DiagResult" style="margin-top:10px"></div>`);
  add('#page-compare','p14ClaimCard',`
    <h3>可靠性评测 · 声明级核验</h3><div class="p14-tabs"><span class="p14-tab active" onclick="p14ClaimTab('single',this)">单条核验</span><span class="p14-tab" onclick="p14ClaimTab('batch',this)">批量评测</span><span class="p14-tab" onclick="p14ClaimTab('answer',this)">回答级</span></div>
    <div id="p14ClaimSingle"><div class="p14-grid"><div class="p14-box"><h4>输入</h4><label>答案 / 原文</label><textarea id="p14ClaimAnswer" class="p14-input" rows="5" placeholder="粘贴答案或原文；系统会抽取 claim 并保留字符偏移"></textarea><label>证据（可多段，用空行分隔）</label><textarea id="p14ClaimEvidence" class="p14-input" rows="5" placeholder="粘贴证据段落"></textarea><button class="p14-btn primary" style="margin-top:6px" onclick="runClaimCheck14()">核验</button></div><div class="p14-box"><h4>结果</h4><div id="p14ClaimResult" class="p14-msg">等待核验。</div></div></div></div>
    <div id="p14ClaimBatch" style="display:none"><div class="p14-inline"><div><label>数据集</label><select id="p14ClaimDataset" class="p14-select"></select></div><button class="p14-btn primary" onclick="runClaimBatch14()">批量评测</button></div><div id="p14ClaimBatchResult" class="notice" style="margin-top:10px">还没有结果。</div></div>
    <div id="p14ClaimAnswerLevel" style="display:none"><div class="p14-inline"><div><label>分类运行记录（历史）</label><select id="p14AnswerRuns" class="p14-select"></select></div><button class="p14-btn" onclick="runAnswerLevel14()">查看回答级</button></div><div id="p14AnswerResult" class="notice" style="margin-top:10px">回答级指标只代表分类/幻觉检测，不等于 claim 核验。</div></div>`);
  add('#page-errors','p14ErrorCard',`<h3>复核与问题定位</h3><div class="p14-inline"><div><label>数据集 ID</label><input id="p14ErrDataset" class="p14-input" placeholder="体检时的 dataset_id"></div><button class="p14-btn" onclick="loadReviews14('#p14ErrDataset','#p14ErrBox')">加载复核队列</button></div><div id="p14ErrBox" class="p14-scroll" style="margin-top:10px"></div>`);
}
function fillMoreSelects14(){
  const b=P14.bootstrap||{};
  const dsOpts='<option value="">选择数据集…</option>'+opts14(b.datasets||[],'alias','alias');
  ['#p14DataTrain','#p14VerA','#p14VerB','#p14ClaimDataset','#p14AnswerRuns','#p14ErrDataset'].forEach(sel=>{const el=$14(sel); if(el&&el.tagName==='SELECT')el.innerHTML=dsOpts;});
}
async function uploadDataset14(){
  const f=$14('#p14DsFile').files[0]; if(!f){toast14('请选择数据文件',true);return;}
  let alias=$14('#p14DsAlias').value.trim()||f.name.replace(/\.[^.]+$/,'');
  const q=new URLSearchParams({alias:alias,filename:f.name});
  try{toast14('导入中…'); const r=await api14('/api/agent/imports/dataset?'+q,{method:'POST',body:f,headers:{'Content-Type':'application/octet-stream'}}); $14('#p14DsStatus').textContent='已导入 '+r.dataset.alias+' · '+r.dataset.n_rows+' 行 · SHA '+r.dataset.sha256.slice(0,10); await loadBootstrap14();}
  catch(e){$14('#p14DsStatus').textContent='导入失败：'+e.message;}
}
async function importModel14(){
  const alias=$14('#p14ModelAlias').value.trim(), path=$14('#p14ModelPath').value.trim();
  if(!alias||!path){toast14('请填写别名和模型目录',true);return;}
  try{const r=await api14('/api/agent/imports/model',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({alias,path,task:$14('#p14ModelTask').value})}); $14('#p14ModelStatus').textContent='已登记 '+r.model.alias+' · '+(r.model.kind||r.model.family); await loadBootstrap14();}
  catch(e){$14('#p14ModelStatus').textContent='登记失败：'+e.message;}
}
async function uploadPredictions14(){
  const f=$14('#p14PredFile').files[0]; const alias=$14('#p14PredAliasName').value.trim()||f?.name?.replace(/\.[^.]+$/,'');
  const dataset=$14('#p14PredDataset').value;
  if(!f||!dataset){toast14('请选择数据集和预测文件',true);return;}
  const q=new URLSearchParams({alias:alias,dataset:dataset,filename:f.name});
  try{const r=await api14('/api/agent/imports/predictions?'+q,{method:'POST',body:f,headers:{'Content-Type':'application/octet-stream'}}); $14('#p14PredStatus').textContent='已导入预测 '+r.prediction.alias+' · 覆盖 '+pct14(r.prediction.coverage); await loadBootstrap14();}
  catch(e){$14('#p14PredStatus').textContent='导入失败：'+e.message;}
}
async function runWorkbench14(){
  const dataset=$14('#p14RunDataset').value, model=$14('#p14RunModel').value, pred=$14('#p14RunPrediction').value;
  if(!dataset||(!model&&!pred)){toast14('请选择数据集和模型或已导入预测',true);return;}
  $14('#p14RunStatus').textContent='执行中…';
  try{const body={dataset:dataset}; if(pred){body.prediction_alias=pred;}else{body.model_alias=model;}
    const r=await api14('/api/agent/workbench/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const rec=(r.result&&r.result.record)||{}; $14('#p14RunStatus').textContent='完成：'+(r.result?.run_dir||'')+' · '+(rec.metrics?JSON.stringify(rec.metrics):''); await loadBootstrap14();
  }catch(e){$14('#p14RunStatus').textContent='执行失败：'+e.message;}
}
async function runModelDiag14(){
  const sel=$14('#p14DiagRuns'); const runs=Array.from(sel.selectedOptions||[]).map(x=>x.value);
  if(!runs.length){toast14('请至少选择一个运行记录',true);return;}
  const box=$14('#p14DiagResult'); box.innerHTML='诊断中…';
  try{const r=await api14('/api/agent/model-diagnostics',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({run_ids:runs,sample_limit:2000,high_conf_threshold:parseFloat($14('#p14DiagConf').value||'0.9')})}); P14.runReport=r.report; renderModelDiag14(r.report);}
  catch(e){box.innerHTML='<div class="p14-msg p14-bad">诊断失败：'+esc14(e.message)+'</div>';}
}
function renderModelDiag14(d){
  let h='<div class="p14-grid">';
  for(const m of d.models||[])h+=`<div class="p14-box"><h4>${esc14(m.model)}</h4><div>acc ${pct14(m.overall&&m.overall.accuracy)} · n=${esc14(m.n_rows)}</div><div class="tiny muted">${esc14(m.run_id)}</div></div>`;
  h+='</div>';
  const c=d.comparability||{};
  h+=`<div class="p14-box" style="margin-top:8px"><b>比较协议：</b><span class="${c.status==='COMPARABLE'?'p14-ok':(c.status==='NOT_COMPARABLE'?'p14-bad':'p14-warn')}">${esc14(c.status)}</span>`+(c.reasons&&c.reasons.length?` · ${esc14(c.reasons.join(', '))}`:'')+(c.warnings&&c.warnings.length?` · 提醒：${esc14(c.warnings.join(', '))}`:'')+'</div>';
  if(d.paired){
    h+=`<div class="p14-box" style="margin-top:8px"><b>配对：</b>${esc14(d.paired.model_a)} vs ${esc14(d.paired.model_b)} · n=${esc14(d.paired.n)} · Δ ${esc14(d.paired.delta_pp)}pp · 净修复 ${esc14(d.paired.net_repair)} · 净退化 ${esc14(d.paired.net_degrade)} · McNemar p=${esc14(d.paired.mcnemar&&d.paired.mcnemar.p)}</div>`;
  }
  h+=`<div class="p14-box" style="margin-top:8px"><b>高置信错误</b> ${esc14(d.confidence_source)}<div class="p14-scroll" style="margin-top:6px"><table class="p14-table"><thead><tr><th>model</th><th>id</th><th>gold→pred</th><th>conf</th><th>claim</th></tr></thead><tbody>${(d.high_confidence_errors||[]).slice(0,50).map(x=>`<tr onclick="showSample14('${esc14(x.sample_id||x.id)}')"><td>${esc14(x.model)}</td><td>${esc14(x.id)}</td><td>${esc14(x.gold)}→${esc14(x.prediction)}</td><td>${esc14(x.confidence)}</td><td>${esc14(x.claim)}</td></tr>`).join('')}</tbody></table></div></div>`;
  h+=`<div class="p14-box" style="margin-top:8px"><b>薄弱切片</b><div class="p14-scroll" style="margin-top:6px"><table class="p14-table"><thead><tr><th>slice</th><th>n</th><th>errors</th><th>rate</th></tr></thead><tbody>${(d.weak_slices||[]).slice(0,20).map(x=>`<tr><td>${esc14(x.slice)}</td><td>${esc14(x.n)}</td><td>${esc14(x.errors)}</td><td>${pct14(x.error_rate)}</td></tr>`).join('')}</tbody></table></div></div>`;
  h+=`<div class="p14-box" style="margin-top:8px"><b>建议</b><ul>${(d.recommendations||[]).map(x=>`<li>${esc14(x.text||x)}</li>`).join('')}</ul></div>`;
  h+=`<div class="p14-box" style="margin-top:8px"><b>逐样本（${esc14(d.sample_total)} 条${d.sample_truncated?'，已截断':''}）</b><div class="p14-inline" style="margin-top:6px"><input id="p14SampleSearch" class="p14-input" placeholder="搜索 id/claim" oninput="filterSamples14()"><label><input type="checkbox" id="p14SampleErrors" onchange="filterSamples14()"> 只看错误</label></div><div id="p14SampleTable" class="p14-scroll" style="margin-top:6px"></div><div id="p14SampleDetail"></div></div>`;
  html14('#p14DiagResult',h); renderSampleTable14(d.samples||[]);
}
function renderSampleTable14(samples){
  const q=($14('#p14SampleSearch')?.value||'').toLowerCase(); const only=$14('#p14SampleErrors')?.checked;
  const rows=(samples||[]).filter(x=>{
    if(only){const vals=Object.keys(x).filter(k=>k!=='id'&&x[k]&&typeof x[k]==='object'); if(vals.length&&vals.every(k=>x[k].correct!==false))return false;}
    return !q||(String(x.id)+' '+String(x.claim||'')).toLowerCase().includes(q);
  }).slice(0,300);
  const models=(P14.runReport&&P14.runReport.models||[]).map(x=>x.model);
  const head='<tr><th>id</th><th>gold</th>'+models.map(m=>'<th>'+esc14(m)+'</th>').join('')+'<th>claim</th></tr>';
  const body=rows.map(x=>`<tr onclick="showSample14('${esc14(x.id)}')"><td>${esc14(x.id)}</td><td>${esc14(x.gold)}</td>${models.map(m=>{const v=x[m]||{};return `<td class="${v.correct===false?'p14-bad':'p14-ok'}">${esc14(v.prediction)} ${v.confidence==null?'':'('+esc14(v.confidence)+')'}</td>`}).join('')}<td>${esc14((x.claim||'').slice(0,80))}</td></tr>`).join('');
  html14('#p14SampleTable','<table class="p14-table"><thead>'+head+'</thead><tbody>'+body+'</tbody></table>');
}
function filterSamples14(){if(P14.runReport)renderSampleTable14(P14.runReport.samples||[]);}
function showSample14(id){
  const s=(P14.runReport&&P14.runReport.samples||[]).find(x=>String(x.id)===String(id)); if(!s)return;
  html14('#p14SampleDetail','<div class="p14-detail">'+esc14(JSON.stringify(s,null,2))+'</div>');
}
async function runDataDiag14(){
  const ds=$14('#p14DataDataset').value; if(!ds){toast14('请选择数据集',true);return;}
  $14('#p14DataResult').textContent='体检中…';
  try{const r=await api14('/api/agent/data-diagnostics',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({dataset:ds,dataset_id:ds,train_path:$14('#p14DataTrain').value||null})}); P14.dataReport=r.report; renderDataDiag14(r.report); await loadVersions14(); const rd=$14('#p14ReviewDataset'); if(rd)rd.value=ds; await loadReviews14('#p14ReviewDataset','#p14ReviewBox');}
  catch(e){$14('#p14DataResult').textContent='体检失败：'+e.message;}
}
function renderDataDiag14(d){
  const a=d.audit||{}; const rq=d.review_queue||{};
  let h=`<div class="p14-grid"><div class="p14-box"><h4>行数</h4><b>${esc14(d.n_rows)}</b></div><div class="p14-box"><h4>问题</h4><b class="${rq.n?'p14-bad':'p14-ok'}">${esc14(rq.n||0)}</b></div><div class="p14-box"><h4>重复 ID</h4><b>${esc14(a.duplicate_id_count||0)}</b></div><div class="p14-box"><h4>近重复</h4><b>${esc14(a.near_duplicate_groups||0)}</b></div></div>`;
  h+=`<div class="p14-box" style="margin-top:8px"><b>字段映射</b><div class="tiny">${esc14(JSON.stringify(d.field_map||{}))}</div></div>`;
  h+=`<div class="p14-box" style="margin-top:8px"><b>问题清单</b><div class="p14-scroll" style="margin-top:6px"><table class="p14-table"><thead><tr><th>问题</th><th>严重度</th><th>行数</th><th>row_ids</th><th>建议</th></tr></thead><tbody>${(rq.items||[]).slice(0,200).map(x=>`<tr><td>${esc14(x.issue_code)}</td><td>${esc14(x.severity)}</td><td>${esc14((x.row_ids||[]).length)}</td><td>${esc14((x.row_ids||[]).slice(0,8).join(', '))}</td><td>${esc14(x.suggested_action)}</td></tr>`).join('')}</tbody></table></div></div>`;
  h+=`<details class="p14-raw"><summary>原始数据诊断 JSON</summary><pre>${esc14(JSON.stringify({audit:d.audit,field_map:d.field_map,near_duplicate_meta:a.near_duplicate_meta},null,2))}</pre></details>`;
  $14('#p14DataResult').innerHTML=h;
}
async function loadVersions14(){
  try{const r=await api14('/api/agent/data-versions');const vs=r.versions||[];const o=vs.map(v=>`<option value="${esc14(v.manifest&&v.manifest.dataset||'')}">${esc14(v.dataset_key+' / '+v.version_id)}</option>`).join('');['#p14VerA','#p14VerB'].forEach(s=>{const el=$14(s);if(el)el.innerHTML=o;});}catch(e){}
}
async function compareVersions14(){
  const a=$14('#p14VerA').value,b=$14('#p14VerB').value; if(!a||!b){toast14('请选择两个版本',true);return;}
  try{const r=await api14('/api/agent/data-versions?'+new URLSearchParams({compare_a:a,compare_b:b}));const d=r.compare||{};$14('#p14VerResult').textContent=`新增 ${d.added?.count||0} · 删除 ${d.removed?.count||0} · 变更 ${d.changed?.count||0}`;}catch(e){$14('#p14VerResult').textContent='比较失败：'+e.message;}
}
async function loadReviews14(inputSel,boxSel){
  const ds=$(inputSel||'#p14ReviewDataset')?.value||''; const box=$(boxSel||'#p14ReviewBox'); if(!box)return;
  try{const r=await api14('/api/agent/review?'+new URLSearchParams({dataset_id:ds}));const items=r.items||[];P14.review=items;
    box.innerHTML=items.length?`<table class="p14-table"><thead><tr><th>问题</th><th>row_ids</th><th>状态</th><th>操作</th></tr></thead><tbody>${items.slice(0,200).map(x=>`<tr><td>${esc14(x.issue_code)}<div class="tiny muted">${esc14((x.suggested_action||''))}</div></td><td>${esc14((x.row_ids||[]).slice(0,8).join(', '))}</td><td>${esc14(x.status||'open')}</td><td><button class="p14-btn" onclick="decideReview14('${esc14(x.review_id)}','confirmed')">确认</button><button class="p14-btn" onclick="decideReview14('${esc14(x.review_id)}','ignored')">忽略</button><button class="p14-btn" onclick="decideReview14('${esc14(x.review_id)}','needs_fix')">需修复</button></td></tr>`).join('')}</tbody></table>`:'<div class="muted">没有复核项；先运行数据体检。</div>';
  }catch(e){box.innerHTML='<div class="p14-bad">加载失败：'+esc14(e.message)+'</div>';}
}
async function decideReview14(id,status){
  const note=prompt('备注（可空）','')||'';
  try{await api14('/api/agent/review/decision',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({review_id:id,status,note})});toast14('已记录复核决定');await loadReviews14('#p14ReviewDataset','#p14ReviewBox');}
  catch(e){toast14('复核失败：'+e.message,true);}
}
async function exportReviews14(){
  const ds=$14('#p14ReviewDataset').value;
  try{const r=await api14('/api/agent/review/export',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({dataset_id:ds})});toast14('已导出 '+r.export.path);}catch(e){toast14('导出失败：'+e.message,true);}
}
function p14ClaimTab(name,el){
  document.querySelectorAll('#p14ClaimCard .p14-tab').forEach(x=>x.classList.remove('active')); if(el)el.classList.add('active');
  $14('#p14ClaimSingle').style.display=name==='single'?'block':'none';$14('#p14ClaimBatch').style.display=name==='batch'?'block':'none';$14('#p14ClaimAnswerLevel').style.display=name==='answer'?'block':'none';
  if(name==='answer'){const b=P14.bootstrap||{};const o=(b.runs||[]).map(x=>`<option value="${esc14(x.run_dir)}">${esc14(x.id)}</option>`).join('');const el2=$14('#p14AnswerRuns');if(el2)el2.innerHTML=o;}
}
async function runClaimCheck14(){
  const answer=$14('#p14ClaimAnswer').value, evidence=$14('#p14ClaimEvidence').value;
  if(!answer.trim()){toast14('请输入答案或原文',true);return;}
  $14('#p14ClaimResult').textContent='核验中…';
  try{const r=await api14('/api/agent/claim-check',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({answer:answer,evidence:evidence})});P14.claim=r.report;renderClaim14(r.report);}
  catch(e){$14('#p14ClaimResult').textContent='核验失败：'+e.message;}
}
function highlight14(text,spans,cls){
  text=String(text||''); spans=(spans||[]).slice().sort((a,b)=>a.start-b.start);let out='',pos=0;
  for(const s of spans){const a=Math.max(pos,Number(s.start)||0),b=Math.max(a,Number(s.end)||0);if(a>pos)out+=esc14(text.slice(pos,a));if(b>a)out+=`<span class="${cls||'p14-doubt'}">${esc14(text.slice(a,b))}</span>`;pos=Math.max(pos,b);}
  return out+esc14(text.slice(pos));
}
function renderClaim14(r){
  let h='<div class="p14-box"><h4>总体：'+esc14(r.verdict)+' · '+esc14(r.method)+'</h4><div class="tiny">claims='+esc14(r.n_claims)+' · '+esc14(JSON.stringify(r.counts))+'</div></div>';
  for(const c of (r.claims||[])){h+=`<div class="p14-box" style="margin-top:8px"><div><b>claim：</b>${esc14(c.claim)}</div><div><b>判定：</b><span class="${c.verdict==='refutes'?'p14-bad':(c.verdict==='supports'?'p14-ok':'p14-warn')}">${esc14(c.verdict)}</span> · <span class="yj-level">${esc14(c.actual_method||c.method)}</span> · ${esc14(c.score_type||'')} ${c.confidence==null?'':'· 原生分 '+esc14(c.confidence)}</div><div><b>限定：</b>${esc14(JSON.stringify(c.qualifiers&&c.qualifiers.types||{}))}</div><div><b>依据：</b>${esc14(JSON.stringify(c.judgement_basis||{}))}</div><div><b>疑点：</b>${(c.doubt_spans||[]).length?(c.doubt_spans||[]).map(s=>`<span class="p14-doubt">${esc14(s.text)}</span> <span class="tiny">${esc14(s.reason)}</span>`).join(' '):'无'}</div><div class="tiny muted">证据：${esc14((c.evidence_ids||[]).join(', '))}</div></div>`;}
  h+='<details class="p14-raw"><summary>原始 JSON</summary><pre>'+esc14(JSON.stringify(r,null,2))+'</pre></details>';
  $14('#p14ClaimResult').innerHTML=h;
}
async function runClaimBatch14(){
  const ds=$14('#p14ClaimDataset').value; if(!ds){toast14('请选择数据集',true);return;}
  $14('#p14ClaimBatchResult').textContent='批量评测中…';
  try{const r=await api14('/api/agent/claim-eval',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({dataset:ds})});const d=r.report;$14('#p14ClaimBatchResult').innerHTML=`<div class="p14-box"><b>行数</b> ${esc14(d.n_rows)} · <b>判定分布</b> ${esc14(JSON.stringify(d.counts))} · <b>offset 完整性</b> ${esc14(d.offset_integrity)}</div><div class="p14-scroll" style="margin-top:8px"><table class="p14-table"><thead><tr><th>id</th><th>verdict</th><th>claims</th><th>说明</th></tr></thead><tbody>${(d.rows||[]).slice(0,100).map(x=>`<tr><td>${esc14(x.id)}</td><td>${esc14(x.verdict)}</td><td>${esc14(x.n_claims)}</td><td>${esc14((x.limitations||[])[0]||'')}</td></tr>`).join('')}</tbody></table></div><details class="p14-raw"><summary>原始 JSON</summary><pre>${esc14(JSON.stringify({counts:d.counts,error_taxonomy:d.error_taxonomy},null,2))}</pre></details>`;}
  catch(e){$14('#p14ClaimBatchResult').textContent='批量评测失败：'+e.message;}
}
async function runAnswerLevel14(){
  const run=$14('#p14AnswerRuns').value; if(!run){toast14('请选择运行记录',true);return;}
  try{const r=await api14('/api/agent/reliability',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({run_dir:run})});const d=r.report;$14('#p14AnswerResult').innerHTML=`<div class="p14-box"><b>answer_level</b>：${esc14(d.answer_level&&d.answer_level.status)} · acc ${pct14(d.answer_level&&d.answer_level.metrics&&d.answer_level.metrics.accuracy)}</div><div class="p14-box" style="margin-top:8px"><b>claim_level</b>：${esc14(d.claim_level&&d.claim_level.status)}（回答级分类不等于声明级核验）</div>`;}catch(e){$14('#p14AnswerResult').textContent='失败：'+e.message;}
}
const _p14origShowPage=window.showPage;
window.showPage=function(name){if(_p14origShowPage)_p14origShowPage(name);if(name==='datasets')loadVersions14();if(name==='results')loadBootstrap14();};
['loadBootstrap14','uploadDataset14','importModel14','uploadPredictions14','runWorkbench14','runModelDiag14','runDataDiag14','compareVersions14','loadReviews14','exportReviews14','decideReview14','p14ClaimTab','runClaimCheck14','runClaimBatch14','runAnswerLevel14','filterSamples14','showSample14'].forEach(function(n){window[n]=eval(n);});
document.addEventListener('DOMContentLoaded',function(){ensureSections14();loadBootstrap14();});
if(document.readyState!=='loading'){ensureSections14();loadBootstrap14();}
})();
</script>
"""


def inject(html):
    if "</body>" in html:
        return html.replace("</body>", P14_STYLE + P14_HTML + P14_SCRIPT + "</body>")
    return html + P14_STYLE + P14_HTML + P14_SCRIPT
