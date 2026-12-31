# -*- coding: utf-8 -*-
"""P15 Studio UI: unified theme already lives in the base CSS tokens.

This fragment removes the P14 legacy/new duplicate cards, groups the 14 pages
into four primary entries plus "advanced", adds the data-governance scan mode
and keeps a real original-row detail panel.  It deliberately does not create a
second application.
"""
from __future__ import annotations

P15_STYLE = r"""
<style id="p15-style">
.yj-card{background:var(--surface-card,var(--panel));border:1px solid var(--border-subtle,var(--line));border-radius:var(--radius-lg,14px);padding:16px;color:var(--text-primary,var(--fg));box-shadow:var(--shadow);min-width:0;max-width:100%}
.yj-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.yj-kpi{background:var(--surface-raised,var(--panel2));border:1px solid var(--border-subtle,var(--line));border-radius:var(--radius-md,10px);padding:12px}
.yj-kpi b{display:block;font-size:19px;color:var(--text-primary,var(--fg))}.yj-kpi span{font-size:12px;color:var(--text-muted,var(--mut))}
.yj-badge{display:inline-flex;align-items:center;gap:5px;border-radius:999px;padding:3px 9px;font-size:12px;border:1px solid var(--border-subtle,var(--line));color:var(--text-secondary,var(--mut))}
.yj-badge.ok{color:var(--success,var(--ok));border-color:var(--success,var(--ok))}
.yj-badge.warn{color:var(--warning,var(--warn));border-color:var(--warning,var(--warn))}
.yj-badge.bad{color:var(--danger,var(--bad));border-color:var(--danger,var(--bad))}
.yj-badge.real{color:var(--accent-text,var(--acc));border-color:var(--accent,var(--acc))}
.yj-level{display:inline-block;padding:2px 7px;border-radius:5px;font-size:11px;background:var(--surface-raised,var(--panel2));color:var(--text-secondary,var(--mut))}
.yj-section-title{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:10px}
.yj-section-title h3{margin:0;font-size:16px}
.yj-pager{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:8px}
.yj-pager button{padding:5px 10px}
.yj-detail{white-space:pre-wrap;background:var(--surface-page,var(--bg));border:1px solid var(--border-subtle,var(--line));border-radius:8px;padding:10px;font-size:12px;color:var(--text-primary,var(--fg))}
.yj-scan{display:flex;gap:8px;align-items:end;flex-wrap:wrap}
.yj-scan select{max-width:180px}
.yj-advanced{margin-left:auto}
.yj-advanced summary{cursor:pointer;color:var(--text-muted,var(--mut));font-size:12px;padding:6px 8px}
.yj-advanced-body{position:absolute;right:16px;top:46px;background:var(--surface-card,var(--panel));border:1px solid var(--border-strong,var(--line));border-radius:10px;padding:8px;z-index:20;box-shadow:var(--shadow);display:flex;gap:4px;flex-wrap:wrap;max-width:520px}
.pagenav{position:relative}
</style>
"""

P15_SCRIPT = r"""
<script>
(function(){
const P15={status:null,dataReport:null,reviews:null,page:1,pageSize:20};
const $15=s=>document.querySelector(s);
function esc15(s){return String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function num15(x,d){return x==null?'—':(typeof x==='number'?Number(x).toFixed(d==null?4:d):String(x));}
function pct15(x){return x==null?'—':(100*Number(x)).toFixed(2)+'%';}
async function json15(path,opt){
  const r=await fetch(path,opt||{});
  let d={}; try{d=await r.json();}catch(e){d={ok:false,error:'响应不是 JSON'};}
  if(!r.ok||d.ok===false) throw new Error(d.error||d.message||('HTTP '+r.status));
  return d;
}
function fixNav15(){
  const nav=$15('#pagenav'); if(!nav) return;
  const old=Array.from(nav.querySelectorAll('button'));
  const core=[['home','首页'],['results','模型诊断'],['datasets','数据治理'],['compare','可靠性评测']];
  const coreKeys=new Set(core.map(x=>x[0]));
  const advanced=old.filter(b=>!coreKeys.has(b.dataset.page));
  nav.innerHTML = core.map(([p,t])=>`<button data-page="${p}" class="${p==='home'?'active':''}" onclick="showPage('${p}')">${t}</button>`).join('') +
    '<details class="yj-advanced"><summary>高级功能</summary><div class="yj-advanced-body">' +
    advanced.map(b=>b.outerHTML).join('') + '</div></details>';
}
function removeLegacy15(){
  ['#page-datasets','#page-models','#page-results','#page-compare','#page-errors'].forEach(sel=>{
    const page=$15(sel); if(!page) return;
    Array.from(page.children).forEach(ch=>{
      if(ch.classList && ch.classList.contains('card') && !ch.id) ch.remove();
    });
  });
  const hc=$15('#p14HomeCard'); if(hc) hc.remove();
}
function addCards15(){
  const datasets=$15('#page-datasets');
  if(datasets && !$15('#p15DataIntro')){
    const note=document.createElement('div'); note.className='p14-msg'; note.id='p15DataIntro';
    note.innerHTML='<span class="yj-badge">只读原始数据</span> 数据治理：扫描概览 → 复核队列 → 原始样本详情；问题按队列分页，不静默截断。';
    datasets.insertBefore(note,datasets.firstChild);
  }
  const compare=$15('#page-compare');
  if(compare && !$15('#p15YueJianCard')){
    const sec=document.createElement('section'); sec.className='card yj-card'; sec.id='p15YueJianCard';
    sec.innerHTML=`<div class="yj-section-title"><h3>粤鉴AI 专项核验 · 真实模型优先</h3><span id="p15YjBadge" class="yj-badge">未检查</span></div>
      <p class="muted tiny">声明抽取 → 限定分析 → 证据选择 → 三态核验 → 字符疑点定位。选择已登记的真实关系模型后，三态判定由真实模型给出；未选择或模型失败时明确显示规则回退，不伪装成真实模型。</p>
      <div class="yj-scan" style="margin:8px 0"><div><label>真实关系模型</label><select id="p15YjModel" class="p14-select" onchange="loadYueJianStatus15()"><option value="">不选（只用规则）</option></select></div><div><label>标签顺序（必选）</label><select id="p15YjOrder" class="p14-select"><option value="supports,refutes,insufficient">supports / refutes / insufficient（g25 训练顺序）</option><option value="entailment,neutral,contradiction">entailment / neutral / contradiction</option></select></div><button class="p14-btn primary" onclick="runYueJian15('model')">用真实模型核验</button><button class="p14-btn" onclick="runYueJian15('baseline')">只看规则基线</button><button class="p14-btn" onclick="loadYueJianStatus15()">刷新能力状态</button></div>
      <div id="p15YjStages"></div><div id="p15YjResult" class="p14-msg" style="margin-top:8px">结果会显示实际方法、模型状态和逐阶段方法，不再把规则分当校准置信。</div>`;
    compare.appendChild(sec);
  }
  if(compare && !$15('#p15ReliabilityNote')){
    const note=document.createElement('section'); note.className='card yj-card'; note.id='p15ReliabilityNote';
    note.innerHTML=`<div class="yj-section-title"><h3>可靠性评测边界</h3><span id="p15ClaimMethod" class="yj-badge">方法待检测</span></div><p class="muted tiny">回答级分类准确率不等于声明级核验；规则分只是未校准复核信号；证据不足/待核验会明确显示。近重复与原文定位只用于人工复核。</p>`;
    compare.appendChild(note);
  }
  const errors=$15('#page-errors');
  if(errors && !$15('#p15RowDetail')){
    const sec=document.createElement('section'); sec.className='card yj-card'; sec.id='p15RowDetail';
    sec.innerHTML='<div class="yj-section-title"><h3>原始样本详情</h3><span class="yj-badge">按 row_index / row_key 定位</span></div><div id="p15ErrRowDetailBox" class="yj-detail">在上方复核队列点击“查看原文”。</div>';
    errors.appendChild(sec);
  }
}
async function loadYueJianModels15(){
  const sel=$15('#p15YjModel'); if(!sel) return;
  try{const r=await json15('/api/agent/bootstrap');
    const models=(r.models||[]).filter(m=>(m.kind==='local_hf'||m.family==='local_hf')&&m.path);
    sel.innerHTML='<option value="">不选（只用规则）</option>'+models.map(m=>`<option value="${esc15(m.alias)}">${esc15(m.alias)} · ${esc15((m.labels||[]).join('/')||m.kind||'model')}</option>`).join('');
  }catch(e){/* bootstrap error is surfaced by the main app */}
}
async function loadYueJianStatus15(){
  const box=$15('#p15YjStages'), badge=$15('#p15YjBadge');
  try{
    const alias=$15('#p15YjModel')?.value||''; const order=$15('#p15YjOrder')?.value||'';
    const qs=new URLSearchParams(); if(alias)qs.set('model_alias',alias); if(order)qs.set('label_order',order);
    const r=await json15('/api/agent/yuejian/status'+(qs.toString()?'?'+qs.toString():'')); P15.status=r.status; const st=r.status;
    if(badge){badge.textContent=st.overall_status==='READY'?'真实模型可用':'规则回退';badge.className='yj-badge '+(st.overall_status==='READY'?'ok':'warn');}
    if(box){box.innerHTML='<table class="p14-table"><thead><tr><th>阶段</th><th>状态</th><th>实际方法</th><th>版本</th><th>模型 SHA</th></tr></thead><tbody>'+(Object.keys(st.stages||{}).map(k=>({k,x:st.stages[k]})).map(({k,x})=>`<tr><td>${esc15(x.display_name||stageLabel15(k))}</td><td>${esc15(x.status)}</td><td>${esc15(x.actual_method)}</td><td>${esc15(x.version)}</td><td class="tiny">${esc15((x.model_sha256||'—').slice(0,12))}</td></tr>`).join(''))+'</tbody></table>';}
  }catch(e){if(box)box.innerHTML='<div class="p14-bad">'+esc15(e.message)+'</div>'; if(badge){badge.textContent='状态读取失败';badge.className='yj-badge bad';}}
}
function plain15(v){
  if(v==null)return '';
  if(typeof v==='string'||typeof v==='number'||typeof v==='boolean')return String(v);
  if(Array.isArray(v))return v.map(plain15).filter(Boolean).join(' · ');
  if(typeof v==='object'){
    const keys=['text','label','reason','code','summary','field','message','value','types','qualifiers'];
    const parts=keys.filter(k=>v[k]!=null&&typeof v[k]!=='object').map(k=>k+'='+v[k]);
    return parts.length?parts.join('；'):JSON.stringify(v);
  }
  return String(v);
}
function human15(v){
  if(v==null)return '—';
  if(typeof v==='string'||typeof v==='number'||typeof v==='boolean')return String(v);
  if(Array.isArray(v))return v.map(human15).filter(x=>x&&x!=='—').join('；')||'—';
  if(typeof v==='object')return Object.entries(v).map(([k,x])=>k+'：'+human15(x)).join('；')||'—';
  return String(v);
}
function conflict15(x){
  if(x==null)return '—';
  if(typeof x!=='object')return String(x);
  return [x.field||x.code,x.reason||x.message||x.summary,x.text].filter(Boolean).map(String).join(' · ')||plain15(x);
}
function stageLabel15(k){return ({claim_extractor:'声明抽取',qualifier:'限定分析',evidence_selector:'证据选择',relation_verifier:'三态核验',doubt_localizer:'字符疑点定位'})[k]||k;}
function renderYueJianResult15(r){
  const box=$15('#p15YjResult'); if(!box) return;
  const real=r.model_status==='REAL_MODEL'||r.actual_method==='REAL_NLI_MODEL';
  let h=`<div class="yj-kpis"><div class="yj-kpi"><b>${esc15(r.verdict||'—')}</b><span>三态判定</span></div><div class="yj-kpi"><b>${esc15(r.actual_method||'—')}</b><span>实际方法</span></div><div class="yj-kpi"><b>${esc15(r.model_status||'—')}</b><span>模型状态</span></div><div class="yj-kpi"><b>${esc15(r.score_type||'RAW_MODEL_SCORE_UNCALIBRATED')}</b><span>分数类型</span></div></div>`;
  if(real && r.stages?.relation_verifier?.model?.scores){h+='<div class="p14-box" style="margin-top:8px"><b>真实模型输出（raw，未校准）</b>'+Object.entries(r.stages.relation_verifier.model.scores).map(([k,v])=>`<div class="tiny">${esc15(k)}：${num15(v,4)}</div>`).join('')+'</div>';}
  if(!real){h+='<div class="p14-box" style="margin-top:8px"><b>当前为规则回退</b><div class="tiny muted">'+esc15(plain15(r.fallback_reason)||'没有真实模型可用；规则分不是校准置信。')+'</div></div>';}
  if(r.claim){h+=`<div class="p14-box" style="margin-top:8px"><b>声明原文</b><div class="p14-detail">${esc15(r.claim)}</div></div>`;}
  if(r.evidence){h+=`<div class="p14-box" style="margin-top:8px"><b>证据原文</b><div class="p14-detail">${esc15(plain15(r.evidence))}</div></div>`;}
  if(r.judgement_basis){h+=`<div class="p14-box" style="margin-top:8px"><b>核验依据</b><ul>${(Array.isArray(r.judgement_basis)?r.judgement_basis:[r.judgement_basis]).map(x=>`<li>${esc15(human15(x))}</li>`).join('')}</ul></div>`;}
  if(r.semantics){const s=r.semantics; const conflicts=(s.conflicts||[]).map(conflict15).join(' · ')||'无'; h+=`<div class="p14-box" style="margin-top:8px"><b>语义对照：</b>${esc15(s.relation||s.verdict||'—')} <span class="tiny muted">冲突：${esc15(conflicts)}</span></div>`;}
  if((r.doubt_spans||[]).length){h+='<div class="p14-box" style="margin-top:8px"><b>字符级疑点：</b>'+r.doubt_spans.map(x=>`<span class="yj-level">${esc15(plain15(x.text||x.span||x))}</span>`).join(' ')+'</div>';}
  const stageOrder=['claim_extractor','qualifier','evidence_selector','relation_verifier','doubt_localizer'];
  h+='<div class="p14-box" style="margin-top:8px"><b>逐阶段实际方法</b><div class="p14-scroll"><table class="p14-table"><thead><tr><th>阶段</th><th>状态</th><th>实际方法</th><th>模型状态</th></tr></thead><tbody>'+stageOrder.map(k=>{const x=(r.stages||{})[k]||{};return `<tr><td>${esc15(x.display_name||stageLabel15(k))}</td><td>${esc15(x.status||'NOT_RUN')}</td><td>${esc15(x.actual_method||'—')}</td><td>${esc15(x.model_status||'—')}</td></tr>`;}).join('')+'</tbody></table></div></div>';
  h+='<details class="p14-raw"><summary>高级详情（原始 JSON）</summary><pre>'+esc15(JSON.stringify(r,null,2))+'</pre></details>';
  box.innerHTML=h;
}
async function runYueJian15(mode){
  const answer=($15('#p14ClaimAnswer')?.value||'').trim();
  const evidence=($15('#p14ClaimEvidence')?.value||'').trim();
  const box=$15('#p15YjResult');
  if(!answer){if(box)box.textContent='请先在上方「单条核验」填写答案/原文。';return;}
  const alias=$15('#p15YjModel')?.value||'';
  const order=($15('#p15YjOrder')?.value||'').split(',').map(x=>x.trim()).filter(Boolean);
  if(box)box.textContent='核验中…（真实模型首次加载可能需要数秒）';
  try{const r=await json15('/api/agent/yuejian/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({claim:answer,evidence:evidence,use_model:mode!=='baseline',model_alias:alias,label_order:order})});P15.yj=r.report;renderYueJianResult15(r.report);}
  catch(e){if(box)box.innerHTML='<div class="p14-bad">核验失败：'+esc15(e.message)+'</div>';}
}
function renderP15DataReport(d){
  const rq=d.review_queue||{}; const scan=(d.audit||{}).scan||{};
  const issue=Object.entries(rq.issue_stats||{}).map(([k,v])=>`${esc15(k)} ${v}`).join(' · ')||'无';
  const st=rq.status_stats||{};
  let h=`<div class="yj-kpis"><div class="yj-kpi"><b>${esc15(d.n_rows)}</b><span>总行数</span></div><div class="yj-kpi"><b class="${rq.total?'p14-bad':'p14-ok'}">${esc15(rq.total||0)}</b><span>问题总数（完整统计）</span></div><div class="yj-kpi"><b>${esc15(scan.mode||'quick')}</b><span>扫描模式</span></div><div class="yj-kpi"><b>${pct15(scan.coverage)}</b><span>实际扫描覆盖</span></div><div class="yj-kpi"><b>${esc15(scan.near_duplicate_groups||scan.candidate_pairs_compared||0)}</b><span>近重复候选</span></div><div class="yj-kpi"><b>${esc15(scan.uncovered_rows||0)}</b><span>未覆盖行</span></div></div>`;
  h+=`<div class="p14-box" style="margin-top:10px"><b>问题分布：</b>${issue}<div class="tiny muted">候选 ${esc15(st.open||0)} · 已确认 ${esc15(st.confirmed||0)} · 待修复 ${esc15(st.needs_fix||0)} · 已忽略 ${esc15(st.ignored||0)}</div><div class="tiny muted">${scan.uncovered_reason?'未覆盖原因：'+esc15(scan.uncovered_reason):'扫描覆盖完整或已在下方说明抽样。'} · 抽样 ${esc15(scan.sampled_rows||0)} / 可评 ${esc15(scan.eligible_rows||0)} · 跳过短行 ${esc15(scan.excluded_short_rows||0)}</div></div>`;
  h+=`<div class="p14-box" style="margin-top:10px"><b>说明</b><div class="tiny muted">问题明细统一在下方复核队列中分页展示；这里只显示概览，避免重复列表。源文件只读，不修改原始数据。</div></div>`;
  h+=`<details class="p14-raw"><summary>扫描元数据 / 原始 JSON</summary><pre>${esc15(JSON.stringify({scan:scan,field_map:d.field_map||{}},null,2))}</pre></details>`;
  const box=$15('#p14DataResult'); if(box) box.innerHTML=h;
}
async function runDataDiag15(){
  const ds=$15('#p14DataDataset')?.value; if(!ds){alert('请选择数据集');return;}
  const scan=$15('#p15ScanMode')?.value||'quick';
  const st=$15('#p15ScanStatus'); if(st)st.textContent='体检中…';
  try{const r=await json15('/api/agent/data-diagnostics',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({dataset:ds,dataset_id:ds,scan_mode:scan})}); P15.dataReport=r.report; renderP15DataReport(r.report); const rd=$15('#p14ReviewDataset'); if(rd)rd.value=ds; if(st)st.textContent='体检完成：'+scan+' 模式，问题总数 '+(r.report.review_queue?.total||0); await loadReviews15(ds,1);}
  catch(e){if(st)st.textContent='体检失败：'+e.message;}
}
function reviewStatusLabel15(x){return ({open:'候选',confirmed:'人工已确认',needs_fix:'待修复',ignored:'已忽略'})[x]||x||'候选';}
async function loadReviews15(ds,page,boxSel){
  ds=ds||$15('#p14ReviewDataset')?.value||$15('#p14ErrDataset')?.value||''; page=page||1;
  const issue=$15('#p15ReviewIssueFilter')?.value||''; const status=$15('#p15ReviewStatusFilter')?.value||''; const keyword=$15('#p15ReviewKeyword')?.value||'';
  const params={dataset_id:ds,page:String(page),page_size:String(P15.pageSize)};
  if(issue)params.issue_code=issue; if(status)params.status=status; if(keyword)params.keyword=keyword;
  try{const r=await json15('/api/agent/review?'+new URLSearchParams(params));P15.reviews=r;
    const box=$15(boxSel||'#p14ReviewBox'); if(!box)return;
    const items=r.items||[]; const st=r.status_stats||{};
    const iss=$15('#p15ReviewIssueFilter'); if(iss){const cur=iss.value;iss.innerHTML='<option value="">全部问题</option>'+Object.keys(r.issue_stats||{}).map(k=>`<option value="${esc15(k)}" ${k===cur?'selected':''}>${esc15(k)}（${esc15((r.issue_stats||{})[k])}）</option>`).join('');}
    const ss=$15('#p15StatusStats'); if(ss)ss.textContent='候选 '+((st.open)||0)+' · 已确认 '+((st.confirmed)||0)+' · 待修复 '+((st.needs_fix)||0)+' · 已忽略 '+((st.ignored)||0);
    box.innerHTML=`<div class="tiny muted">共 ${esc15(r.total)} 项 · 第 ${esc15(r.page)} 页 · 每页 ${esc15(r.page_size)} 项</div>`+(items.length?'<table class="p14-table"><thead><tr><th>问题</th><th>严重度</th><th>行数</th><th>行号 / 原始 ID</th><th>状态</th><th>建议</th><th>操作</th></tr></thead><tbody>'+items.map(x=>`<tr><td>${esc15(x.issue_code)}</td><td>${esc15(x.severity)}</td><td>${esc15((x.row_ids||[]).length)}</td><td>${esc15((x.row_indexes||[]).slice(0,5).join(', '))}<div class="tiny muted">${esc15((x.original_ids||x.row_ids||[]).slice(0,4).join(', '))}</div></td><td><span class="p14-badge">${esc15(reviewStatusLabel15(x.status))}</span></td><td>${esc15(x.suggested_action||'')}</td><td><button class="p14-btn" onclick="p15ShowRow('${esc15(ds)}',${Number((x.row_indexes||[0])[0]||0)},'${esc15((x.row_keys||x.row_ids||[''])[0])}')">查看原文</button><button class="p14-btn" onclick="decideReview14('${esc15(x.review_id)}','confirmed')">确认</button><button class="p14-btn" onclick="decideReview14('${esc15(x.review_id)}','needs_fix')">需修复</button><button class="p14-btn" onclick="decideReview14('${esc15(x.review_id)}','ignored')">忽略</button></td></tr>`).join('')+'</tbody></table>':'<div class="muted">没有符合筛选条件的复核项；可清空筛选或先运行数据体检。</div>')+`<div class="yj-pager"><button class="p14-btn" ${r.page<=1?'disabled':''} onclick="p15ReviewPage(${Number(r.page)-1})">上一页</button><span class="tiny">第 ${esc15(r.page)} 页 / 共 ${esc15(r.total)} 项</span><button class="p14-btn" ${r.has_more?'':'disabled'} onclick="p15ReviewPage(${Number(r.page)+1})">下一页</button></div>`;
  }catch(e){const box=$15(boxSel||'#p14ReviewBox'); if(box)box.innerHTML='<div class="p14-bad">'+esc15(e.message)+'</div>';}
}
async function p15ShowRow(ds,idx,key){
  try{const r=await json15('/api/agent/dataset-row?'+new URLSearchParams({dataset_id:ds,row_index:String(idx),row_key:key||''})); const row=r.row||{}; const onData=$15('#page-datasets')?.classList.contains('active'); const box=onData?$15('#p15RowDetailBox'):($15('#p15ErrRowDetailBox')||$15('#p14ErrBox')); if(box)box.innerHTML=`<div class="p14-detail-grid"><div><b>数据集</b><div>${esc15(ds)}</div></div><div><b>行号</b><div>${esc15(r.row_index)}</div></div><div><b>row_key</b><div>${esc15(r.row_key)}</div></div><div><b>original_id</b><div>${esc15(r.original_id)}</div></div></div><div class="p14-box" style="margin-top:8px"><b>原始字段</b><div class="p14-detail-grid">${Object.entries(row).map(([k,v])=>`<div><b>${esc15(k)}</b><div class="p14-detail">${esc15(typeof v==='object'?human15(v):String(v==null?'':v))}</div></div>`).join('')}</div></div><details class="p14-raw"><summary>原始行 JSON</summary><pre>${esc15(JSON.stringify(r,null,2))}</pre></details>`; box.scrollIntoView({behavior:'smooth',block:'nearest'});}
  catch(e){alert('读取原始行失败：'+e.message);}
}
function p15ReviewPage(page){loadReviews15($15('#p14ReviewDataset')?.value||'',page);}
function initP15(){
  fixNav15(); removeLegacy15(); addCards15();
  if($15('#p14ReviewBox')) { /* keep P14 markup */ }
  ['runDataDiag14','loadReviews14','p15ShowRow','loadReviews15','runDataDiag15','loadYueJianStatus15','loadYueJianModels15','runYueJian15','renderYueJianResult15'].forEach(n=>{if(typeof window[n]==='function'||n.startsWith('p15')||n==='runDataDiag14'||n==='loadReviews14'||n.startsWith('runYueJian')||n.startsWith('loadYueJian')||n.startsWith('renderYueJian')){window[n]=window[n]||eval(n);}});
  window.runDataDiag14=runDataDiag15;
  window.loadReviews14=function(inputSel,boxSel){const ds=$15(inputSel||'#p14ReviewDataset')?.value||''; return loadReviews15(ds,1,boxSel||'#p14ReviewBox');};
  loadYueJianModels15();
  loadYueJianStatus15();
}
document.addEventListener('DOMContentLoaded',function(){setTimeout(initP15,0);});
if(document.readyState!=='loading'){setTimeout(initP15,0);}
})();
</script>
"""

def inject(html):
    if "</body>" in html:
        return html.replace("</body>", P15_STYLE + P15_SCRIPT + "</body>")
    return html + P15_STYLE + P15_SCRIPT
