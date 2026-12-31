# -*- coding: utf-8 -*-
"""YueJian Agent Studio single-page UI (embedded by agent.studio_server)."""

STUDIO_HTML = r'''<!doctype html>
<html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>YueJian Agent Studio</title>
<style>
:root{--bg:#0d141c;--panel:#141f2b;--panel2:#1a2837;--fg:#e8f0f7;--mut:#8da3b8;--line:#27394a;--acc:#38bdf8;--ok:#34d399;--warn:#fbbf24;--bad:#fb7185;--gold:#facc15;--pred:#fb923c;--surface-page:#0d141c;--surface-card:#141f2b;--surface-raised:#1a2837;--surface-input:#111c27;--surface-hover:#22364a;--text-primary:#e8f0f7;--text-secondary:#b7c7d6;--text-muted:#8da3b8;--border-subtle:#27394a;--border-strong:#3b5066;--accent:#38bdf8;--accent-contrast:#00131f;--accent-text:#7dd3fc;--success:#34d399;--warning:#fbbf24;--danger:#fb7185;--focus-ring:#38bdf8;--shadow:0 8px 24px #0006;--radius-sm:7px;--radius-md:10px;--radius-lg:14px}
body.light{--bg:#f4f7fb;--panel:#fff;--panel2:#eef3f9;--fg:#14202c;--mut:#5b6b7c;--line:#d7e0ea;--acc:#0369a1;--ok:#047857;--warn:#b45309;--bad:#be123c;--gold:#a16207;--pred:#c2410c;--surface-page:#f4f7fb;--surface-card:#fff;--surface-raised:#fff;--surface-input:#fff;--surface-hover:#eef6ff;--text-primary:#14202c;--text-secondary:#425466;--text-muted:#5b6b7c;--border-subtle:#d7e0ea;--border-strong:#b8c7d8;--accent:#0369a1;--accent-contrast:#ffffff;--accent-text:#075985;--success:#047857;--warning:#b45309;--danger:#be123c;--focus-ring:#0369a1;--shadow:0 8px 24px #0f172a1f;--radius-sm:7px;--radius-md:10px;--radius-lg:14px}
*{box-sizing:border-box}html,body{max-width:100%}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.55 system-ui,"Segoe UI","Microsoft YaHei",sans-serif}
header{position:sticky;top:0;z-index:5;display:flex;gap:12px;align-items:center;padding:12px 20px;background:var(--panel);border-bottom:1px solid var(--line);flex-wrap:wrap}
header .brand{font-weight:700;font-size:17px;letter-spacing:.2px}header .sub{color:var(--mut);font-size:12px}
header .grow{flex:1}button{font:inherit;border:1px solid var(--line);background:var(--panel2);color:var(--fg);border-radius:8px;padding:7px 12px;cursor:pointer}
button.primary{background:var(--acc);color:#00131f;border-color:var(--acc);font-weight:700}button.ghost{background:transparent}button:disabled{opacity:.45;cursor:not-allowed}
button.danger{color:var(--bad);border-color:var(--bad)}input,select,textarea{font:inherit;background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:8px;padding:8px 10px;width:100%}
main{max-width:1380px;margin:0 auto;padding:20px;display:grid;grid-template-columns:minmax(0,1.4fr) minmax(340px,.8fr);gap:18px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px;box-shadow:0 8px 24px #0003}
.card h3{margin:0 0 12px;font-size:15px}.muted{color:var(--mut)}.tiny{font-size:12px}
.row{display:flex;gap:10px;flex-wrap:wrap}.row>*{flex:1;min-width:150px}.col{display:grid;gap:12px}
label{font-size:12px;color:var(--mut);display:block;margin:0 0 4px}
.badge{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:2px 8px;font-size:12px;color:var(--mut)}
.badge.ok{color:var(--ok);border-color:var(--ok)}.badge.warn{color:var(--warn);border-color:var(--warn)}.badge.bad{color:var(--bad);border-color:var(--bad)}
.steps{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}.step{border:1px solid var(--line);border-radius:999px;padding:4px 10px;font-size:12px;color:var(--mut)}
.step.done{color:var(--ok);border-color:var(--ok)}.step.running{color:var(--acc);border-color:var(--acc)}.step.failed{color:var(--bad);border-color:var(--bad)}
progress{width:100%;height:8px;accent-color:var(--acc)}
pre{white-space:pre-wrap;word-break:break-word;background:var(--panel2);padding:12px;border-radius:10px;max-height:360px;overflow:auto;font:12px/1.5 ui-monospace,Consolas,monospace}
table{width:100%;border-collapse:collapse;font-size:12px}th,td{text-align:left;padding:6px;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--mut);font-weight:500}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:8px}.kpi{background:var(--panel2);border-radius:10px;padding:10px}.kpi b{font-size:18px;display:block}.kpi span{font-size:11px;color:var(--mut)}
.bar{height:10px;background:var(--panel2);border-radius:99px;overflow:hidden;margin:3px 0 8px}.bar i{display:block;height:100%;background:var(--acc)}
mark.hl{padding:0 1px;border-radius:3px}.hl.gold{background:color-mix(in srgb,var(--gold) 55%,transparent);color:var(--fg)}.hl.pred{background:color-mix(in srgb,var(--pred) 55%,transparent);color:var(--fg)}.hl.both{background:linear-gradient(90deg,var(--gold) 50%,var(--pred) 50%);color:var(--fg)}
.scroll{max-height:380px;overflow:auto}.notice{padding:10px;border:1px solid var(--line);border-radius:10px;background:var(--panel2);color:var(--mut)}
.pagenav{display:flex;gap:4px;flex-wrap:wrap;padding:8px 20px;background:var(--panel);border-bottom:1px solid var(--line)}
.pagenav button{border:none;background:transparent;color:var(--mut);padding:6px 9px}.pagenav button.active{color:var(--acc);border-bottom:2px solid var(--acc);border-radius:0}
.page{display:none;min-width:0;width:100%;max-width:100%}.page.active{display:grid;min-width:0}
.page>.card,.page>.yj-card,.page>.p14-card,.page>.p14-card{min-width:0;max-width:100%}
.planner-details{position:relative}.planner-details summary{list-style:none;cursor:pointer;border:1px solid var(--line);border-radius:8px;padding:6px 10px;font-size:12px;color:var(--mut)}
.planner-details summary::-webkit-details-marker{display:none}.planner-body{position:absolute;right:0;top:40px;z-index:30;background:var(--panel);border:1px solid var(--border-strong,var(--line));border-radius:10px;padding:8px;display:flex;gap:6px;align-items:center;flex-wrap:wrap;min-width:360px;box-shadow:var(--shadow,0 8px 24px #0006)}
.planner-body select{max-width:190px;font-size:12px;padding:5px 8px}.planner-body .badge{white-space:nowrap}
@media(max-width:900px){main{grid-template-columns:1fr}}
.hero-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin-top:14px}
.mode-card{cursor:pointer;background:linear-gradient(160deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:16px;padding:18px;transition:transform .15s,border-color .15s}
.mode-card:hover{transform:translateY(-2px);border-color:var(--acc)}
.mode-card .mode-icon{font-size:26px}.mode-card h3{margin:8px 0 4px;font-size:18px}.mode-card p{margin:0;color:var(--mut);font-size:13px;min-height:38px}
.mode-card .mode-tag{display:inline-block;margin-top:10px;font-size:12px;color:var(--acc)}
.prof-strip{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.prof-strip button{font-size:12px}
.mode-banner{display:none;background:color-mix(in srgb,var(--acc) 12%,var(--panel));border:1px solid var(--acc);border-radius:10px;padding:10px 12px;margin-bottom:12px}
</style></head><body>
<header>
 <div><div class="brand">🐟 YueJian Agent Studio</div><div class="sub">自然语言 → 计划审批 → 真实评测 → 诊断报告 · 全本地 127.0.0.1</div></div>
 <div class="grow"></div>
 <details id="plannerDetails" class="planner-details"><summary>规划器设置</summary><div class="planner-body"><select id="plannerSel" title="规划器模式"><option value="auto">自动（简单规则，复杂 LLM）</option><option value="rule">规则（离线）</option><option value="local_llm">本地 LLM</option><option value="compatible_api">兼容 API（需授权）</option><option value="llm">LLM（兼容旧）</option></select>
 <button class="ghost" onclick="testPlanner()">测试规划器</button><span id="plannerTestMsg" class="badge warn">未测试</span>
 <span id="plannerBadge" class="badge">planner</span></div></details>
 <button class="ghost" onclick="toggleTheme()" aria-label="切换深浅色">🌓 主题</button>
</header>
<nav class="pagenav" id="pagenav">
 <button data-page="home" class="active" onclick="showPage('home')">首页</button>
 <button data-page="agent" onclick="showPage('agent')">Agent 对话</button>
 <button data-page="datasets" onclick="showPage('datasets')">数据集</button>
 <button data-page="models" onclick="showPage('models')">模型</button>
 <button data-page="plan" onclick="showPage('plan')">计划审批</button>
 <button data-page="running" onclick="showPage('running')">运行状态</button>
 <button data-page="results" onclick="showPage('results')">评测结果</button>
 <button data-page="compare" onclick="showPage('compare')">模型对比</button>
 <button data-page="errors" onclick="showPage('errors')">错误复核</button>
 <button data-page="memory" onclick="showPage('memory')">实验记忆</button>
 <button data-page="export" onclick="showPage('export')">报告导出</button>
 <button data-page="plugins" onclick="showPage('plugins')">插件管理</button>
 <button data-page="wizard" onclick="showPage('wizard')">任务向导</button>
 <button data-page="settings" onclick="showPage('settings')">设置/帮助</button>
</nav>
<section id="page-home" class="page active" style="max-width:1380px;margin:0 auto;padding:20px">
 <div class="card"><h3>🐟 YueJian Studio · 三个核心入口</h3><p class="muted">模型诊断、数据诊断、可靠性评测。所有结果来自真实运行产物；没有指标不补造。普通用户无需编辑 JSON。</p>
 <div class="hero-grid">
  <article class="mode-card" onclick="openProductMode('model_diagnosis')"><div class="mode-icon">🧠</div><h3>模型诊断</h3><p>逐样本分析、多模型净收益、高置信错误、薄弱场景挖掘与优化建议。</p><span class="mode-tag">选择模型与数据集 → 进入诊断</span></article>
  <article class="mode-card" onclick="openProductMode('data_diagnosis')"><div class="mode-icon">🧹</div><h3>数据诊断</h3><p>重复检测、训练测试污染、标签冲突、来源追踪、人工复核队列与数据版本。</p><span class="mode-tag">选择数据集 → 开始体检</span></article>
  <article class="mode-card" onclick="openProductMode('reliability')"><div class="mode-icon">🔎</div><h3>可靠性评测</h3><p>声明级证据比较、字符级疑点定位、RAG 错误归类与文本鲁棒性测试。</p><span class="mode-tag">选择任务 → 进入评测</span></article>
 </div>
 <div class="row" style="margin-top:14px"><button class="primary" onclick="showPage('agent')">开始一次评测</button><button class="ghost" onclick="showPage('datasets')">导入数据</button><button class="ghost" onclick="showPage('memory')">最近项目</button></div></div>
 <div class="card" style="margin-top:14px"><h3>专业工具</h3><p class="muted tiny">保留工业异常检测、点云匹配、校准/服务管线和其他专业入口；不增加无实际需求的页面。</p>
 <div class="prof-strip"><button class="ghost" onclick="openProfessionalTool('image')">工业图像异常检测</button><button class="ghost" onclick="openProfessionalTool('pointcloud')">点云匹配</button><button class="ghost" onclick="openProfessionalTool('service')">校准/服务管线</button><button class="ghost" onclick="showPage('plugins')">插件管理</button><button class="ghost" onclick="showPage('wizard')">任务向导</button></div></div>
</section>
<div id="productModeBanner" class="mode-banner" style="max-width:1380px;margin:12px auto 0;padding:10px 12px"></div>
<main id="page-agent" class="page">
 <div class="col">
  <section class="card">
   <h3>① 描述任务</h3>
   <label for="nl">自然语言（例如：用 g25 在 dev2 上做三态评测，并诊断 supports 错误）</label>
   <textarea id="nl" rows="3" placeholder="用 g25 在 dev2 上做三态评测，并诊断 supports 错误"></textarea>
   <div class="row" style="margin-top:10px">
    <div><label>模型（可选，覆盖文本解析）</label><select id="modelSel"><option value="">自动/按文本</option></select></div>
    <div><label>数据集（可选）</label><select id="datasetSel"><option value="">自动/按文本</option></select></div>
    <div><label>任务类型</label><select id="taskSel"><option value="">自动</option><option value="relation_eval">关系三态</option><option value="span_eval">字符级 Span</option><option value="data_quality">数据质量</option></select></div>
   </div>
   <div id="modelInfo" class="notice tiny" style="margin-top:8px">选择模型后显示本地配置（路径只在本机展示）。</div>
   <div class="row" style="margin-top:10px"><button class="primary" id="btnPlan" onclick="makePlan()">生成计划（不执行）</button><span id="msg" class="muted tiny"></span></div>
  </section>
  <section class="card">
   <h3>② 审阅计划并批准</h3>
   <div id="planBox" class="notice">尚未生成计划。生成后这里显示结构化 TaskSpec、步骤依赖、数据质量与安全提示。</div>
   <div id="planActions" style="display:none;margin-top:10px">
    <label><input type="checkbox" id="approve" onchange="document.getElementById('btnRun').disabled=!this.checked"> 我已审阅计划，批准执行（会调用真实评测引擎）</label>
    <div class="row" style="margin-top:8px"><div><label>运行名称（可选）</label><input id="runName" placeholder="例如 g25-dev2-p4"></div><button class="primary" id="btnRun" disabled onclick="startRun()">批准并运行</button></div>
   </div>
  </section>
  <section class="card">
   <h3>③ 工具进度与实时状态</h3>
   <div class="steps" id="steps"><span class="step">preflight</span><span class="step">eval</span><span class="step">diagnose</span><span class="step">report</span><span class="step">acceptance</span></div>
   <progress id="prog" value="0" max="100"></progress><div id="jobMsg" class="muted tiny" style="margin-top:6px">等待运行</div>
   <div class="row" style="margin-top:8px"><button id="btnPause" class="ghost" onclick="control('pause')" disabled>暂停</button><button id="btnCancel" class="danger" onclick="control('cancel')" disabled>取消</button><button id="btnResume" class="ghost" onclick="resumeRun()" disabled>恢复</button></div>
   <pre id="logBox">（实时日志将在这里显示）</pre>
  </section>
  <section class="card">
   <h3>④ 指标与逐样本高亮</h3>
   <div id="resultBox" class="notice">运行完成后显示真实指标、混淆和 Span 高亮。</div>
  </section>
 </div>
 <div class="col">
  <section class="card"><h3>运行历史</h3><div id="histBox" class="muted tiny">加载中…</div><div class="row" style="margin-top:8px"><button class="ghost" onclick="loadHistory()">刷新</button></div></section>
  <section class="card"><h3>报告导出</h3><div class="row"><button class="ghost" onclick="exportReport('md')" disabled id="btnMd">Markdown</button><button class="ghost" onclick="exportReport('json')" disabled id="btnJson">JSON</button></div><div class="muted tiny" style="margin-top:8px">导出只包含当前 job 的真实产物；没有指标不会补造。</div></section>
  <section class="card"><h3>安全与边界</h3><div class="muted tiny">仅 127.0.0.1；模型/数据来自本地 Git 忽略配置；执行器校验真实路径、符号链接、任务类型、权重 SHA 与授权；不训练、不删除数据、不自动发布。</div></section>
 </div>
</main>
<section id="page-datasets" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>数据集管理与导入</h3><p class="muted tiny">字段映射、任务兼容性、证据/字符跨度/参考字段由真实样例检测；不静默改金标。</p><div id="datasetList" class="notice">加载中…</div><div class="row" style="margin-top:10px"><input id="dsAlias" placeholder="别名，如 my_data"><input id="dsPath" placeholder="本地 JSONL/CSV 路径"><button class="ghost" onclick="connectDataset()">登记数据集</button></div></div>
<div class="card" style="margin-top:14px"><h3>数据诊断</h3><p class="muted tiny">重复、污染、标签冲突、来源与人工复核队列；只读原数据并生成版本清单。</p><div class="row"><div><label>数据集别名/路径</label><input id="dataDiagDataset" placeholder="例如 dev2 或本地 jsonl"></div><div><label>训练集（可选，做污染审计）</label><input id="dataDiagTrain" placeholder="本地 train.jsonl"></div></div><div class="row" style="margin-top:8px"><button class="primary" onclick="runDataDiagnostics()">开始数据诊断</button><button class="ghost" onclick="loadDataVersions()">刷新版本</button></div><div id="dataDiagBox" class="notice" style="margin-top:10px">等待诊断…</div><div id="dataVersionBox" class="notice tiny" style="margin-top:8px"></div></div></section>
<section id="page-models" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>模型管理与连接</h3><p class="muted tiny">只登记 allowed_roots 下的本地路径；不保存密钥。</p><div id="modelList" class="notice">加载中…</div><div class="row" style="margin-top:10px"><input id="mAlias" placeholder="别名"><input id="mPath" placeholder="本地模型目录"><select id="mTask"><option value="relation_eval">三态关系</option><option value="span_eval">Span</option></select><button class="ghost" onclick="connectModel()">登记模型</button></div></div></section>
<section id="page-plan" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>计划与审批</h3><p class="muted">请在 Agent 对话页生成计划；这里展示原始/校验后/执行计划差异和审批状态。</p><pre id="planPageBox">尚无计划</pre></div></section>
<section id="page-running" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>实时运行状态</h3><div id="runningBox" class="notice">在 Agent 对话页批准运行后，这里显示步骤和失败原因。</div></div></section>
<section id="page-results" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>评测结果</h3><div id="resultsPageBox" class="notice">运行完成后显示真实指标；没有指标不补造。</div></div>
<div class="card" style="margin-top:14px"><h3>模型诊断 · 逐样本与净收益</h3><p class="muted tiny">输入一个或多个真实 run 目录（逗号分隔）；两个模型时显示配对净收益。</p><div class="row"><div><label>Run 目录</label><input id="diagRuns" placeholder="run_dir_1, run_dir_2"></div><div style="flex:0 1 190px"><label>高置信阈值</label><input id="diagConf" value="0.9"></div></div><button class="primary" style="margin-top:8px" onclick="runModelDiagnostics()">运行模型诊断</button><div id="modelDiagBox" class="notice" style="margin-top:10px">等待诊断…</div></div></section>
<section id="page-compare" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>模型对比</h3><p class="muted">在 Agent 对话中输入“比较 A 和 B 在数据集上的表现”，审批后运行 compare_models。</p></div>
<div class="card" style="margin-top:14px"><h3>可靠性评测</h3><p class="muted tiny">声明级 + 字符级 + RAG 错误归类；缺哪层就明确 NOT_PROVIDED。</p><div class="row"><div><label>声明级 run 目录</label><input id="relRun" placeholder="run_dir"></div><div><label>字符级 run 目录</label><input id="relSpanRun" placeholder="span run_dir"></div><div><label>Gold 文件</label><input id="relGold" placeholder="gold.jsonl"></div><div><label>Span 预测</label><input id="relPred" placeholder="span_predictions.jsonl"></div></div><button class="primary" style="margin-top:8px" onclick="runReliability()">运行可靠性评测</button><div id="relBox" class="notice" style="margin-top:10px">等待评测…</div></div></section>
<section id="page-errors" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>错误样本复核</h3><div id="errorsBox" class="notice">加载中…</div></div></section>
<section id="page-memory" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>实验历史与记忆</h3><div id="memoryBox" class="notice">加载中…</div><div class="row" style="margin-top:8px"><input id="memSearch" placeholder="搜索任务/模型/备注"><button class="ghost" onclick="searchMemory()">搜索</button><button class="ghost" onclick="loadMemory()">刷新</button></div></div></section>
<section id="page-export" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>报告导出</h3><p class="muted">只导出当前 job 的真实产物；无指标不生成假数字。</p><div class="row"><button class="ghost" onclick="exportReport('md')">Markdown</button><button class="ghost" onclick="exportReport('json')">JSON</button></div></div></section>
<section id="page-settings" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>设置、资源与帮助</h3><div id="settingsBox" class="notice">加载中…</div><p class="muted tiny">仅 127.0.0.1；模型和数据来自本地配置；执行器校验真实路径、任务类型、权重 SHA 和授权；不训练、不删除数据、不自动发布。</p><p class="muted tiny">错误帮助：MISSING_LABEL / NO_MASK / MODEL_TASK_MISMATCH / PATH_OUTSIDE_ALLOWED_ROOTS / BLOCKED_REAL_DATA</p></div></section>
<section id="page-plugins" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>统一插件管理</h3><p class="muted tiny">六类插件：任务/数据/模型/指标/诊断/报告。每个插件都有版本、输入输出契约、能力、依赖、权限和独立测试。</p><div id="pluginsBox" class="notice">加载中…</div><button class="ghost" onclick="loadPlugins()">刷新</button></div></section>
<section id="page-wizard" class="page" style="max-width:1380px;margin:0 auto;padding:20px"><div class="card"><h3>任务配置向导</h3><p class="muted tiny">选数据集、任务和模型后显示字段映射、缺失字段、适用指标、GPU 需求与兼容性；不写 JSON。</p><div class="row"><div><label>数据集</label><select id="wizDataset"></select></div><div><label>任务</label><select id="wizTask"><option value="relation_eval">三态关系</option><option value="span_eval">字符跨度</option><option value="data_quality">数据质量</option><option value="compare">模型对比</option><option value="diagnose">诊断</option><option value="text_classification">文本分类</option><option value="nli">NLI 推理</option><option value="image_anomaly">图像异常</option><option value="pointcloud_registration">点云配准</option></select></div><div><label>模型</label><select id="wizModel"><option value="">不需要/自动</option></select></div></div><div class="row" style="margin-top:10px"><button class="primary" onclick="runWizard()">生成配置预览</button></div><div id="wizardBox" class="notice" style="margin-top:10px">等待选择…</div></div></section>
<script>
const $=s=>document.querySelector(s);let ST={plan:null,job:null,timer:null,result:null};
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function showPage(name){document.querySelectorAll('.page').forEach(p=>p.classList.toggle('active',p.id==='page-'+name));document.querySelectorAll('#pagenav button').forEach(b=>b.classList.toggle('active',b.dataset.page===name));if(name==='datasets'){loadDatasets();loadDataVersions();}if(name==='models')loadModels();if(name==='errors')loadErrors();if(name==='memory')loadMemory();if(name==='settings')loadSettings();if(name==='plugins')loadPlugins();if(name==='wizard')initWizard();}
const PRODUCT_MODES={model_diagnosis:{title:'模型诊断',desc:'选择两个模型和同一份数据集，运行或复用评测后查看逐样本、净收益、高置信错误和薄弱切片。'},data_diagnosis:{title:'数据诊断',desc:'选择数据集做重复/污染/标签冲突/来源审计，复核队列和数据版本会写入 runs 目录。'},reliability:{title:'可靠性评测',desc:'选择声明级、字符级或 RAG 错误分类任务；报告只展示真实运行产物。'}};
function openProductMode(mode){ST.mode=mode;const info=PRODUCT_MODES[mode]||{title:mode,desc:''};const b=$('#productModeBanner');if(b){b.style.display='block';b.innerHTML='<b>'+esc(info.title)+'</b> · '+esc(info.desc);}if(mode==='data_diagnosis'){showPage('datasets');return;}if(mode==='model_diagnosis'){showPage('results');return;}if(mode==='reliability'){showPage('compare');return;}showPage('agent');const t=$('#taskSel');if(t){t.value='relation_eval';}}
function openProfessionalTool(kind){const map={image:'图像异常：在任务向导选择 image_anomaly，结果页显示真实热力图/参考掩码。',pointcloud:'点云匹配：在任务向导选择 pointcloud_registration，结果页显示协议分母和前后预览。',service:'校准/服务管线：查看模型对比、置信度路由和插件页。'};const b=$('#productModeBanner');if(b){b.style.display='block';b.innerHTML='<b>专业工具</b> · '+esc(map[kind]||'');}showPage('wizard');const t=$('#wizTask');if(t&&kind==='image')t.value='image_anomaly';if(t&&kind==='pointcloud')t.value='pointcloud_registration';}
function renderModelDiag(r){const box=$('#modelDiagBox');if(!r||!r.ok){box.textContent=(r&&r.error)||'诊断失败';return;}const d=r.report;let h='<div class="kpis">';for(const m of (d.models||[])){const o=m.overall||{};h+=metricCard(m.model,o.accuracy==null?'—':pct(o.accuracy),'acc · n='+esc(m.n_rows));}h+='</div>';if(d.paired){h+='<div class="notice tiny" style="margin-top:8px">配对 n='+esc(d.paired.n)+' · Δ'+(d.paired.delta_pp==null?'—':d.paired.delta_pp+'pp')+' · 净修复 '+(d.paired.only_b_correct-d.paired.only_a_correct)+' · McNemar p='+esc(d.paired.mcnemar.p)+'</div>';}h+='<div class="row" style="margin-top:8px"><div><b>高置信错误</b><div class="tiny muted">'+esc(d.confidence_source||'')+'</div>'+(d.high_confidence_errors||[]).slice(0,8).map(x=>'<div class="tiny">'+esc(x.model)+' / '+esc(x.id)+' · '+esc(x.gold)+'→'+esc(x.prediction)+' · '+esc(x.confidence)+'</div>').join('')+'</div><div><b>薄弱切片</b>'+(d.weak_slices||[]).slice(0,8).map(x=>'<div class="tiny">'+esc(x.slice)+' · '+pct(x.error_rate)+' ('+esc(x.n)+')</div>').join('')+'</div></div><pre class="tiny">'+esc((d.recommendations||[]).join('\n'))+'</pre>';box.innerHTML=h;}
async function runModelDiagnostics(){const runs=($('#diagRuns').value||'').split(',').map(x=>x.trim()).filter(Boolean);const b=$('#modelDiagBox');b.textContent='诊断中…';const r=await api('/api/agent/model-diagnostics',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({run_dirs:runs,high_conf_threshold:parseFloat($('#diagConf').value||'0.9')})});renderModelDiag(r);}
async function runDataDiagnostics(){const ds=$('#dataDiagDataset').value.trim();const train=$('#dataDiagTrain').value.trim();const b=$('#dataDiagBox');b.textContent='诊断中…';const r=await api('/api/agent/data-diagnostics',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({dataset:ds,train_path:train||null})});if(!r.ok){b.textContent=r.error||'诊断失败';return;}const d=r.report;b.innerHTML='<div class="kpis">'+metricCard('行数',d.n_rows,'dataset')+metricCard('问题',(d.review_queue&&d.review_queue.n)||0,'review queue')+'</div><pre class="tiny">'+esc(JSON.stringify({audit:d.audit,label_conflicts:d.label_conflicts,contamination:d.contamination,provenance:d.provenance},null,2))+'</pre><div class="tiny muted">复核队列见 /api/agent/data-diagnostics 结果；数据版本 '+(d.data_version?esc(d.data_version.version_id):'未生成')+'</div>';loadDataVersions();}
async function loadDataVersions(){const b=await api('/api/agent/data-versions');const box=$('#dataVersionBox');if(!b.ok){box.textContent=b.error||'版本加载失败';return;}box.innerHTML='<b>数据版本</b> '+(b.versions||[]).map(v=>'<span class="badge">'+esc(v.dataset_key)+' · '+esc(v.version_id)+'</span>').join(' ')||'（暂无）';}
async function runReliability(){const b=$('#relBox');b.textContent='评测中…';const r=await api('/api/agent/reliability',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({run_dir:$('#relRun').value.trim()||null,span_run:$('#relSpanRun').value.trim()||null,span_gold:$('#relGold').value.trim()||null,span_pred:$('#relPred').value.trim()||null})});b.innerHTML=r.ok?'<pre class="tiny">'+esc(JSON.stringify(r.report,null,2))+'</pre>':esc(r.error||'评测失败');}
async function loadPlugins(){const b=await api('/api/agent/plugins');const box=$('#pluginsBox');if(!b.ok){box.textContent=b.error||'插件加载失败';return;}let h='<b>内置 '+b.n+' 个插件，契约校验：'+(b.validation&&b.validation.ok?'通过':'未通过')+'</b><div class="row" style="margin-top:8px">';for(const p of b.plugins){h+='<div class="card" style="min-width:240px"><b>'+esc(p.id)+'</b> <span class="badge">'+esc(p.kind)+'</span><br><span class="muted tiny">v'+esc(p.version)+'</span></div>';}h+='</div><h3 style="margin-top:14px">可选专项插件</h3><div class="row">';if(!(b.optional_plugins||[]).length){h+='<span class="muted tiny">未安装。通用软件不依赖插件，安装后需显式启用。</span>';}for(const p of (b.optional_plugins||[])){h+='<div class="card" style="min-width:260px"><b>'+esc(p.name||p.id)+'</b> <span class="badge">'+esc(p.version||'')+'</span><br><span class="muted tiny">'+esc(p.description||'')+'</span><div style="margin-top:8px"><button class="ghost" onclick="togglePlugin(\''+esc(p.id)+'\','+(!p.enabled)+')">'+(p.enabled?'关闭':'启用')+'</button> <span class="badge '+(p.enabled?'':'warn')+'">'+(p.enabled?'已启用':'未启用')+'</span></div></div>';}h+='</div>';box.innerHTML=h;}
async function togglePlugin(id,enabled){const r=await api('/api/agent/plugins/toggle',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:id,enabled:enabled})});if(!r.ok){alert(r.error||'切换失败');return;}loadPlugins();}
async function initWizard(){const b=await api('/api/agent/bootstrap');const ds=$('#wizDataset');const ms=$('#wizModel');ds.innerHTML='';ms.innerHTML='<option value="">不需要/自动</option>';for(const d of (b.datasets||[])){ds.innerHTML+='<option value="'+esc(d.alias)+'">'+esc(d.alias)+'</option>';}for(const m of (b.models||[])){ms.innerHTML+='<option value="'+esc(m.alias)+'">'+esc(m.alias)+'</option>';}if(!ds.options.length){$('#wizardBox').textContent='尚未登记数据集，请先在数据集页导入。';}}
async function runWizard(){const dataset=$('#wizDataset').value;const task=$('#wizTask').value;const model_id=$('#wizModel').value;const b=await api('/api/agent/wizard?dataset='+encodeURIComponent(dataset)+'&task='+encodeURIComponent(task)+'&model_id='+encodeURIComponent(model_id));$('#wizardBox').innerHTML='<pre>'+esc(JSON.stringify(b,null,2))+'</pre>';}
function toggleTheme(){const l=!document.body.classList.contains('light');document.body.classList.toggle('light',l);try{localStorage.setItem('yj-agent-theme',l?'light':'dark')}catch(e){}}
(function(){try{var m=location.search.match(/[?&]theme=(light|dark)/);if(m){if(m[1]==='light')document.body.classList.add('light')}else if(localStorage.getItem('yj-agent-theme')==='light')document.body.classList.add('light')}catch(e){}})();
async function api(url,opt){const r=await fetch(url,opt||{});return await r.json();}
async function boot(){const b=await api('/api/agent/bootstrap');if(!b.ok){$('#msg').textContent=b.error||'配置未就绪';return;}
 ST.models=b.models||[];ST.datasets=b.datasets||[];ST.planners=b.planners||{};
 $('#plannerBadge').textContent=(b.planner&&b.planner.kind==='llm'?'LLM':'规则回退')+' · '+((b.planner&&b.planner.status)||'unverified');
 $('#plannerBadge').className='badge '+(b.planner&&b.planner.kind==='llm'?'ok':'warn');
 $('#plannerSel').addEventListener('change',()=>{const p=ST.planners[$('#plannerSel').value];if(p){$('#plannerBadge').textContent=(p.kind==='llm'?'LLM':'规则')+' · '+(p.status||'unverified');$('#plannerBadge').className='badge '+(p.kind==='llm'?'ok':'warn');}});
 $('#modelSel').innerHTML='<option value="">自动/按文本</option>'+ST.models.map(m=>`<option value="${esc(m.alias)}">${esc(m.alias)} · ${esc(m.task||'')}</option>`).join('');
 $('#datasetSel').innerHTML='<option value="">自动/按文本</option>'+ST.datasets.map(d=>`<option value="${esc(d.alias)}" title="${esc(d.path||'')}">${esc(d.alias)}</option>`).join('');
 $('#modelSel').addEventListener('change',showModelInfo);showModelInfo();loadHistory();}
function showModelInfo(){const m=(ST.models||[]).find(x=>x.alias===$('#modelSel').value);if(!m){$('#modelInfo').textContent='使用文本自动解析模型；不会读取未配置路径。';return;}
 $('#modelInfo').innerHTML=`模型 <b>${esc(m.alias)}</b> · ${esc(m.task||'')} · ${esc(m.family||'')} · ${m.authorized?'<span style="color:var(--ok)">已授权</span>':'<span style="color:var(--warn)">未授权</span>'}<br><span class="muted">${esc(m.path||'')}</span>`;}
async function testPlanner(){const mode=$('#plannerSel').value;const r=await api('/api/agent/planner-status?planner='+encodeURIComponent(mode));if(!r.ok){$('#plannerTestMsg').textContent=r.error||'失败';$('#plannerTestMsg').className='badge bad';return;}const p=r.planner||{};$('#plannerTestMsg').textContent=(p.kind||'?')+' · '+(p.status||'?')+' · '+(p.transport||'');$('#plannerTestMsg').className='badge '+(p.available?'ok':'warn');$('#plannerTestMsg').title=p.reason||'';}
async function makePlan(){const text=$('#nl').value.trim();if(!text)return $('#msg').textContent='请先输入自然语言任务';
 $('#msg').textContent='规划中…';const r=await api('/api/agent/plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,model_id:$('#modelSel').value,dataset:$('#datasetSel').value,task:$('#taskSel').value,planner:$('#plannerSel').value})});
 if(!r.ok){$('#msg').innerHTML='<span style="color:var(--bad)">'+esc(r.error)+'</span>';return;}ST.plan=r.plan;$('#msg').textContent='计划已生成，请审阅';renderPlan(r.plan);}
function renderPlan(p){const pl=p.planner||{};const steps=(p.steps||[]).map(s=>`<tr><td>${esc(s.id)}<br><span class="muted">← ${esc((s.depends_on||[]).join(',')||'start')}</span></td><td>${esc(s.tool)}</td><td><code>${esc(JSON.stringify(s.params||{}))}</code></td><td>${esc((s.permissions||[]).join(', '))}</td><td>${esc(JSON.stringify(s.budget||{}))}</td><td>${esc(JSON.stringify(s.acceptance||{}))}</td></tr>`).join('');
 const q=p.data_quality||{};const qmsg=q.fatal&&q.fatal.length?`<span style="color:var(--bad)">阻断：${esc(q.fatal.join(', '))}</span>`:`数据质量：${q.n_rows||0} 行 · 重复ID ${q.duplicate_ids||0} · 缺gold ${q.missing_gold||0}`;
 $('#planBox').innerHTML=`<div><span class="badge ${pl.llm_verified?'ok':'warn'}">${esc(pl.kind||'rule')} / ${esc(pl.status||'unverified')}</span> <span class="tiny muted">${esc(pl.reason||'')}</span></div>
 ${pl.status==='rule_fallback_unverified'?'<div class="notice tiny" style="margin-top:8px;color:var(--warn)">已发生规则回退：这不是真实 LLM 规划成功，请查看上方 planner 状态。</div>':''}
  <div style="margin-top:8px"><b>TaskSpec</b><pre>${esc(JSON.stringify({task:p.task,model_id:p.model_id,dataset:p.dataset,labels:p.labels,max_length:p.max_length},null,2))}</pre></div>
  <div><b>步骤（工具 / 参数 / 权限 / 预算 / 验收）</b><div class="scroll"><table><thead><tr><th>id/依赖</th><th>tool</th><th>参数</th><th>权限</th><th>预算</th><th>验收</th></tr></thead><tbody>${steps}</tbody></table></div></div>
  <div class="tiny" style="margin-top:8px">${qmsg}</div>
  <div class="notice tiny" style="margin-top:8px">高风险动作：真实评测执行需要下方勾选确认；计划本身不会产生模型调用。</div>`;
 $('#planActions').style.display='block';$('#approve').checked=false;$('#btnRun').disabled=true;}
async function startRun(){if(!ST.plan)return;const r=await api('/api/agent/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({plan:ST.plan,run_name:$('#runName').value.trim()})});
 if(!r.ok){$('#jobMsg').innerHTML='<span style="color:var(--bad)">'+esc(r.error)+'</span>';return;}ST.job=r.job_id;$('#jobMsg').textContent='已启动 '+r.job_id;$('#btnPause').disabled=false;$('#btnCancel').disabled=false;$('#btnResume').disabled=true;poll();}
function poll(){clearTimeout(ST.timer);if(!ST.job)return;api('/api/agent/job?id='+encodeURIComponent(ST.job)).then(v=>{if(!v.ok){$('#jobMsg').textContent=v.error;return;}const st=v.state||{};const steps=st.steps||[];const total=(steps.length||5);let done=0;
 const bars=steps.map(s=>{if(s.status==='completed')done++;return `<span class="step ${s.status==='completed'?'done':(s.status==='running'?'running':(s.status==='failed'?'failed':''))}">${esc(s.name)} · ${esc(s.status||'')}</span>`}).join(' ');
 if(!steps.length){done=0;} $('#prog').value=Math.round(100*done/Math.max(total,1));$('#jobMsg').textContent=(st.status||v.job.status||'运行中')+' · '+(v.job.run_dir||'');
 $('#logBox').textContent=steps.map(s=>`[${s.status||'?'}] ${s.name}${s.attempt?' attempt='+s.attempt:''}${s.error?' ERROR='+s.error:''}`).join('\n')||'（排队/预检中）';
 $('#btnPause').disabled=!['running','paused','failed'].includes(st.status);$('#btnCancel').disabled=['completed','cancelled','failed'].includes(st.status);
 if(st.status==='paused'||st.status==='failed')$('#btnResume').disabled=false;
 if(st.status==='completed'){loadResult();$('#btnPause').disabled=true;$('#btnCancel').disabled=true;$('#btnResume').disabled=true;loadHistory();}
 else if(['paused','failed','cancelled','budget_exhausted'].includes(st.status)){loadResult();}
 else ST.timer=setTimeout(poll,700);}).catch(e=>{$('#jobMsg').textContent='状态轮询失败：'+e;});}
async function control(action){if(!ST.job)return;const r=await api('/api/agent/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({job_id:ST.job,action})});$('#jobMsg').textContent=r.ok?'已请求 '+action:(r.error||'失败');}
async function resumeRun(){if(!ST.job)return;const r=await api('/api/agent/resume',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({job_id:ST.job,plan:ST.plan||{}})});if(!r.ok)return $('#jobMsg').textContent=r.error; $('#btnResume').disabled=true;poll();}
function pct(x){return x==null?'—':(100*x).toFixed(2)+'%';}
function metricCard(k,v,label){return `<div class="kpi"><b>${esc(v)}</b><span>${esc(label)}</span></div>`;}
function bar(label,v){const x=v==null?0:Math.max(0,Math.min(1,v));return `<div class="tiny">${esc(label)} · ${pct(v)}</div><div class="bar"><i style="width:${x*100}%"></i></div>`;}
function renderResult(d){ST.result=d;const m=(d.run&&d.run.metrics)||{};const task=(d.state&&d.state.spec&&d.state.spec.task)||'';
 let h=`<div class="kpis">${metricCard('指标','status='+((d.state&&d.state.status)||'—'),'pipeline')}${m.macro_f1!=null?metricCard('F1',pct(m.macro_f1),'macro-F1'):''}${m.accuracy!=null?metricCard('acc',pct(m.accuracy),'accuracy'):''}${m.f1!=null?metricCard('F1',pct(m.f1),'char-F1'):''}${m.n_rows!=null?metricCard('n',m.n_rows,'rows'):''}${m.clean_false_alarm_rate!=null?metricCard('FPR',pct(m.clean_false_alarm_rate),'clean 误报率'):''}</div>`;
 if(m.per_class){h+='<div style="margin-top:12px">'+Object.entries(m.per_class).map(([k,v])=>`<div style="margin-bottom:8px">${bar(k+' F1',v.f1)}<span class="tiny muted">P ${pct(v.precision)} · R ${pct(v.recall)}</span></div>`).join('')+'</div>';}
 if(d.diagnosis&&d.diagnosis.dominant_error){h+=`<div class="notice" style="margin-top:10px">主导错误：${esc(d.diagnosis.dominant_error.gold)}→${esc(d.diagnosis.dominant_error.predicted_as)}（${esc(d.diagnosis.dominant_error.count)} 条）</div>`;}
 if(d.acceptance){h+=`<div class="notice tiny" style="margin-top:10px">验收：${d.acceptance.ok?'通过':'未通过'} · 检查项 ${esc((d.acceptance.checks&&Object.keys(d.acceptance.checks).length)||0)}</div>`;}
 if(d.failure&&d.failure.status&&d.failure.status!=='completed'){h+=`<div class="notice" style="margin-top:10px;border-color:var(--bad)">运行状态：${esc(d.failure.status)}${d.failure.error?' · '+esc(d.failure.error):''}。可查看日志后使用“恢复”或重新运行；不补造指标。</div>`;}
 if(d.errors&&d.errors.length){h+=`<div style="margin-top:12px"><h4>错误分析（前 ${Math.min(d.errors.length,20)} 条真实样本）</h4><div class="scroll"><table><thead><tr><th>id</th><th>gold</th><th>pred</th><th>claim</th></tr></thead><tbody>`+d.errors.slice(0,20).map(e=>`<tr><td>${esc(e.id)}</td><td>${esc(e.gold)}</td><td>${esc(e.prediction)}</td><td>${esc(e.claim||'')}</td></tr>`).join('')+`</tbody></table></div></div>`;}
 if(d.span&&d.span.rows){h+=`<div style="margin-top:12px"><h4>Span 逐样本高亮（绿=gold，橙=pred，叠色=重叠）</h4><div class="scroll"><table><thead><tr><th>id</th><th>status</th><th>answer</th></tr></thead><tbody>`+d.span.rows.slice(0,200).map(r=>`<tr><td>${esc(r.id)}</td><td>${esc(r.status||'')}</td><td>${highlight(r.answer,r.gold_spans,r.pred_spans)}</td></tr>`).join('')+`</tbody></table></div></div>`;}
 if(d.artifacts&&d.artifacts.image){const im=d.artifacts.image;const mm=im.metrics||{};h+=`<div class="card" style="margin-top:14px"><h4>图像异常检测 · 热力图与参考掩码</h4><div class="kpis">${metricCard('AUROC',mm.image_auroc==null?'—':mm.image_auroc.toFixed(4),'image AUROC')}${metricCard('AP',mm.image_ap==null?'—':mm.image_ap.toFixed(4),'image AP')}${metricCard('n',mm.n_total==null?'—':mm.n_total,'images')}</div><div class="grid">`+ (im.visuals||[]).slice(0,12).map(v=>`<figure><img src="/api/agent/artifact?id=${encodeURIComponent(ST.job)}&path=${encodeURIComponent(v.path)}" alt="${esc(v.name)}" style="width:100%;border-radius:8px"><figcaption class="tiny muted">${esc(v.name)}</figcaption></figure>`).join('')+`</div><p class="tiny muted">${esc(im.note||'')}</p></div>`;}
 if(d.artifacts&&d.artifacts.pointcloud){const pc=d.artifacts.pointcloud;const pm=pc.metrics||{};h+=`<div class="card" style="margin-top:14px"><h4>点云配准 · 前后对比与协议分母</h4><div class="kpis">${metricCard('FMR valid',pm.feature_matching_recall==null?'—':pct(pm.feature_matching_recall),'valid only')}${metricCard('FMR full',pm.fmr&&pm.fmr.full!=null?pct(pm.fmr.full):'—','full denominator')}${metricCard('RR',pm.registration_recall==null?'—':pct(pm.registration_recall),'custom RR')}</div><div class="scroll"><table><thead><tr><th>id</th><th>status</th><th>IR</th><th>RRE</th><th>RTE</th></tr></thead><tbody>`+(pc.predictions_sample||[]).slice(0,12).map(r=>`<tr><td>${esc(r.id)}</td><td>${esc(r.status)}</td><td>${r.inlier_ratio==null?'—':r.inlier_ratio}</td><td>${r.rotation_error_deg==null?'—':r.rotation_error_deg}</td><td>${r.translation_error==null?'—':r.translation_error}</td></tr>`).join('')+`</tbody></table></div>${pc.visual_html?`<p><a style="display:inline-block;padding:6px 10px;border:1px solid var(--line);border-radius:8px" href="/api/agent/artifact?id=${encodeURIComponent(ST.job)}&path=${encodeURIComponent(pc.visual_html)}" target="_blank">打开真实前后对比 SVG</a></p>`:''}<p class="tiny muted">${esc(pc.note||'')}</p></div>`;}
 if(!d.run||!d.run.metrics){h+=`<div class="notice tiny" style="margin-top:10px">没有指标可展示；失败原因见状态/日志，不补造数字。</div>`;}
 $('#resultBox').innerHTML=h;$('#btnMd').disabled=false;$('#btnJson').disabled=false;}
function highlight(text,gold,pred){const cps=Array.from(String(text||''));const marks=[];const add=(arr,cls)=>(arr||[]).forEach(s=>{const a=s.start!=null?s.start:s[0],b=s.end!=null?s.end:s[1];marks.push([a,b,cls])});add(gold,'g');add(pred,'p');marks.sort((a,b)=>a[0]-b[0]||a[1]-b[1]);let out='',pos=0;for(const[a,b,cls]of marks){if(a<pos)continue;out+=esc(cps.slice(pos,a).join(''));const overlap=marks.some(m=>m!==cls&&m[0]<b&&m[1]>a&&m[2]!==cls);out+=`<mark class="hl ${cls==='g'?(overlap?'both':'gold'):(overlap?'both':'pred')}">${esc(cps.slice(a,b).join(''))}</mark>`;pos=b}out+=esc(cps.slice(pos).join(''));return out;}
async function loadResult(){if(!ST.job)return;$('#resultBox').textContent='加载结果中…';const r=await api('/api/agent/result?id='+encodeURIComponent(ST.job));if(!r.ok){$('#resultBox').textContent=r.error||'读取结果失败';return;}renderResult(r);}
async function loadHistory(){const r=await api('/api/agent/history');if(!r.ok){$('#histBox').textContent=r.error;return;}const runs=r.runs||[];$('#histBox').innerHTML=runs.length?'<div class="scroll"><table><thead><tr><th>时间</th><th>任务/模型</th><th>状态</th><th>F1</th><th></th></tr></thead><tbody>'+runs.map(x=>`<tr><td class="muted">${esc(x.started_at||'')}</td><td>${esc(x.task||'')}<br><span class="muted">${esc(x.model||'')}</span></td><td>${esc(x.status||'')}</td><td>${x.metrics&&x.metrics.macro_f1!=null?pct(x.metrics.macro_f1):(x.metrics&&x.metrics.f1!=null?pct(x.metrics.f1):'—')}</td><td><button class="ghost" onclick="openHistory('${esc(x.id)}')">查看</button></td></tr>`).join('')+'</tbody></table></div>':'<span class="muted">还没有 Agent 运行记录。</span>';}
async function openHistory(id){ST.job=id;const r=await api('/api/agent/result?id='+encodeURIComponent(id));if(r.ok){renderResult(r);$('#jobMsg').textContent='历史记录：'+id;}else{$('#jobMsg').textContent=r.error||'无法读取历史';}}
function download(name,text,type){const b=new Blob([text],{type:type||'text/plain'});const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);}
async function exportReport(fmt){if(!ST.job)return;const r=await fetch('/api/agent/export?id='+encodeURIComponent(ST.job)+'&format='+fmt);const t=await r.text();download('agent_report.'+(fmt==='json'?'json':'md'),t,fmt==='json'?'application/json':'text/markdown');}
async function loadDatasets(){const r=await api('/api/agent/datasets');const d=(r.datasets||{});$('#datasetList').innerHTML=Object.keys(d).length?'<div class="scroll"><table><thead><tr><th>别名</th><th>字段</th><th>可运行任务</th><th>映射置信度</th></tr></thead><tbody>'+Object.entries(d).map(([k,v])=>`<tr><td><b>${esc(k)}</b><br><span class="muted tiny">${esc(v.path||v.error||'')}</span></td><td>${esc((v.fields||[]).join(', '))}</td><td>${esc((v.suggested_tasks||[]).join(', ')||v.status||'')}</td><td>${esc(v.mapping_confidence||'')}</td></tr>`).join('')+'</tbody></table></div>':'<div class="muted">暂无数据集配置</div>';}
async function loadModels(){const r=await api('/api/agent/models');$('#modelList').innerHTML=(r.models||[]).length?'<div class="scroll"><table><thead><tr><th>别名</th><th>任务</th><th>授权</th></tr></thead><tbody>'+r.models.map(m=>`<tr><td>${esc(m.alias)}<br><span class="muted tiny">${esc(m.path||'')}</span></td><td>${esc(m.task||'')}</td><td>${m.authorized?'是':'否'}</td></tr>`).join('')+'</tbody></table></div>':'<div class="muted">暂无模型配置</div>';}
async function loadErrors(){const r=await api('/api/agent/errors');const e=r.errors||[];$('#errorsBox').innerHTML=e.length?'<div class="scroll"><table><thead><tr><th>id</th><th>gold</th><th>pred</th><th>claim</th></tr></thead><tbody>'+e.slice(0,50).map(x=>`<tr><td>${esc(x.id)}</td><td>${esc(x.gold)}</td><td>${esc(x.prediction)}</td><td>${esc(x.claim||'')}</td></tr>`).join('')+'</tbody></table></div>':'<div class="muted">暂无错误样本；失败原因不会伪造为错误。</div>';}
async function loadMemory(){const r=await api('/api/agent/memory');const rs=r.records||[];$('#memoryBox').innerHTML=rs.length?'<div class="scroll"><table><thead><tr><th>时间</th><th>run</th><th>任务/模型</th><th>状态</th><th>备注</th></tr></thead><tbody>'+rs.slice(-100).reverse().map(x=>`<tr><td>${esc(x.recorded_at||'')}</td><td>${esc(x.run_id||'')}</td><td>${esc(x.task||'')} / ${esc(x.model_id||'')}</td><td>${esc(x.status||'')}</td><td>${esc((x.notes||[]).map(n=>n.text).join('; '))}</td></tr>`).join('')+'</tbody></table></div>':'<div class="muted">暂无实验记忆</div>';}
async function searchMemory(){const q=$('#memSearch').value.trim();const r=await api('/api/agent/memory?q='+encodeURIComponent(q));const rs=r.records||[];$('#memoryBox').innerHTML=rs.length?'<div class="scroll"><table><thead><tr><th>run</th><th>任务/模型</th><th>状态</th></tr></thead><tbody>'+rs.map(x=>`<tr><td>${esc(x.run_id||'')}</td><td>${esc(x.task||'')} / ${esc(x.model_id||'')}</td><td>${esc(x.status||'')}</td></tr>`).join('')+'</tbody></table></div>':'<div class="muted">无匹配记录</div>';}
async function loadSettings(){const r=await api('/api/agent/bootstrap');$('#settingsBox').innerHTML=`版本 ${esc(r.version||'')} · 项目 ${esc(r.project||'')} · 运行根 <code>${esc(r.runs_root||'')}</code> · 绑定 ${esc(r.bind||'')}`;}
async function connectDataset(){const r=await api('/api/agent/datasets/import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({alias:$('#dsAlias').value,path:$('#dsPath').value})});alert(r.ok?'已登记数据集':(r.error||'失败'));if(r.ok)loadDatasets();}
async function connectModel(){const r=await api('/api/agent/models/connect',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({alias:$('#mAlias').value,path:$('#mPath').value,task:$('#mTask').value})});alert(r.ok?'已登记模型':(r.error||'失败'));if(r.ok)loadModels();}
boot();
</script></body></html>'''

from .studio_p14_ui import inject as _p14_inject
STUDIO_HTML = _p14_inject(STUDIO_HTML)
from .studio_p15_ui import inject as _p15_inject
STUDIO_HTML = _p15_inject(STUDIO_HTML)
