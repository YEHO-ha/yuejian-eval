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
.yj-card{background:var(--surface-card,var(--panel));border:1px solid var(--border-subtle,var(--line));border-radius:var(--radius-lg,14px);padding:16px;color:var(--text-primary,var(--fg));box-shadow:var(--shadow)}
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
    const sec=document.createElement('section'); sec.className='card yj-card'; sec.id='p15DataIntro';
    sec.innerHTML=`<div class="yj-section-title"><h3>数据治理 · 真实数据体检</h3><span class="yj-badge">只读原始数据</span></div>
      <div class="yj-scan"><div><label>扫描模式</label><select id="p15ScanMode" class="p14-select"><option value="quick">快速扫描（有抽样，报告覆盖范围）</option><option value="deep">深度扫描（MinHash/LSH，候选精确复核）</option></select></div><button class="p14-btn primary" onclick="runDataDiag14()">开始体检</button><button class="p14-btn" onclick="loadReviews14()">刷新复核队列</button></div>
      <div id="p15ScanStatus" class="p14-msg">选择数据集后开始；问题超过 200 项会分页显示，不会静默截断。</div>`;
    datasets.insertBefore(sec,datasets.firstChild);
  }
  const models=$15('#page-models');
  if(models && !$15('#p15YueJianCard')){
    const sec=document.createElement('section'); sec.className='card yj-card'; sec.id='p15YueJianCard';
    sec.innerHTML=`<div class="yj-section-title"><h3>粤鉴AI 专项能力（可选）</h3><span id="p15YjBadge" class="yj-badge">未检查</span></div>
      <p class="muted tiny">声明抽取 → 限定分析 → 证据选择 → 三态核验 → 字符疑点定位。未配置真实 NLI 模型时每一步都显示规则回退，不伪装成真实模型。</p>
      <div id="p15YjStages"></div><button class="p14-btn" onclick="loadYueJianStatus15()">刷新能力状态</button>`;
    models.appendChild(sec);
  }
  const compare=$15('#page-compare');
  if(compare && !$15('#p15ReliabilityNote')){
    const sec=document.createElement('section'); sec.className='card yj-card'; sec.id='p15ReliabilityNote';
    sec.innerHTML=`<div class="yj-section-title"><h3>可靠性评测边界</h3><span id="p15ClaimMethod" class="yj-badge">方法待检测</span></div><p class="muted tiny">回答级分类准确率不等于声明级核验；规则分只是未校准复核信号；证据不足/待核验会明确显示。近重复与原文定位只用于人工复核。</p>`;
    compare.appendChild(sec);
  }
  const errors=$15('#page-errors');
  if(errors && !$15('#p15RowDetail')){
    const sec=document.createElement('section'); sec.className='card yj-card'; sec.id='p15RowDetail';
    sec.innerHTML='<div class="yj-section-title"><h3>原始样本详情</h3><span class="yj-badge">按 row_index / row_key 定位</span></div><div id="p15RowDetailBox" class="yj-detail">在上方复核队列点击“查看原文”。</div>';
    errors.appendChild(sec);
  }
}
async function loadYueJianStatus15(){
  const box=$15('#p15YjStages'), badge=$15('#p15YjBadge');
  try{const r=await json15('/api/agent/yuejian/status'); P15.status=r.status; const st=r.status;
    if(badge){badge.textContent=st.overall_status==='READY'?'可用':'规则回退';badge.className='yj-badge '+(st.overall_status==='READY'?'ok':'warn');}
    if(box){box.innerHTML='<table class="p14-table"><thead><tr><th>阶段</th><th>状态</th><th>实际方法</th><th>版本</th><th>模型 SHA</th></tr></thead><tbody>'+(Object.values(st.stages||{})).map(x=>`<tr><td>${esc15(x.stage)}</td><td>${esc15(x.status)}</td><td>${esc15(x.actual_method)}</td><td>${esc15(x.version)}</td><td class="tiny">${esc15((x.model_sha256||'—').slice(0,12))}</td></tr>`).join('')+'</tbody></table>';}
  }catch(e){if(box)box.innerHTML='<div class="p14-bad">'+esc15(e.message)+'</div>';}
}
function renderP15DataReport(d){
  const rq=d.review_queue||{}; const scan=(d.audit||{}).scan||{};
  const issue=Object.entries(rq.issue_stats||{}).map(([k,v])=>`${esc15(k)} ${v}`).join(' · ')||'无';
  let h=`<div class="yj-kpis"><div class="yj-kpi"><b>${esc15(d.n_rows)}</b><span>总行数</span></div><div class="yj-kpi"><b class="${rq.total?'p14-bad':'p14-ok'}">${esc15(rq.total||0)}</b><span>问题总数（完整统计）</span></div><div class="yj-kpi"><b>${esc15(scan.mode||'quick')}</b><span>扫描模式</span></div><div class="yj-kpi"><b>${pct15(scan.coverage)}</b><span>扫描覆盖</span></div><div class="yj-kpi"><b>${esc15(scan.candidate_pairs_compared||0)}</b><span>候选对比较</span></div></div>`;
  h+=`<div class="p14-box" style="margin-top:10px"><b>问题分布：</b>${issue}<div class="tiny muted">${scan.uncovered_reason?'未覆盖原因：'+esc15(scan.uncovered_reason):'扫描覆盖完整或已说明抽样。'}</div></div>`;
  h+=`<div class="p14-box" style="margin-top:10px"><b>问题清单（第 ${esc15(rq.page||1)} 页 / 共 ${esc15(rq.total||0)} 项）</b><div class="p14-scroll" style="margin-top:6px"><table class="p14-table"><thead><tr><th>问题</th><th>严重度</th><th>行数</th><th>行号</th><th>原始 ID</th><th>建议</th><th>操作</th></tr></thead><tbody>${(rq.items||[]).map(x=>`<tr><td>${esc15(x.issue_code)}</td><td>${esc15(x.severity)}</td><td>${esc15((x.row_ids||[]).length)}</td><td>${esc15((x.row_indexes||[]).slice(0,6).join(', '))}</td><td>${esc15((x.original_ids||[]).slice(0,6).join(', '))}</td><td>${esc15(x.suggested_action)}</td><td><button class="p14-btn" onclick="p15ShowRow('${esc15(d.dataset_id)}',${Number((x.row_indexes||[0])[0]||0)},'${esc15((x.row_keys||x.row_ids||[''])[0])}')">查看原文</button></td></tr>`).join('')}</tbody></table></div><div class="yj-pager"><button class="p14-btn" ${rq.page<=1?'disabled':''} onclick="p15ReviewPage(${Number(rq.page||1)-1})">上一页</button><span class="tiny">第 ${esc15(rq.page||1)} 页</span><button class="p14-btn" ${rq.has_more?'':'disabled'} onclick="p15ReviewPage(${Number(rq.page||1)+1})">下一页</button></div></div>`;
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
async function loadReviews15(ds,page,boxSel){
  ds=ds||$15('#p14ReviewDataset')?.value||$15('#p14ErrDataset')?.value||''; page=page||1;
  try{const r=await json15('/api/agent/review?'+new URLSearchParams({dataset_id:ds,page:String(page),page_size:String(P15.pageSize)}));P15.reviews=r;
    const box=$15(boxSel||'#p14ReviewBox'); if(!box)return;
    const items=r.items||[];
    box.innerHTML=`<div class="tiny muted">共 ${esc15(r.total)} 项 · 第 ${esc15(r.page)} 页</div>`+(items.length?'<table class="p14-table"><thead><tr><th>问题</th><th>行号</th><th>原始 ID</th><th>状态</th><th>操作</th></tr></thead><tbody>'+items.map(x=>`<tr><td>${esc15(x.issue_code)}<div class="tiny muted">${esc15(x.suggested_action||'')}</div></td><td>${esc15((x.row_indexes||[]).slice(0,8).join(', '))}</td><td>${esc15((x.original_ids||[]).slice(0,8).join(', '))}</td><td>${esc15(x.status||'open')}</td><td><button class="p14-btn" onclick="p15ShowRow('${esc15(ds)}',${Number((x.row_indexes||[0])[0]||0)},'${esc15((x.row_ids||[''])[0])}')">查看原文</button><button class="p14-btn" onclick="decideReview14('${esc15(x.review_id)}','confirmed')">确认</button><button class="p14-btn" onclick="decideReview14('${esc15(x.review_id)}','needs_fix')">需修复</button></td></tr>`).join('')+'</tbody></table>':'<div class="muted">没有复核项；先运行数据体检。</div>')+`<div class="yj-pager"><button class="p14-btn" ${r.page<=1?'disabled':''} onclick="loadReviews15('${esc15(ds)}',${Number(r.page)-1})">上一页</button><span class="tiny">第 ${esc15(r.page)} 页 / 共 ${esc15(r.total)} 项</span><button class="p14-btn" ${r.has_more?'':'disabled'} onclick="loadReviews15('${esc15(ds)}',${Number(r.page)+1})">下一页</button></div>`;
  }catch(e){const box=$15('#p14ReviewBox'); if(box)box.innerHTML='<div class="p14-bad">'+esc15(e.message)+'</div>';}
}
async function p15ShowRow(ds,idx,key){
  try{const r=await json15('/api/agent/dataset-row?'+new URLSearchParams({dataset_id:ds,row_index:String(idx),row_key:key||''})); const box=$15('#p15RowDetailBox')||$15('#p14ErrBox'); if(box)box.innerHTML=`<div class="tiny muted">dataset ${esc15(ds)} · row_index ${esc15(r.row_index)} · row_key ${esc15(r.row_key)} · original_id ${esc15(r.original_id)}</div><pre class="p14-detail">${esc15(JSON.stringify(r.row,null,2))}</pre>`; if($15('#p15RowDetailBox')) $15('#p15RowDetailBox').scrollIntoView({behavior:'smooth',block:'nearest'});}
  catch(e){alert('读取原始行失败：'+e.message);}
}
function p15ReviewPage(page){loadReviews15($15('#p14ReviewDataset')?.value||'',page);}
function initP15(){
  fixNav15(); removeLegacy15(); addCards15();
  if($15('#p14ReviewBox')) { /* keep P14 markup */ }
  ['runDataDiag14','loadReviews14','p15ShowRow','loadReviews15','runDataDiag15','loadYueJianStatus15'].forEach(n=>{if(typeof window[n]==='function'||n.startsWith('p15')||n==='runDataDiag14'||n==='loadReviews14'){window[n]=window[n]||eval(n);}});
  window.runDataDiag14=runDataDiag15;
  window.loadReviews14=function(inputSel,boxSel){const ds=$15(inputSel||'#p14ReviewDataset')?.value||''; return loadReviews15(ds,1,boxSel||'#p14ReviewBox');};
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
