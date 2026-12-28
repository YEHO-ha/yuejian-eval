# -*- coding: utf-8 -*-
"""RC7 Studio single-page UI (embedded into studio_server.STUDIO_HTML).

All behaviour calls the real localhost API (no mock data, no fake buttons). Only modules that are
genuinely implemented are clickable; planned extract/retrieval/RAG cards are visibly disabled.
"""

STUDIO_HTML = r'''<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>YueJian Studio</title>
<style>
:root{--bg:#0f1720;--card:#17222e;--fg:#e6edf3;--mut:#8ba0b3;--acc:#2ea8ff;--ok:#2ea86b;--warn:#d98a2b;--bad:#d94b4b;--line:#22303d}
body.light{--bg:#f6f8fb;--card:#ffffff;--fg:#16212b;--mut:#5b6b7a;--line:#d8e0e8;--acc:#0b6bcb}
body.light input,body.light select,body.light textarea{background:#fff;color:var(--fg);border-color:#b9c6d3}
body.light button.ghost{background:#e8eef5;color:#16212b}
button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,a:focus-visible{outline:3px solid #f5a623;outline-offset:2px}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);border:0}
*{box-sizing:border-box}body{margin:0;font:14px/1.55 system-ui,"Segoe UI",Arial;background:var(--bg);color:var(--fg)}
header{padding:10px 16px;background:#0b1219;border-bottom:1px solid var(--line);display:flex;gap:12px;align-items:center;flex-wrap:wrap}
header b{font-size:16px}header .tag{color:var(--mut);font-size:12px}
main{padding:16px;max-width:1240px;margin:0 auto}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px;margin-bottom:14px}
.card.flat{background:#0e1720}
h3{margin:0 0 8px}h4{margin:12px 0 6px}label{color:var(--mut);font-size:12px}
input[type=file]{color:var(--fg)}select,input[type=text],input[type=date]{background:#0e1720;color:var(--fg);border:1px solid #2a3a49;border-radius:6px;padding:5px 7px}
button{background:var(--acc);color:#04121f;border:0;border-radius:6px;padding:7px 13px;font-weight:600;cursor:pointer;margin:2px 0}
button.ghost{background:#243241;color:var(--fg)}button.danger{background:#7a2b2b;color:#fff}
button:disabled{opacity:.45;cursor:not-allowed}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.kpi{background:#0e1720;border:1px solid var(--line);border-radius:6px;padding:10px}
.kpi .v{font-size:21px;font-weight:700}.kpi .l{color:var(--mut);font-size:12px}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{border-bottom:1px solid var(--line);padding:5px 6px;text-align:left;vertical-align:top}
th{color:var(--mut);font-weight:600;position:sticky;top:0;background:var(--card)}
.map{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:8px}
.map .row{display:flex;flex-direction:column}
.badge{padding:1px 7px;border-radius:10px;font-size:12px;white-space:nowrap}
.b-ok{background:#12351f;color:#4ad07f}.b-bad{background:#3a1717;color:#ff7b7b}.b-warn{background:#3a2d12;color:#e9b356}.b-plan{background:#242a33;color:#8ba0b3}
.hl{background:#3a2d12;color:#ffd479;border-radius:2px}.hl.p{background:#12351f;color:#7df3a8}.hl.n{background:#3a1717;color:#ff9b9b}
.scroll{max-height:420px;overflow:auto}.muted{color:var(--mut)}.err{color:var(--bad)}.ok{color:var(--ok)}
.flex{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.clickable{cursor:pointer}.clickable:hover{background:#1b2735}
.detail>td{background:#0b1219;color:#c8d4df;font-size:12px;white-space:pre-wrap}
.nav{display:flex;gap:6px;margin-left:12px;flex-wrap:wrap}
.tab{background:#243241;color:var(--fg);border:0;border-radius:6px;padding:6px 12px;cursor:pointer;font-weight:600}
.tab.active{background:var(--acc);color:#04121f}
.steps{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
.step{flex:1;min-width:150px;background:#0e1720;border:1px solid var(--line);border-radius:6px;padding:8px;font-size:12px}
.step b{color:var(--acc)}.step.done{border-color:#2ea86b}
.bar{height:10px;background:#0e1720;border:1px solid var(--line);border-radius:6px;overflow:hidden}
.bar>i{display:block;height:100%;width:0;background:var(--acc);transition:width .2s}
.taskgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}
.task{border:1px solid var(--line);border-radius:8px;padding:10px;background:#0e1720}
.task h4{margin:0 0 4px}.task .meta{font-size:12px;color:var(--mut)}
.modal{position:fixed;inset:0;background:#0009;display:none;align-items:center;justify-content:center;padding:20px}
.modal>div{background:var(--card);border:1px solid var(--line);border-radius:8px;max-width:900px;width:100%;max-height:80vh;overflow:auto;padding:16px}
</style></head><body>
<header><b>🐟 YueJian Studio</b>
<nav class="nav">
 <button class="tab active" data-v="home" onclick="show('home')">🏠 首页</button>
 <button class="tab" data-v="work" onclick="show('work')">🧪 评测工作台</button>
 <button class="tab" data-v="data" onclick="show('data')">📚 数据集</button>
 <button class="tab" data-v="hist" onclick="show('hist')">🕘 运行历史</button>
 <button class="tab" data-v="infer" onclick="show('infer')">🤖 模型推理</button>
 <button class="tab" data-v="settings" onclick="show('settings')">⚙️ 设置与帮助</button>
 <button class="tab" id="themeBtn" onclick="toggleTheme()" aria-label="切换深浅色主题">🌓 主题</button>
</nav><span class="tag" id="ver"></span></header>
<main>
 <section id="view-home" class="view">
  <div class="card" id="onboard">
   <h3>欢迎使用 YueJian Studio · 三步开始</h3>
   <div class="steps">
    <div class="step"><b>① 导入数据</b><br>JSONL/CSV：样本 + 预测（可选 baseline）</div>
    <div class="step"><b>② 检查与映射</b><br>自动识别字段、逐行报错定位</div>
    <div class="step"><b>③ 运行与诊断</b><br>分类 / 字符级 Span → 指标 · 混淆矩阵 · 高亮</div>
   </div>
   <div class="flex" style="margin-top:6px">
    <button onclick="loadTpl('classification')">用内置分类样例开始</button>
    <button class="ghost" onclick="loadTpl('span')">用内置 Span 样例</button>
    <button class="ghost" onclick="show('work')">导入我的数据 →</button>
   </div>
   <p class="muted" style="margin:8px 0 0">数据全程留在本机（127.0.0.1 离线）。样例指标是软件回归基准，不是模型性能宣传。</p>
  </div>
  <div class="card"><h3>项目总览</h3><div id="homeStats" class="grid"></div></div>
  <div class="grid">
   <div class="card"><h3>最近数据集</h3><div id="homeDs" class="muted">（暂无）</div></div>
   <div class="card"><h3>最近实验</h3><div id="homeRuns" class="muted">（暂无）</div></div>
  </div>
 </section>

 <section id="view-work" class="view" style="display:none">
  <div class="card">
   <h3>任务类型（只有真实实现的任务可运行）</h3>
   <div class="taskgrid" id="taskCards">
    <div class="task"><h4>分类 / 关系三态 <span class="badge b-ok">可用</span></h4><div class="meta">字段：id, text/claim, gold；预测：id, pred。指标：accuracy / macro / micro / weighted F1、混淆矩阵。</div><div style="margin-top:6px"><button class="ghost" onclick="pickTask('classification')">选择</button></div></div>
    <div class="task"><h4>字符级 Span <span class="badge b-ok">可用</span></h4><div class="meta">字段：id, answer, gold_spans；预测：id, status, spans。坐标：Unicode codepoint [start,end)。</div><div style="margin-top:6px"><button class="ghost" onclick="pickTask('span')">选择</button></div></div>
    <div class="task"><h4>baseline 对比 <span class="badge b-ok">可用</span></h4><div class="meta">分类下提供 baseline 预测，输出四态：保持正确/修复/退化/持续错误。</div><div style="margin-top:6px"><button class="ghost" onclick="pickTask('classification');document.getElementById('fb').scrollIntoView()">选择</button></div></div>
    <div class="task"><h4>声明抽取 <span class="badge b-plan">规划中</span></h4><div class="meta">插件未安装；本版不提供假入口。</div><div style="margin-top:6px"><button disabled>规划中</button></div></div>
    <div class="task"><h4>证据检索 / RAG <span class="badge b-plan">规划中</span></h4><div class="meta">插件未安装；本版不提供假入口。</div><div style="margin-top:6px"><button disabled>规划中</button></div></div>
    <div class="task"><h4>安全 / 有害检测 <span class="badge b-plan">规划中</span></h4><div class="meta">插件未安装；本版不提供假入口。</div><div style="margin-top:6px"><button disabled>规划中</button></div></div>
   </div>
  </div>
  <div class="card">
   <h3>A · 选择文件（本地读取）</h3>
   <div class="grid">
    <div><label>Samples（JSONL/CSV）</label><br><input type="file" id="fs" accept=".jsonl,.json,.csv,.txt"></div>
    <div><label>Predictions（分类必需）</label><br><input type="file" id="fp" accept=".jsonl,.json,.csv,.txt"></div>
    <div><label>Baseline 预测（可选对比）</label><br><input type="file" id="fb" accept=".jsonl,.json,.csv,.txt"></div>
   </div>
   <div class="flex" style="margin-top:8px">
    <label>任务：</label><select id="task"><option value="classification">分类/关系</option><option value="span">字符级 Span</option></select>
    <button id="btnInspect">预览与字段识别</button>
    <button class="ghost" id="btnTpl">下载模板</button>
    <span id="insMsg" class="muted"></span>
   </div>
  </div>
  <div class="card" id="prevCard" style="display:none">
   <h3>B · 预览与质量</h3><div id="prevInfo" class="muted"></div><div id="prevTable" style="margin-top:8px"></div>
  </div>
  <div class="card" id="mapCard" style="display:none">
   <h3>C · 字段映射（自动推荐，可手动改）</h3><div class="map" id="mapArea"></div><div id="mapWhy" style="margin-top:8px"></div>
  </div>
  <div class="card" id="valCard" style="display:none">
   <h3>D · 准入检查（逐行定位，不修改原始数据）</h3>
   <div class="flex"><button id="btnValidate">运行校验</button><button class="ghost" id="btnDlErr" disabled>下载错误行</button><span id="valMsg" class="muted"></span></div>
   <div id="valSummary" style="margin-top:8px"></div><div id="valErrTable" style="margin-top:8px"></div>
  </div>
  <div class="card" id="confirmCard" style="display:none">
   <h3>E · 保存为数据集</h3>
   <div class="flex"><input type="text" id="dsName2" placeholder="数据集名称" style="flex:1"><button id="btnSaveDs2">确认并保存</button><span id="confirmMsg" class="muted"></span></div>
  </div>
  <div class="card" id="runCard" style="display:none">
   <h3>运行评测</h3>
   <div class="flex"><button id="btnRun">▶ 运行</button><button class="ghost" id="btnCompare" style="display:none">⇄ 与 baseline 对比</button><button class="danger" id="btnCancel" style="display:none">取消</button><span id="runMsg" class="muted"></span></div>
   <div style="margin-top:8px"><div class="bar"><i id="progBar"></i></div><div id="progText" class="muted" style="margin-top:4px"></div></div>
  </div>
  <div id="out"></div>
 </section>

 <section id="view-data" class="view" style="display:none">
  <div class="card"><h3>📚 数据集（本地保存 · 版本 / SHA256 / 来源）</h3><div id="dsTable"></div></div>
  <div class="card"><h3>数据集 Diff（按 sample_id 对齐，字段级）</h3>
   <div class="flex"><label for="diffA">旧版本</label><select id="diffA"></select><label for="diffB">新版本</label><select id="diffB"></select><button id="btnDiff">比较</button><span id="diffMsg" class="muted"></span></div>
   <div id="diffOut" style="margin-top:8px"></div>
  </div>
  <div class="card"><h3>数据集预览</h3><div id="dsPreview" class="muted">在上表点“预览”。</div></div>
 </section>

 <section id="view-hist" class="view" style="display:none">
  <div class="card"><h3>🕘 运行历史（搜索 / 筛选 / 复制 / 重跑 / 删除）</h3>
   <div class="flex" style="margin-bottom:8px">
    <input type="text" id="hq" placeholder="搜索 id / 数据集 / 任务" style="flex:1">
    <select id="htask"><option value="">全部任务</option><option value="classification">classification</option><option value="span">span</option></select>
    <select id="hds"><option value="">全部数据集</option></select>
    <select id="hstatus"><option value="">全部状态</option><option value="ok">成功</option></select>
    <input type="date" id="hfrom"><input type="date" id="hto">
    <button id="btnSearchHist">搜索</button><button class="danger" id="btnClearHist">清空历史</button>
   </div>
   <div id="runTable"></div>
  </div>
 </section>
 <section id="view-infer" class="view" style="display:none">
  <div class="card">
   <h3>模型适配器（真实状态，不使用 mock）</h3>
   <div id="adapterCards" class="taskgrid"></div>
   <p class="muted" style="margin:8px 0 0">真实 HF 模型需要本机安装 torch/transformers，并指定本地模型目录；缺少依赖或模型时状态会明确显示，绝不会伪造推理结果。OpenAI 兼容接口必须由你显式配置并授权联网。</p>
  </div>
  <div class="card">
   <h3>批量推理</h3>
   <div class="grid">
    <div><label>数据集</label><br><select id="infDs" style="min-width:240px"></select></div>
    <div><label>Adapter</label><br><select id="infAdapter" onchange="infFields()"></select></div>
    <div><label>任务</label><br><select id="infTask"><option value="classification">classification</option><option value="span">span</option></select></div>
    <div><label>本机 ML Python（可选）</label><br><input type="text" id="infPy" placeholder="C:\...\python.exe" style="min-width:260px"></div>
   </div>
   <div id="infCfg" class="map" style="margin-top:8px"></div>
   <div class="flex" style="margin-top:8px">
    <button class="ghost" id="btnAdapterTest">预检 / 连接测试</button>
    <button id="btnInferRun">▶ 开始批量推理</button>
    <button class="danger" id="btnInferCancel" style="display:none">取消</button>
    <span id="infMsg" class="muted"></span>
   </div>
   <div style="margin-top:8px"><div class="bar"><i id="infBar"></i></div><div id="infProg" class="muted"></div></div>
  </div>
  <div class="card" id="infResultCard" style="display:none"><h3>推理结果</h3><div id="infResult"></div></div>
  <div class="card"><h3>推理历史</h3><div id="infHistory" class="muted">（暂无）</div></div>
 </section>

 <section id="view-settings" class="view" style="display:none">
  <div class="card"><h3>⚙️ 设置与帮助</h3><div id="settingsInfo" class="muted">加载中…</div>
   <div class="flex" style="margin-top:8px"><button class="ghost" id="btnCopyDiag">复制诊断信息</button><button class="ghost" onclick="loadSettings()">刷新</button></div>
  </div>
  <div class="card"><h3>使用帮助</h3>
   <table><thead><tr><th>主题</th><th>说明</th></tr></thead><tbody>
    <tr><td>数据导入</td><td>支持 JSONL / JSON / CSV；导入后自动识别字段并给映射；空文件、缺 id、重复 id 会明确报错。</td></tr>
    <tr><td>分类评测</td><td>选择 samples + preds，点“运行”；错误样本可在结果表筛选/导出。</td></tr>
    <tr><td>Span 评测</td><td>Span 使用 Unicode 码点半开区间 [start,end)；gold_spans 与预测 spans 必须为整数坐标。</td></tr>
    <tr><td>模型推理</td><td>真实模型需本机 torch/transformers 和本地模型目录；缺依赖或模型会显示 BLOCKED，不会伪造结果。</td></tr>
    <tr><td>实验导出</td><td>运行历史每次实验可导出 ZIP，含 SHA256SUMS，可离线校验。</td></tr>
    <tr><td>数据与隐私</td><td>Studio 仅绑定 127.0.0.1，默认不联网；上传数据与运行历史保存在本机数据目录。</td></tr>
   </tbody></table>
  </div>
  <div class="card"><h3>键盘快捷键</h3><table><thead><tr><th>快捷键</th><th>作用</th></tr></thead><tbody>
   <tr><td>Alt+1…6</td><td>切换首页/工作台/数据集/历史/推理/设置</td></tr>
   <tr><td>Ctrl/Cmd+K</td><td>聚焦当前页搜索框</td></tr>
   <tr><td>Ctrl/Cmd+Enter</td><td>在工作台运行评测</td></tr>
   <tr><td>Esc</td><td>关闭弹窗</td></tr>
  </tbody></table></div>
 </section>

 <div id="modal" class="modal" onclick="if(event.target.id==='modal')closeModal()"><div id="modalBody"></div></div>
 <div id="selftest" style="display:none"></div>
</main>
<script>
const $=s=>document.querySelector(s);
let ST={s:'',p:'',b:'',map:null,task:'classification',last:null,errors:[],job:null,ds:null};
async function post(url,body){const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});return await r.json();}
async function getj(url){const r=await fetch(url);return await r.json();}
function esc(s){return (s==null?'':String(s)).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
function fmt(v){return v==null?'N/A':(+v).toFixed(4);}
function readFile(inp){return new Promise(res=>{const f=inp.files[0];if(!f)return res(null);const rd=new FileReader();rd.onload=async()=>res({name:f.name,size:f.size,text:rd.result});rd.readAsText(f,'utf-8');});}
function show(v){['home','work','data','hist','infer','settings'].forEach(k=>{const el=document.getElementById('view-'+k);if(el)el.style.display=(k===v?'block':'none');});document.querySelectorAll('.tab').forEach(b=>{if(b.dataset.v===v)b.classList.add('active');else b.classList.remove('active');});if(v==='data'||v==='hist')loadStore();if(v==='infer')loadInfer();if(v==='settings')loadSettings();}
function pickTask(t){ST.task=t;document.querySelector('#task').value=t;$('#runMsg').textContent='';}
fetch('/api/health').then(r=>r.json()).then(h=>{document.querySelector('#ver').textContent='v'+h.version;});
async function loadTpl(task){const t=await getj('/api/templates');if(!t.ok){alert(t.error);return;}const pack=t[task];ST.s=pack.samples;ST.p=pack.preds;ST.b='';ST.task=task;document.querySelector('#task').value=task;show('work');await inspectText();}
async function inspect(){const f=await readFile($('#fs'));const g=await readFile($('#fp'));const h=await readFile($('#fb'));
 if(!f||!f.text){$('#insMsg').innerHTML='<span class="err">请选择 samples 文件</span>';return;}
 ST.s=f.text;ST.p=g?g.text:'';ST.b=h?h.text:'';ST.fileMeta={samples:f,sizeBytes:f.size};await inspectText();}
async function inspectText(){
 ST.task=$('#task').value||ST.task;
 const r=await post('/api/inspect',{samples_text:ST.s,preds_text:ST.p});
 if(!r.ok){$('#insMsg').innerHTML='<span class="err">'+esc(r.error)+'</span>';return;}
 ST.task=r.task;document.querySelector('#task').value=r.task;
 $('#insMsg').textContent='样本 '+r.samples.count+' 行 · 预测 '+(r.preds?r.preds.count:0)+' 行 · 任务='+r.task;
 renderPreview(r);buildMap(r.auto_map,r.samples.columns,r.preds?r.preds.columns:[]);
 $('#prevCard').style.display='block';$('#mapCard').style.display='block';$('#valCard').style.display='block';$('#confirmCard').style.display='block';$('#runCard').style.display='block';
 $('#btnCompare').style.display=ST.b?'inline-block':'none';$('#runMsg').textContent='';
}
function renderPreview(r){
 const s=r.samples;let miss=Object.entries(s.missing||{}).filter(([k,v])=>v>0).map(([k,v])=>esc(k)+':'+(v*100).toFixed(0)+'%').join('，')||'无';
 $('#prevInfo').innerHTML='总行数 <b>'+s.count+'</b> · 列：'+esc(s.columns.join(', '))+' · 空值列：'+miss;
 const cols=s.columns.slice(0,8);
 $('#prevTable').innerHTML='<div class="scroll"><table><thead><tr>'+cols.map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+s.preview.map(row=>'<tr>'+cols.map(c=>'<td>'+esc(typeof row[c]==='object'?JSON.stringify(row[c]):row[c])+'</td>').join('')+'</tr>').join('')+'</tbody></table></div><div class="muted">仅显示前 '+s.preview.length+' 行</div>';
}
function sel(id,cols,val){return '<select id="'+id+'"><option value="">(无)</option>'+cols.map(c=>'<option'+(c===val?' selected':'')+'>'+esc(c)+'</option>').join('')+'</select>';}
function buildMap(am,sc,pc){
 const S=am.samples,P=am.preds;
 const f=(lbl,id,cols,val)=>'<div class="row"><label>'+lbl+'</label>'+sel(id,cols,val)+'</div>';
 $('#mapArea').innerHTML=f('sample id','m_sid',sc,S.s_id)+f('question','m_q',sc,S.s_question)+f('answer','m_a',sc,S.s_answer)+f('gold 标签','m_g',sc,S.s_gold)+f('evidence','m_e',sc,S.s_evidence)+f('lang','m_l',sc,S.s_lang)+f('group','m_gr',sc,S.s_group)+f('pred id','m_pid',pc,P.p_id)+f('pred 标签','m_pl',pc,P.p_label)+f('pred status','m_ps',pc,P.p_status);
}
function curMap(){const g=id=>{const el=document.getElementById(id);return el?el.value:'';};return{samples:{s_id:g('m_sid'),s_question:g('m_q'),s_answer:g('m_a'),s_gold:g('m_g'),s_evidence:g('m_e'),s_lang:g('m_l'),s_group:g('m_gr')},preds:{p_id:g('m_pid'),p_label:g('m_pl'),p_status:g('m_ps')}};}
async function validateData(){
 ST.map=curMap();
 const r=await post('/api/validate',{samples_text:ST.s,preds_text:ST.p,task:ST.task,mapping:ST.map});
 ST.errors=r.errors||[];
 const q=r.quality||{};
 $('#valMsg').innerHTML=r.ok?'<span class="ok">✓ 无阻断错误</span>':'<span class="err">✗ '+(r.errors||[]).length+' 项问题</span>';
 $('#valSummary').innerHTML='样本行 '+q.samples_rows+' · 预测行 '+q.preds_rows+' · 重复 id '+q.duplicate_ids+' · 空值率 '+esc(JSON.stringify(q.null_rate||{}));
 $('#btnDlErr').disabled=!(ST.errors&&ST.errors.length);
 let h='';
 if(ST.errors&&ST.errors.length){h='<div class="scroll"><table><thead><tr><th>文件</th><th>行</th><th>字段</th><th>原因</th><th>建议</th></tr></thead><tbody>'+ST.errors.map(e=>'<tr><td>'+esc(e.file)+'</td><td>'+e.row+'</td><td>'+esc(e.field)+'</td><td class="err">'+esc(e.message)+'</td><td class="muted">'+esc(e.fix)+'</td></tr>').join('')+'</tbody></table></div>';}
 $('#valErrTable').innerHTML=h;
 return r.ok;
}
function dlErrors(){const rows=[['file','row','field','code','message','fix']].concat((ST.errors||[]).map(e=>[e.file,e.row,e.field,e.code,e.message,e.fix]));const csv=rows.map(r=>r.map(x=>'"'+String(x==null?'':x).replace(/"/g,'""')+'"').join(',')).join('\r\n');download('errors.csv','\ufeff'+csv);}
function download(name,content){const b=new Blob([content],{type:'text/plain;charset=utf-8'});const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=name;a.click();}
async function saveDs2(){const name=($('#dsName2').value||'').trim();const r=await post('/api/dataset_save',{name:name,samples_text:ST.s,preds_text:ST.p,baseline_text:ST.b,task:ST.task,source:'studio-import'});if(!r.ok){$('#confirmMsg').innerHTML='<span class="err">'+esc(r.error)+'</span>';return;}ST.ds=r.id;$('#confirmMsg').innerHTML='<span class="ok">已保存 '+(r.dataset?esc(r.dataset.name):'')+' · id='+r.id+'</span>';loadStore();}
async function run(cmp){
 if(!ST.s){$('#runMsg').innerHTML='<span class="err">请先导入或加载样例</span>';return;}
 ST.map=curMap();
 const ok=await validateData();
 if(!ok){if(!confirm('校验存在错误，仍要以当前数据运行吗？（错误行可能导致引擎报错）'))return;}
 $('#runMsg').textContent='运行中…';$('#btnRun').disabled=true;$('#btnCancel').style.display='inline-block';
 const body={samples_text:ST.s,preds_text:ST.p,task:ST.task,mapping:ST.map,record:true,dataset_id:ST.ds||null};
 if(cmp&&ST.b)body.baseline_text=ST.b;
 const r=await post('/api/job_start',body);
 if(!r.ok){$('#runMsg').innerHTML='<span class="err">'+esc(r.error)+'</span>';$('#btnRun').disabled=false;return;}
 ST.job=r.job_id;await poll(r.job_id,cmp);
}
function sleep(ms){return new Promise(r=>setTimeout(r,ms));}
async function poll(id,cmp){
 for(let i=0;i<2000;i++){
  const s=await post('/api/job_status',{id:id});
  if(!s.ok){$('#runMsg').innerHTML='<span class="err">'+esc(s.error)+'</span>';break;}
  const p=s.progress||{};const pct=p.total?Math.round(100*p.processed/p.total):0;
  $('#progBar').style.width=pct+'%';$('#progText').textContent='阶段：'+(p.stage||'')+' · '+p.processed+'/'+(p.total||'?')+' 样本 · 错误 '+p.errors;
  if(s.status==='done'){ST.last=s.result;$('#runMsg').textContent='完成 · '+(s.result.n_samples)+' 样本';render(s.result,cmp);loadStore();break;}
  if(s.status==='error'){$('#runMsg').innerHTML='<span class="err">失败：'+esc(s.error||'')+'</span>';$('#progText').textContent=(s.log||[]).join(' | ');break;}
  if(s.status==='cancelled'){$('#runMsg').textContent='已取消';break;}
  await sleep(250);
 }
 $('#btnRun').disabled=false;$('#btnCancel').style.display='none';
}
async function cancelJob(){if(!ST.job)return;await post('/api/job_cancel',{id:ST.job});$('#runMsg').textContent='取消中…';}
function kpi(v,l){return '<div class="kpi"><div class="v">'+(v==null?'N/A':v)+'</div><div class="l">'+l+'</div></div>';}
function render(r,cmp){
 let h='';
 if(r.task==='span'){h=renderSpan(r);$('#out').innerHTML=h;return;}
 const m=r.metrics;
 h+='<div class="card"><h3>指标总览</h3><div class="grid">'+kpi(fmt(m.macro_f1),'macro-F1')+kpi(fmt(m.accuracy),'accuracy')+kpi(fmt(m.micro_f1),'micro-F1')+kpi(fmt(m.weighted_f1),'weighted-F1')+kpi(m.total,'samples')+kpi(m.coverage,'coverage')+'</div>';
 h+='<table style="margin-top:10px"><thead><tr><th>class</th><th>P</th><th>R</th><th>F1</th></tr></thead><tbody>'+Object.entries(m.per_class||{}).map(([k,v])=>'<tr><td>'+esc(k)+'</td><td>'+fmt(v.precision)+'</td><td>'+fmt(v.recall)+'</td><td>'+fmt(v.f1)+'</td></tr>').join('')+'</tbody></table></div>';
 h+=confusionTable(r.confusion);
 if(cmp&&r.baseline_metrics){h+='<div class="card"><h3>模型对比（baseline → current）</h3><div class="grid">'+kpi(fmt(r.baseline_metrics.macro_f1),'baseline macro-F1')+kpi(fmt(r.metrics.macro_f1),'current macro-F1')+'</div>'+fourState(r.regression||{})+'</div>';}
 const classes=Object.keys(m.per_class||{});
 h+='<div class="card"><h3>逐样本诊断</h3><div class="flex"><input type="text" id="q" placeholder="搜索 id/文本" style="flex:1" oninput="filt()"><label><input type="checkbox" id="onlyErr" onchange="filt()"> 仅错误/未完成</label><select id="fpred" onchange="filt()"><option value="">全部预测类别</option>'+classes.map(c=>'<option>'+esc(c)+'</option>').join('')+'</select></div><div class="scroll"><table id="tbl"><thead><tr><th>id</th><th>status</th><th>gold</th><th>pred</th><th>ok</th><th>outcome</th><th>文本</th></tr></thead><tbody>'+r.items.map(it=>row(it)).join('')+'</tbody></table></div></div>';
 h+='<div class="card"><h3>导出</h3><div class="flex"><button class="ghost" onclick="exp(\'json\')">JSON</button><button class="ghost" onclick="exp(\'csv\')">CSV</button><button class="ghost" onclick="exp(\'md\')">Markdown</button><button class="ghost" onclick="exp(\'html\')">HTML</button></div></div>';
 $('#out').innerHTML=h;window._items=r.items;
}
function confusionTable(cf){
 if(!cf||!cf.labels)return '';
 const L=cf.labels;let h='<div class="card"><h3>混淆矩阵（行=gold，列=pred）</h3><div class="scroll"><table><thead><tr><th>gold\\pred</th>'+L.map(p=>'<th>'+esc(p)+'</th>').join('')+'<th>missing</th></tr></thead><tbody>';
 L.forEach(g=>{h+='<tr><td><b>'+esc(g)+'</b></td>'+L.map(p=>'<td'+(g===p?' style="color:#4ad07f"':'')+'>'+((cf.matrix[g]||{})[p]||0)+'</td>').join('')+'<td class="muted">'+(cf.missing[g]||0)+'</td></tr>';});
 return h+'</tbody></table></div></div>';
}
function fourState(reg){return '<table style="margin-top:8px"><tbody>'+['保持正确','修复','退化','持续错误','未完成','预测变化','预测不变'].filter(k=>reg[k]!=null).map(k=>'<tr><td>'+k+'</td><td>'+(reg[k]||0)+'</td></tr>').join('')+'</tbody></table>';}
function row(it){const ok=it.relation_ok;const b=it.status!=='completed'?'<span class="badge b-warn">'+esc(it.status)+'</span>':(ok?'<span class="badge b-ok">✓</span>':'<span class="badge b-bad">✗</span>');const txt=((it.question||'')+' '+(it.answer||'')).slice(0,80);return '<tr class="clickable" data-id="'+esc(it.id)+'" data-err="'+(it.status!=='completed'||ok===false?1:0)+'" data-pred="'+esc(it.prediction||'')+'" onclick="detail(this)"><td>'+esc(it.id)+'</td><td>'+esc(it.status)+'</td><td>'+esc(it.reference||'')+'</td><td>'+esc(it.prediction||'')+'</td><td>'+b+'</td><td>'+esc(it.outcome||'')+'</td><td class="muted">'+esc(txt)+'</td></tr>';}
function renderSpan(r){
 const m=r.metrics,ps=r.per_sample||{};
 let h='<div class="card"><h3>Span 指标（坐标：Unicode codepoint 半开区间 [start,end)）</h3><div class="grid">'+kpi(fmt(m.precision),'precision')+kpi(fmt(m.recall),'recall')+kpi(fmt(m.f1),'F1')+kpi(m.n_rows,'rows')+kpi(fmt(m.clean_false_alarm_rate),'clean 误报率')+'</div><div class="muted" style="margin-top:6px">TP='+(m.char_tp||0)+' · FP='+(m.char_fp||0)+' · FN='+(m.char_fn||0)+' · unknown='+(m.unknown||0)+' · failed='+(m.failed||0)+'</div></div>';
 h+='<div class="card"><h3>逐样本高亮</h3><div class="flex"><select id="sfilter" onchange="sfilt()"><option value="">全部</option><option value="fp">仅 FP（误报）</option><option value="fn">仅 FN（漏检）</option><option value="clean_false">正常样本误报</option></select></div><div class="scroll"><table id="stbl"><thead><tr><th>id</th><th>status</th><th>TP/FP/FN</th><th>answer · gold(绿)/pred(橙)</th></tr></thead><tbody>'+r.gold.map(g=>{const st=ps[g.id]||{};const flags=(st.fp>0?'fp ':'')+(st.fn>0?'fn ':'')+(st.gold_status==='clean'&&st.fp>0?'clean_false ':'');return '<tr class="clickable" data-id="'+esc(g.id)+'" data-flags="'+flags+'" onclick="detail(this)"><td>'+esc(g.id)+'</td><td>'+esc((r.pred[g.id]||{}).status||'unknown')+'</td><td>'+(st.tp||0)+'/'+(st.fp||0)+'/'+(st.fn||0)+'</td><td>'+hl(g.answer,g.gold_spans,(r.pred[g.id]||{}).spans)+'</td></tr>';}).join('')+'</tbody></table></div></div>';
 h+='<div class="card"><h3>导出</h3><div class="flex"><button class="ghost" onclick="exp(\'csv\')">Span 明细 CSV</button><button class="ghost" onclick="exp(\'csv_summary\')">Span 汇总 CSV</button><button class="ghost" onclick="exp(\'json\')">JSON</button><button class="ghost" onclick="exp(\'md\')">Markdown</button><button class="ghost" onclick="exp(\'html\')">HTML</button></div></div>';
 window._span={gold:r.gold,pred:r.pred,ps:ps};return h;
}
function hl(ans,gold,pred){const cps=Array.from(ans||'');let marks=[];(gold||[]).forEach(s=>{const a=s.start!=null?s.start:s[0],b=s.end!=null?s.end:s[1];marks.push([a,b,'p']);});(pred||[]).forEach(s=>marks.push([s.start,s.end,'n']));marks.sort((x,y)=>x[0]-y[0]);let out='',pos=0;for(const[m0,m1,cls]of marks){if(m0<pos)continue;out+=esc(cps.slice(pos,m0).join(''))+'<span class="hl '+cls+'">'+esc(cps.slice(m0,m1).join(''))+'</span>';pos=m1;}out+=esc(cps.slice(pos).join(''));return out;}
function detail(tr){const id=tr.getAttribute('data-id');const nx=tr.nextElementSibling;if(nx&&nx.classList&&nx.classList.contains('detail')){nx.remove();return;}let h='';const it=(window._items||[]).find(x=>String(x.id)===String(id));const sp=window._span;if(it){h='<td colspan="7"><b>'+esc(it.id)+'</b> · status='+esc(it.status)+' · gold='+esc(it.reference||'')+' · pred='+esc(it.prediction||'')+' · ok='+it.relation_ok+'<br>Q: '+esc(it.question||'')+'<br>A: '+esc(it.answer||'')+'</td>';}else if(sp){const g=(sp.gold||[]).find(x=>String(x.id)===String(id))||{};const p=(sp.pred||{})[id]||{};const st=(sp.ps||{})[id]||{};h='<td colspan="4"><b>'+esc(id)+'</b> · status='+esc(p.status||'')+' · TP/FP/FN='+(st.tp||0)+'/'+(st.fp||0)+'/'+(st.fn||0)+'<br>answer: '+esc(g.answer||'')+'<br>gold_spans: '+esc(JSON.stringify(g.gold_spans))+'<br>pred_spans: '+esc(JSON.stringify(p.spans))+'</td>';}else{h='<td colspan="7">id='+esc(id)+'</td>';}const dr=document.createElement('tr');dr.className='detail';dr.innerHTML=h;tr.parentNode.insertBefore(dr,tr.nextSibling);}
function filt(){const q=($('#q').value||'').toLowerCase();const oe=$('#onlyErr').checked;const fp=$('#fpred')?$('#fpred').value:'';document.querySelectorAll('#tbl tbody tr').forEach(tr=>{const t=tr.textContent.toLowerCase();const show=(!q||t.includes(q))&&(!oe||tr.dataset.err==='1')&&(!fp||tr.dataset.pred===fp);tr.style.display=show?'':'none';});}
function sfilt(){const f=$('#sfilter').value;document.querySelectorAll('#stbl tbody tr').forEach(tr=>{tr.style.display=(!f||(tr.dataset.flags||'').includes(f))?'':'none';});}
async function exp(fmt2){const r=await post('/api/export',{payload:ST.last,fmt:fmt2,title:'YueJian Studio report',samples_text:ST.s,preds_text:ST.p,baseline_text:ST.b,task:ST.task,mapping:ST.map});if(!r.ok){alert(r.error);return;}download(r.filename,r.content);}

function updateRunSel(){const n=document.querySelectorAll('.runck:checked').length;const e=$('#runSel');if(e)e.textContent='已选 '+n+' 条';}
function toggleAllRuns(v){document.querySelectorAll('.runck').forEach(c=>c.checked=v);updateRunSel();}
async function batchDelRuns(){const ids=Array.from(document.querySelectorAll('.runck:checked')).map(c=>c.value);if(!ids.length){alert('请先选择记录');return;}if(!confirm('删除选中的 '+ids.length+' 条实验记录？数据集不会被删除。'))return;const r=await post('/api/history_delete',{ids:ids});if(!r.ok){alert(r.error);return;}loadStore();alert('已删除 '+r.removed+' 条');}
function downloadB64(name,b64){const bin=atob(b64);const arr=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)arr[i]=bin.charCodeAt(i);const blob=new Blob([arr],{type:'application/zip'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();}
async function histZip(id){const r=await post('/api/run_zip',{id:id,include_preds:true});if(!r.ok){alert(r.error);return;}downloadB64(r.filename,r.content);}
async function runDiff(){const a=$('#diffA').value,b=$('#diffB').value;if(!a||!b){$('#diffMsg').innerHTML='<span class="err">请选择两个数据集</span>';return;}const r=await post('/api/dataset_diff',{a:a,b:b});if(!r.ok){$('#diffMsg').innerHTML='<span class="err">'+esc(r.error)+'</span>';return;}$('#diffMsg').innerHTML='<span class="ok">+'+r.summary.added+' / -'+r.summary.deleted+' / 改'+r.summary.modified+' / 不变'+r.summary.unchanged+'</span>';
 let h='<div class="grid">'+kpi(r.summary.added,'新增样本')+kpi(r.summary.deleted,'删除样本')+kpi(r.summary.modified,'修改样本')+kpi(r.summary.unchanged,'未变化')+'</div><div class="muted" style="margin:6px 0">A SHA '+esc((r.a.sha256||'').slice(0,16))+' · B SHA '+esc((r.b.sha256||'').slice(0,16))+'</div>';
 h+='<div class="scroll"><table><thead><tr><th>类型</th><th>sample_id</th><th>字段变化</th></tr></thead><tbody>';
 r.added.forEach(x=>h+='<tr><td><span class="badge b-ok">新增</span></td><td>'+esc(x.id)+'</td><td class="muted">'+esc(JSON.stringify(x.row).slice(0,120))+'</td></tr>');
 r.deleted.forEach(x=>h+='<tr><td><span class="badge b-bad">删除</span></td><td>'+esc(x.id)+'</td><td class="muted">'+esc(JSON.stringify(x.row).slice(0,120))+'</td></tr>');
 r.modified.forEach(x=>h+='<tr><td><span class="badge b-warn">修改</span></td><td>'+esc(x.id)+'</td><td>'+x.fields.map(f=>esc(f.field)+': '+esc(JSON.stringify(f.old))+' → '+esc(JSON.stringify(f.new))).join('<br>')+'</td></tr>');
 h+='</tbody></table></div>';$('#diffOut').innerHTML=h;}
function toggleTheme(){const body=document.body;const light=!body.classList.contains('light');body.classList.toggle('light',light);try{localStorage.setItem('yj-theme',light?'light':'dark')}catch(e){}const b=$('#themeBtn');if(b)b.textContent=light?'☀️ 浅色':'🌙 深色';}
(function(){let th=null;const mt=location.search.match(/[?&]theme=(light|dark)/);if(mt)th=mt[1];else{try{th=localStorage.getItem('yj-theme')}catch(e){}}if(th==='light'){document.body.classList.add('light');const b=$('#themeBtn');if(b)b.textContent='☀️ 浅色';}})();

function renderInfTable(){const h=$('#infHistory');if(!h)return;const q=(window._infQ||'').toLowerCase();const all=window._infList||[];const list=all.filter(x=>(!q||(x.dataset_name+' '+x.adapter_id+' '+x.status).toLowerCase().includes(q)));const ps=15,max=Math.max(1,Math.ceil(list.length/ps));window._infPage=Math.min(window._infPage||1,max);const page=window._infPage;const bar='<div class="flex" style="margin-bottom:6px"><input type="text" placeholder="搜索推理历史" value="'+esc(window._infQ||'')+'" oninput="window._infQ=this.value;window._infPage=1;renderInfTable()"><span class="muted">'+list.length+' / '+all.length+'</span></div>';const pager='<div class="flex" style="margin-top:6px"><button class="ghost" onclick="if((window._infPage||1)>1){window._infPage--;renderInfTable()}">上一页</button><span class="muted">第 '+page+' / '+max+' 页</span><button class="ghost" onclick="if((window._infPage||1)<'+max+'){window._infPage++;renderInfTable()}">下一页</button></div>';h.innerHTML=bar+(list.length?'<div class="scroll"><table><thead><tr><th>时间</th><th>数据集</th><th>Adapter</th><th>覆盖</th><th>状态</th><th>操作</th></tr></thead><tbody>'+list.slice((page-1)*ps,page*ps).map(x=>'<tr><td class="muted">'+esc(x.created)+'</td><td>'+esc(x.dataset_name||'')+'</td><td>'+esc(x.adapter_id)+'</td><td>'+x.coverage+'</td><td>'+esc(x.status)+'</td><td><button class="ghost" onclick="infLoad(\''+x.inference_id+'\')">进入评测</button></td></tr>').join('')+'</tbody></table></div>'+pager:'<span class="muted">（暂无）</span>');}
async function loadSettings(){try{const s=await getj('/api/settings');$('#settingsInfo').innerHTML='<div class="grid"><div><b>版本</b><br>'+esc(s.version)+'</div><div><b>Adapter schema</b><br>'+esc(s.schema_version)+'</div><div><b>数据目录</b><br><code>'+esc(s.data_root)+'</code></div><div><b>监听</b><br>'+esc(s.bind)+'（'+(s.offline?'离线':'联网')+'）</div><div><b>ML Python</b><br>'+esc(s.model_python||'未配置（本地模型 BLOCKED）')+'</div><div><b>本地模型目录</b><br>'+esc(s.local_model_dir||'未配置')+'</div></div>';window._settings=s;}catch(e){$('#settingsInfo').textContent='加载失败：'+e;}}
async function copyDiag(){const s=window._settings||await getj('/api/settings');const txt=JSON.stringify({version:s.version,schema:s.schema_version,bind:s.bind,offline:s.offline,model_python:s.model_python,data_root:s.data_root},null,2);try{await navigator.clipboard.writeText(txt);alert('诊断信息已复制')}catch(e){alert(txt)}}
document.addEventListener('keydown',function(e){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){const el=document.querySelector('.view[style*="display: block"] input[type=text]')||$('#hq')||$('#dsSearch');if(el){e.preventDefault();el.focus();}}if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){const b=$('#btnRun');if(b&&b.offsetParent!==null){e.preventDefault();b.click();}}if(e.key==='Escape'){closeModal();}if(e.altKey&&/^[1-6]$/.test(e.key)){const vs=['home','work','data','hist','infer','settings'];show(vs[+e.key-1]);}});
async function loadStore(){try{const s=await getj('/api/store');if(s.ok){window._store=s;renderHome(s);renderDs(s);renderHist(s);}}catch(e){}}
function renderHome(s){const nd=s.datasets.length,nr=s.runs.length,lr=s.runs[0];const hs=$('#homeStats');if(hs)hs.innerHTML='<div class="kpi"><div class="v">'+nd+'</div><div class="l">数据集</div></div><div class="kpi"><div class="v">'+nr+'</div><div class="l">运行次数</div></div>'+(lr?'<div class="kpi"><div class="v">'+esc(lr.task)+'</div><div class="l">最近任务</div></div><div class="kpi"><div class="v">'+esc(lr.status||'')+'</div><div class="l">最近状态</div></div>':'');const hd=$('#homeDs');if(hd)hd.innerHTML=s.datasets.slice(0,5).map(d=>'<div class="clickable" onclick="show(\'data\')">'+esc(d.name)+' · v'+(d.version||1)+' · '+(d.samples_count||'?')+' 行</div>').join('')||'（暂无）';const hr=$('#homeRuns');if(hr)hr.innerHTML=s.runs.slice(0,5).map(r=>'<div class="clickable" onclick="show(\'hist\')">'+esc(r.ts||'')+' · '+esc(r.task||'')+' · '+esc(JSON.stringify(r.metrics||{}))+'</div>').join('')||'（暂无）';}
function renderDs(s){const dt=$('#dsTable');const opt=$('#hds');if(opt){const cur=opt.value;opt.innerHTML='<option value="">全部数据集</option>'+s.datasets.map(d=>'<option value="'+esc(d.id)+'">'+esc(d.name)+'</option>').join('');opt.value=cur;}
 const da=$('#diffA'),db=$('#diffB');if(da){const ca=da.value,cb=db.value;const opts=s.datasets.map(d=>'<option value="'+esc(d.id)+'">'+esc(d.name)+' v'+(d.version||1)+'</option>').join('');da.innerHTML=opts;db.innerHTML=opts;if(ca)da.value=ca;if(cb)db.value=cb;}
 if(!dt)return;const q=(window._dsQ||'').toLowerCase(),tk=window._dsTask||'';const all=s.datasets||[];const filtered=all.filter(d=>(!q||(d.name+' '+(d.source||'')+' '+(d.sha256||'')).toLowerCase().includes(q))&&(!tk||d.task===tk));const ps=15;const max=Math.max(1,Math.ceil(filtered.length/ps));window._dsPage=Math.min(window._dsPage||1,max);const page=window._dsPage;
 const bar='<div class="flex" style="margin-bottom:6px"><input type="text" id="dsSearch" placeholder="搜索数据集" value="'+esc(window._dsQ||'')+'" oninput="window._dsQ=this.value;window._dsPage=1;renderDs(window._store)"><select id="dsTaskF" onchange="window._dsTask=this.value;window._dsPage=1;renderDs(window._store)"><option value="">全部任务</option><option value="classification"'+(tk==='classification'?' selected':'')+'>classification</option><option value="span"'+(tk==='span'?' selected':'')+'>span</option></select><span class="muted">'+filtered.length+' / '+all.length+'</span></div>';
 const pager='<div class="flex" style="margin-top:6px"><button class="ghost" onclick="if((window._dsPage||1)>1){window._dsPage--;renderDs(window._store)}">上一页</button><span class="muted">第 '+page+' / '+max+' 页</span><button class="ghost" onclick="if((window._dsPage||1)<'+max+'){window._dsPage++;renderDs(window._store)}">下一页</button></div>';
 dt.innerHTML=bar+(filtered.length?'<div class="scroll"><table><thead><tr><th>名称</th><th>任务</th><th>版本</th><th>样本</th><th>SHA256</th><th>来源</th><th>创建</th><th>操作</th></tr></thead><tbody>'+filtered.slice((page-1)*ps,page*ps).map(d=>'<tr><td>'+esc(d.name)+'</td><td>'+esc(d.task)+'</td><td>v'+(d.version||1)+'</td><td>'+(d.samples_count||'')+'</td><td class="muted">'+esc((d.sha256||'').slice(0,12))+'</td><td>'+esc(d.source||'')+'</td><td class="muted">'+esc(d.created||'')+'</td><td><button class="ghost" onclick="dsPreview(\''+d.id+'\')">预览</button> <button class="ghost" onclick="loadDs(\''+d.id+'\')">打开</button> <button class="ghost" onclick="copyDs(\''+d.id+'\')">复制版本</button> <button class="danger" onclick="delDs(\''+d.id+'\')">删除</button></td></tr>').join('')+'</tbody></table></div>'+pager:'<span class="muted">（没有符合条件的数据集）</span>');}
async function dsPreview(id){const r=await post('/api/dataset_preview',{id:id});if(!r.ok){alert(r.error);return;}const cols=r.columns.slice(0,8);$('#dsPreview').innerHTML='<div><b>'+esc(r.meta.name)+'</b> · v'+(r.meta.version||1)+' · '+r.count+' 行 · SHA '+esc((r.meta.sha256||'').slice(0,16))+'</div><div class="scroll"><table><thead><tr>'+cols.map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+r.preview.map(row=>'<tr>'+cols.map(c=>'<td>'+esc(typeof row[c]==='object'?JSON.stringify(row[c]):row[c])+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';}
async function loadDs(id){const r=await post('/api/dataset_load',{id:id});if(!r.ok){alert(r.error);return;}ST.s=r.samples_text;ST.p=r.preds_text||'';ST.b=r.baseline_text||'';ST.task=r.task;ST.ds=id;document.querySelector('#task').value=r.task;await inspectText();show('work');}
async function copyDs(id){const r=await post('/api/dataset_copy',{id:id});if(!r.ok){alert(r.error);return;}loadStore();alert('已复制为 '+r.dataset.name+'（v'+r.dataset.version+'）');}
async function delDs(id){let force=false;const r1=await post('/api/dataset_delete',{id:id});if(!r1.ok&&r1.need_force){if(!confirm(r1.error+'\n仍要删除数据集（历史实验保留，原始上传保留）？'))return;force=true;}else if(!r1.ok){alert(r1.error);return;}else if(!confirm('删除该数据集？（历史实验与原始上传不受影响）'))return;const r2=await post('/api/dataset_delete',{id:id,force:force});if(!r2.ok){alert(r2.error);return;}if(ST.ds===id)ST.ds=null;loadStore();}
function renderHist(s){const rt=$('#runTable');if(!rt)return;const runs=s.runs||[];window._histRuns=runs;const ps=15;const max=Math.max(1,Math.ceil(runs.length/ps));window._histPage=Math.min(window._histPage||1,max);const page=window._histPage;
 const pager='<div class="flex" style="margin-top:6px"><button class="ghost" onclick="if((window._histPage||1)>1){window._histPage--;renderHist({runs:window._histRuns})}">上一页</button><span class="muted">第 '+page+' / '+max+' 页 · 共 '+runs.length+' 条</span><button class="ghost" onclick="if((window._histPage||1)<'+max+'){window._histPage++;renderHist({runs:window._histRuns})}">下一页</button></div>';
 rt.innerHTML=runs.length?'<div class="flex" style="margin-bottom:6px"><label><input type="checkbox" id="runAll" onchange="toggleAllRuns(this.checked)"> 全选</label><button class="danger" id="btnBatchDel" onclick="batchDelRuns()">删除选中</button><span id="runSel" class="muted">已选 0</span></div><div class="scroll"><table><thead><tr><th></th><th>时间</th><th>任务</th><th>数据集</th><th>n</th><th>指标</th><th>状态</th><th>操作</th></tr></thead><tbody>'+runs.slice((page-1)*ps,page*ps).map(r=>'<tr><td><input type="checkbox" class="runck" value="'+esc(r.id)+'" onchange="updateRunSel()"></td><td class="muted">'+esc(r.ts||'')+'</td><td>'+esc(r.task||'')+'</td><td>'+esc(r.dataset_name||r.dataset_id||'')+'</td><td>'+(r.n_samples||'')+'</td><td class="muted">'+esc(JSON.stringify(r.metrics||{}))+'</td><td>'+esc(r.status||'')+'</td><td><button class="ghost" onclick="runDetail(\''+r.id+'\')">详情</button> <button class="ghost" onclick="histCopy(\''+r.id+'\')">复制配置</button> <button class="ghost" onclick="histRerun(\''+r.id+'\')">重跑</button> <button class="ghost" onclick="histZip(\''+r.id+'\')">导出 ZIP</button> <button class="danger" onclick="histDel(\''+r.id+'\')">删除</button></td></tr>').join('')+'</tbody></table></div>'+pager:'<span class="muted">（还没有运行记录）</span>';}
async function searchHist(){const q=$('#hq').value||'';const r=await post('/api/history_search',{q:q,task:$('#htask').value,dataset_id:$('#hds').value,status:$('#hstatus').value,date_from:$('#hfrom').value,date_to:$('#hto').value});if(!r.ok){alert(r.error);return;}renderHist({runs:r.runs,datasets:(window._store||{}).datasets||[]});}
async function histDel(id){if(!confirm('删除这条实验记录？'))return;const r=await post('/api/history_delete',{id:id});if(!r.ok){alert(r.error);return;}loadStore();}
async function histCopy(id){const r=await post('/api/history_copy',{id:id});if(!r.ok){alert(r.error);return;}ST.task=r.task||ST.task;if(r.dataset_id){const d=await post('/api/dataset_load',{id:r.dataset_id});if(d.ok){ST.s=d.samples_text;ST.p=d.preds_text||'';ST.b=d.baseline_text||'';ST.task=d.task;ST.ds=r.dataset_id;document.querySelector('#task').value=d.task;await inspectText();}}show('work');alert('已载入该实验配置，可直接点运行。');}
async function histRerun(id){const r=await post('/api/history_rerun',{id:id});if(!r.ok){alert(r.error);return;}ST.last=r;show('work');render(r,false);if(r.run)loadStore();}
async function runDetail(id){const s=window._store||{runs:[]};const run=(s.runs||[]).find(x=>x.id===id);if(!run){return;}openModal('<h3>实验详情</h3><pre style="white-space:pre-wrap">'+esc(JSON.stringify(run,null,2))+'</pre>');}
function openModal(html){$('#modalBody').innerHTML=html;$('#modal').style.display='flex';}
function closeModal(){$('#modal').style.display='none';}
async function clearHist(){if(!confirm('清空全部运行历史？数据集不会被删除。'))return;const r=await post('/api/history_clear',{confirm:true});if(!r.ok){alert(r.error);return;}loadStore();}
async function dlTpl(){const t=await getj('/api/templates');const task=document.querySelector('#task').value;const p=t[task];download('samples_template.jsonl',p.samples);download('preds_template.jsonl',p.preds);}
document.querySelector('#btnInspect').onclick=inspect;
document.querySelector('#btnRun').onclick=()=>run(false);
document.querySelector('#btnCompare').onclick=()=>run(true);
document.querySelector('#btnCancel').onclick=cancelJob;
document.querySelector('#btnValidate').onclick=validateData;
document.querySelector('#btnDlErr').onclick=dlErrors;
document.querySelector('#btnSaveDs2').onclick=saveDs2;
document.querySelector('#btnTpl').onclick=dlTpl;
document.querySelector('#btnSearchHist').onclick=searchHist;
document.querySelector('#btnClearHist').onclick=clearHist;
document.querySelector('#btnAdapterTest').onclick=adapterTest;
document.querySelector('#btnInferRun').onclick=inferRun;
document.querySelector('#btnInferCancel').onclick=inferCancel;
document.querySelector('#btnDiff').onclick=runDiff;
document.querySelector('#btnCopyDiag').onclick=copyDiag;

let INF={adapters:[],job:null,last:null};
async function loadInfer(){
 const a=await getj('/api/adapters');INF.adapters=a.adapters||[];window._modelPython=a.model_python||'';
 const ac=$('#adapterCards');ac.innerHTML=INF.adapters.map(x=>'<div class="task"><h4>'+esc(x.display_name)+' <span class="badge '+(x.status==='ready'?'b-ok':(x.status==='preview_only'?'b-warn':'b-bad'))+'">'+esc(x.status)+'</span></h4><div class="meta">'+esc(x.adapter_id)+' · '+(x.is_model?'真实模型':'非模型基线')+'<br>'+esc(x.status_detail||'')+'</div>'+(x.fix?'<div class="meta">修复：'+esc(x.fix)+'</div>':'')+'</div>').join('');
 const sel=$('#infAdapter');const cur=sel.value;sel.innerHTML=INF.adapters.map(x=>'<option value="'+esc(x.adapter_id)+'">'+esc(x.display_name)+' ('+x.status+')</option>').join('');if(cur)sel.value=cur;infFields();
 const st=await getj('/api/store');const ds=$('#infDs');const cd=ds.value;ds.innerHTML='<option value="">（选择已保存数据集）</option>'+(st.datasets||[]).map(d=>'<option value="'+esc(d.id)+'">'+esc(d.name)+' v'+(d.version||1)+' · '+(d.samples_count||'')+'行</option>').join('');if(cd)ds.value=cd;
 const il=await getj('/api/inference_list');window._infList=il.inferences||[];window._infPage=1;renderInfTable();
}
function infFields(){const id=$('#infAdapter').value;const c=$('#infCfg');let h='';
 if(id==='local-hf'){h='<div class="row"><label>本地模型目录</label><input type="text" id="cfgModelDir" placeholder="D:\\models\\my-model"></div><div class="row"><label>max_length</label><input type="text" id="cfgMaxLen" value="512"></div>';}
 else if(id==='local-hf-span'){h='<div class="row"><label>本地模型目录</label><input type="text" id="cfgModelDir"></div><div class="row"><label>自定义代码目录(可选)</label><input type="text" id="cfgCodeDir"></div><div class="row"><label>阈值</label><input type="text" id="cfgThreshold" value="0.5"></div>';}
 else if(id==='openai-compatible'){h='<div class="row"><label>base_url</label><input type="text" id="cfgBaseUrl" placeholder="https://host/v1"></div><div class="row"><label>model</label><input type="text" id="cfgModel"></div><div class="row"><label>密钥环境变量名</label><input type="text" id="cfgKeyEnv" placeholder="MY_API_KEY"></div>';}
 else {h='<div class="muted">词面基线无需配置；它不是训练模型，仅用于验证流程。</div>';}
 c.innerHTML=h;
}
function infConfig(){const id=$('#infAdapter').value;const g=x=>{const e=document.getElementById(x);return e?e.value:'';};
 if(id==='local-hf')return{model_dir:g('cfgModelDir'),max_length:+g('cfgMaxLen')||512};
 if(id==='local-hf-span')return{model_dir:g('cfgModelDir'),code_dir:g('cfgCodeDir'),threshold:+g('cfgThreshold')||0.5};
 if(id==='openai-compatible')return{base_url:g('cfgBaseUrl'),model:g('cfgModel'),api_key_env:g('cfgKeyEnv')};
 return{};}
async function adapterTest(){const id=$('#infAdapter').value;const r=await post('/api/adapter_test',{adapter_id:id,config:infConfig()});$('#infMsg').innerHTML=r.ok?'<span class="ok">✓ '+esc(r.status||'ready')+'</span>':'<span class="err">✗ '+esc(r.status||'')+' '+esc(r.detail&&JSON.stringify(r.detail)||r.error||'')+'</span>';}
async function inferRun(){
 const did=$('#infDs').value;if(!did){$('#infMsg').innerHTML='<span class="err">请选择一个已保存数据集</span>';return;}
 $('#infMsg').textContent='推理中…';$('#btnInferRun').disabled=true;$('#btnInferCancel').style.display='inline-block';
 const body={dataset_id:did,adapter_id:$('#infAdapter').value,task:$('#infTask').value,config:infConfig(),model_python:$('#infPy').value||window._modelPython||''};
 const r=await post('/api/infer_start',body);
 if(!r.ok){$('#infMsg').innerHTML='<span class="err">'+esc(r.error)+'</span>';$('#btnInferRun').disabled=false;return;}
 INF.job=r.job_id;await pollInfer(r.job_id);
}
async function pollInfer(id){
 for(let i=0;i<20000;i++){const s=await post('/api/job_status',{id:id});const p=s.progress||{};const pct=p.total?Math.round(100*p.processed/p.total):0;$('#infBar').style.width=pct+'%';$('#infProg').textContent='阶段：'+(p.stage||'')+' · '+p.processed+'/'+(p.total||'?')+' · 失败 '+p.errors;
  if(s.status==='done'){INF.last=s.result;renderInfer(s.result);$('#infMsg').textContent='完成';loadInfer();break;}
  if(s.status==='error'){$('#infMsg').innerHTML='<span class="err">失败：'+esc(s.error||'')+'</span>';$('#infProg').textContent=(s.log||[]).join(' | ');break;}
  if(s.status==='cancelled'){$('#infMsg').textContent='已取消';break;}
  await sleep(200);}
 $('#btnInferRun').disabled=false;$('#btnInferCancel').style.display='none';
}
function renderInfer(res){const m=res.inference;const c=$('#infResultCard');c.style.display='block';$('#infResult').innerHTML='<div class="grid">'+kpi(m.coverage,'ID 覆盖率')+kpi(m.completed,'成功')+kpi(m.failed,'失败')+kpi(m.elapsed_sec+'s','耗时')+'</div><div class="muted" style="margin-top:6px">adapter='+esc(m.adapter_id)+' · 权重 SHA='+esc((m.adapter.weights_sha256||'').slice(0,16)||'N/A')+' · 预测 SHA='+esc((m.preds_sha256||'').slice(0,16))+'</div><div class="flex" style="margin-top:8px"><button class="ghost" onclick="infDl(\''+m.inference_id+'\',\'preds\')">下载预测</button><button class="ghost" onclick="infDl(\''+m.inference_id+'\',\'failed\')">下载失败样本</button><button onclick="infLoad(\''+m.inference_id+'\')">进入评测 →</button></div>';}
async function infDl(id,which){const r=await post('/api/inference_download',{id:id,which:which});if(!r.ok){alert(r.error);return;}download(r.filename,r.content);}
async function infLoad(id){const r=await post('/api/inference_load',{id:id});if(!r.ok){alert(r.error);return;}ST.s=r.samples_text;ST.p=r.preds_text;ST.b='';ST.task=r.task;ST.ds=r.meta.dataset_id||null;document.querySelector('#task').value=r.task;await inspectText();show('work');}
async function inferCancel(){if(INF.job)await post('/api/job_cancel',{id:INF.job});$('#infMsg').textContent='取消中…';}

loadStore();
(function(){const m=location.search.match(/[?&]view=([^&]+)/);if(m)show(decodeURIComponent(m[1]));})();
(function(){try{document.body.dataset.vw=window.innerWidth;document.body.dataset.sw=document.documentElement.scrollWidth;}catch(e){}})();
if(location.search.indexOf('selftest')>=0){(async()=>{try{
 const d=await getj('/api/demo');ST.s=d.samples_text;ST.p=d.preds_text;ST.task=d.task;document.querySelector('#task').value=d.task;
 await run(false);
 const m=(ST.last&&ST.last.metrics)||{};const rows=document.querySelectorAll('#out table tbody tr').length;const hlN=(function(){const S=window._span||{};let n=0;(S.gold||[]).forEach(function(g){n+=((g.gold_spans||[]).length)});Object.values(S.pred||{}).forEach(function(p){n+=((p.spans||[]).length)});return n;})();
 let dlen=0;try{const first=(window._items&&window._items[0])||(window._span&&window._span.gold[0])||{id:'x'};const fake={getAttribute:()=>String(first.id),nextElementSibling:null,parentNode:{insertBefore:(dr)=>{window.__d=dr.innerHTML;}}};detail(fake);dlen=(window.__d||'').length;}catch(e){}
 document.getElementById('selftest').textContent='SELFTEST '+JSON.stringify({ok:!!ST.last,task:ST.task,f1:m.f1,n_rows:m.n_rows,rows:rows,hl:hlN,detail:dlen});
}catch(e){document.getElementById('selftest').textContent='SELFTEST_ERR '+(e&&e.message||e);}})();}
</script></body></html>'''
