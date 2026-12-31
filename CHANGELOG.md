## 1.0.0b5 - 2027-01-02 (Beta 5 / P17 core-experience remediation)

- P17-01: fixed all P0 defects found in the nine P16 screenshots (prediction import overflow, YueJian `[object Object]`, claim-basis JSON wall, duplicated data lists, duplicated scan button/truncated selects, oversized planner header, mismatched home/light screenshot, missing review-row detail, and reversed s17/s29 direction wording).
- P17-02: model diagnostics now expose macro F1, per-class metrics, confusion matrices, error distributions, paired fixed/regressed/net-change cards, sample filters and structured claim/evidence drill-down.
- P17-03: data governance now has one review-queue table with issue/status/keyword filters, pagination, candidate/confirmed/needs_fix/ignored states, structured original-row detail and full-queue export; scan mode/coverage/near-duplicate/uncovered rows are explicit; source data remains read-only.
- P17-04: installed Studio real YueJian GUI loop with explicit stage names and `REAL_MODEL`/heuristic/fallback/missing labels; raw scores are marked uncalibrated and raw JSON is confined to advanced details.
- P17-05: corrected the canonical s17→s29 wording to fixed 57 / regressed 63 / net -6 (equivalently s17-only 63, s29-only 57) in P16 errata and P17 evidence.
- P17-06: candidate wheel `dist_p17/yuejian_eval-1.0.0b5-py3-none-any.whl`; all earlier wheels preserved; public release remains pending explicit user confirmation and human trial remains blocked without a real participant.

## 1.0.0b4 - 2027-01-01 (Beta 4 / P16 acceptance fixes)

- P16-FIX-01: data governance now copies `uid/row_id/sample_id` into the canonical `id` field before the lower-level audit, so datasets without a literal `id` no longer report every row as `missing_id`.
- P16-FIX-02: classification metrics now treat gold labels outside the declared task label space as invalid gold instead of silently scoring them as valid coverage.
- P16-FIX-03: claim semantics now treats a differing short entity prefix before the first number as an evidence-scope mismatch, preventing identical numeric templates (e.g. `A公司` vs `B公司`) from being reported as support on lexical overlap alone.
- P16-04: independent holdout checks cover duplicate IDs, missing predictions, stable-id alignment, invalid labels, tri-state numeric absence, entity-mismatch lexical overlap, heuristic-not-probability labelling, model fallback, invalid span coordinates and quick-vs-deep scan coverage. The three defects above were found and fixed; no training or new model weights were produced.
- P16 section: P16-01 sync, P16-02 real YueJian case, P16-03 external RAGTruth case, P16-05 installed-wheel UX evidence and P16-06 freeze/license/security/rollback documentation live under `docs/P16_CORE_ACCEPTANCE_20270101/`.

## 1.0.0b3 - 2026-12-31 (Beta 3 / P15 core-depth and UI remediation)

- P15-01: evaluation correctness with stable row keys, duplicate-ID alignment status, full denominators, valid-vs-full metrics; duplicate IDs can never yield a trustworthy paired conclusion.
- P15-02: claim semantics separate numeric absence from refutation, block lexical-overlap-as-support, and label every layer's actual method (real model vs rule fallback) without calling heuristic scores calibrated.
- P15-03: optional YueJian specialty pipeline with per-stage model configuration, SHA/version/actual-method status, explicit label-order requirement for the real relation model.
- P15-04: data-governance quick/deep scans with explicit sample coverage, MinHash/LSH candidate counts, complete issue statistics, pagination and original-row locators.
- P15-05: unified theme tokens and full UI remediation; four primary entries plus advanced legacy pages; dark/light contrast verified by real Chrome screenshots.
- P15-06: real-scenario acceptance on two real g25 checkpoints (dev2 2,800), real 40k/17,558-row governance scans, real claim/character-level reports; synthetic data only for boundary tests.
- P15-07: candidate wheel `dist_p15/yuejian_eval-1.0.0b3-py3-none-any.whl`; P11/P13/P14 wheels preserved. Public release remains pending explicit user confirmation.

## 1.0.0b2 - 2026-12-31 (Beta 2 / P14 workbench depth)

- P14-01: user workspace for direct dataset/model/prediction import into an isolated local directory; source files remain read-only.
- P14-02: data governance 2.0 with role-aware field mapping, duplicate/near-duplicate/missing/label-conflict/split-provenance checks, row IDs on every finding, append-only review ledger and version diff.
- P14-03: model diagnostics 2.0 with comparability protocol, paired-only-when-comparable, slice error rates, high-confidence errors and per-sample drill-down.
- P14-04: claim-level reliability separates answer-level classification from claim extraction, qualifier understanding, evidence comparison, three-state verdicts and character-level doubt spans. Heuristic layers are labelled experimental; missing layers are NOT_PROVIDED.
- P14-05: P14 API endpoints and Studio workbench panels; external plugin child environment is now an allow-list, not the full parent environment.
- P14-06: candidate wheel `dist_p14/yuejian_eval-1.0.0b2-py3-none-any.whl`; `dist_p13` b1 wheel and SHA256 preserved. Full public release remains blocked pending explicit user confirmation.

## 1.0.0b1 - 2026-12-31 (Beta candidate)

- P12-01: audited metric protocols and denominators; 506-pair FMR full 0.3083004 vs valid 0.42048518; official 3DMatch RR 1/506 with covariance-based RMSE; P11 evidence preserved.
- P12-02: deep point-cloud probe BLOCKED_NO_LEGAL_PRETRAINED_WEIGHTS; FPFH+RANSAC baseline retained.
- P12-03: explicit plugin authorization, separate worker process, timeout/resource limits and network blocking; not represented as a sandbox.
- P12-04: six real runner artifacts for five scientific scenarios; LLM planner arm BLOCKED_NO_AUTHORIZED_LLM_ENDPOINT.
- P12-05: Studio remains 14 pages; results now expose real image heatmap/mask and point-cloud protocol artifacts.
- P12-06: independent three-scenario trial package; real human feedback BLOCKED_NO_REAL_PARTICIPANT.
- P12-07: license/SBOM/clean-candidate inventory; public release pending explicit user confirmation.
- P12-08: wheel 1.0.0b1, Windows and Linux clean-install verification, rollback documented; frozen engine remains 0.6.0rc1 byte-identical.
- P13-01: 功能台账覆盖 190 个 agent/tools 模块（core 33 / professional 49 / foundation 45 / experimental 63），首页收敛为模型诊断、数据诊断、可靠性评测三个核心入口，14 个既有页面保留。
- P13-02: 新增真实 model_diagnostics / data_diagnostics / data_versions / reliability_eval；RAGTruth 50 条真实验收：lettuce-large 0.92 对 mDeBERTa 0.68（n=50，McNemar p=0.007538）；数据诊断导出 10 条复核队列；字符级 char F1 0.64265。
- P13-03: 可选 yuejian-specialty 插件默认关闭、独立安装、无内部路径依赖；provenance 区分 real_model_prediction / human_gold / weak_label / unverified。
- P13-04: 真实 Chrome CDP 点击三入口、截图与 trace；点云复用真实 before/after SVG，图像保留真实 heatmap/mask。
- P13-05: 1.0.0b1 候选 wheel、Windows/Linux 安装与私有仓同步；无真实参与者的人工试用仍 BLOCKED_NO_REAL_PARTICIPANT。

## 0.8.0rc1 - 2026-12-31 (Evaluation Agent 0.8 候选)

- P11-01：哈希校验的第三方插件加载器（允许根目录、SHA256、清单校验、kind 类校验、注册表），外部 fixture 加载通过，冻结引擎字节不变。
- P11-02：统一文本/图像/点云任务清单与自包含 HTML 可视化报告（内嵌 SVG/图片 data URI，无 CDN）。
- P11-03：真人试用包、安装脚本、快速入门、三个真实任务、反馈问卷和日志收集说明；因无真实参与者保持 BLOCKED，未伪造任何反馈。
- P11-04：真实本地 mDeBERTa NLI 推理（CPU，实际权重，非预计算、不训练），并记录输出概率与标签。
- P11-05：12 条多轮 Agent 任务的规则/auto 公平对照；auto 在无 LLM 时明确标注 rule_fallback_unverified。
- P11-06：源码/依赖/数据许可审计；Open3D 与 3DMatch 点云数据不随包分发，7-Scenes 非商业限制明确记录。
- P11-07：0.8.0rc1 wheel、清洁安装、真实点云 Open3D Demo 与 redkitchen 证据；人工试用仍 BLOCKED。
- 边界：RC7 冻结引擎（yuejian_eval/backends/span_backend）字节不变；不做大训练/未授权 GPU；不编造结果；内部历史不推公开仓。

## 0.7.0rc1 - 2026-12-30 (Evaluation Agent 0.7 候选)

- P10-01：将完整的 P9/P10 可恢复资产同步到私有研究归档（私有仓，不推到公开源码仓）。
- P10-02：修复 Auto/规则规划，冻结 40 条挑战 holdout；规则 40/40、简单任务不调用 LLM。
- P10-03：真实外部 NLP 闭环：HateXplain 普通分类、ANLI 推理、RAGTruth 分类/跨度、ToxicSpans 跨度；非粤鉴模型 2 个；AG News/MNLI/XNLI 明确 BLOCKED。
- P10-04：真实 MVTec AD bottle/carpet 图像异常检测（真实图片、参考 mask、真实 checkpoint、真实热力图）；不训练、不伪造热力图。
- P10-05：实现 3DMatch/MCINet 指标契约（inlier ratio、FMR、registration recall、旋转/平移误差）；真实点云缺失，状态 BLOCKED，不以合成数据冒充。
- P10-06：保留 14 个 Studio 页面；新增中英用户/插件教程、四类任务字段映射模板、错误帮助；支持文本/图像/点云任务。
- P10-07：版本 0.7.0rc1 / Agent 0.7.0；构建最终 wheel、清洁安装与真实文本模型流程；人工试用因无真实参与者保持 BLOCKED。
- 边界：RC7 冻结引擎字节不变；不做大训练/未授权 GPU；无编造结果；内部历史不推公开仓。

## 0.6.0rc3 - 2026-12-30 (Evaluation Agent 0.6 候选)
- P9-01：修复 7 个 compare 参数不完整与 3 个 relation 执行失败；compare 模型从 steps[0].params.models 提升到顶层，二分类 relation 走完整三标签引擎后做外部投影；10/10 历史失败任务重跑并完成。
- P9-02：加入结构化意图、任务图、参数补全与计划校验；新增 120 条独立挑战集与 30 条 Rule/LLM/Auto 公平对比集；LLM 规划缺两个模型时拒绝臆造，规则规划只作明确标注的 fallback。
- P9-03/04：六类插件适配器与注册表，12 个内置插件；JSONL/JSON/CSV + 可选 Parquet/HF；六种模型访问适配器，外部预测无需 GPU，自定义代码默认 BLOCKED。
- P9-05/06：RAGTruth 与 ToxicSpans 真实闭环；AG News/MNLI/XNLI/CIFAR/MVTec/3DMatch 缺资源记 BLOCKED，不用合成替代；诊断只陈述可追溯到样本的关联。
- P9-07/08：Studio 14 页面、插件管理、任务向导；0.6.0rc3 wheel + SHA256 + 清洁安装 + 安装后 dataset-profile 端到端。人工试用仍 BLOCKED（无真实参与者）。
- 说明：RC7 冻结引擎字节不变；不宣称超越原生大模型或粤语三态达标。

## 0.6.0rc2 — 2026-12-29 (Evaluation Agent 0.5 候选)
- Agent 0.5.0：P8-01 P7 指标修复（JSON 合法性纳入完整计划正确率，澄清/拒绝/异常失败分开；原始 P7 文件字节保留）；P8-04 数据集能力描述与执行前兼容性闸门（ragtruth50 不静默映射为关系数据）；P8-07 项目隔离实验记忆（搜索、备注、导出、tombstone、revision、历史续跑草案）。
- 四规划模式 `auto` / `rule` / `local_llm` / `compatible_api`，兼容 API 未授权保持 BLOCKED；静态 prompt 缓存；P8-02 独立 100 条挑战集（30 条真实执行）与 P8-05 六类科研诊断函数。
- 统一 Studio 12 页面与本地 API（数据集/模型/结果/错误/记忆/设置），普通用户无需编辑 JSON；`yuejian-studio` 与 `yuejian-agent` 入口。
- 完整 0.6.0rc2 候选 wheel 将 agent 包纳入安装；测试数量不是产品完成证明，最终验收以真实安装与五项流程为准。

## 0.6.0rc1 — 2026-12-28 (RC7)
- 统一 Model Adapter（`rc7.adapter.v1`）：baseline-heuristic / local-hf / local-hf-span / openai-compatible；CLI/SDK/Studio 同一契约与输出。
- Studio 批量推理 Job：独立 ML 解释器子进程、真实进度/取消、失败行隔离、ID 覆盖率、产物 JSONL/meta/SHA，可一键进入评测。
- 真实本地 Span 模型 E2E（EuroBert 210M）通过，质量弱（F1 .206）如实记录；三分类本地与远端 OpenAI 因无检查点/凭据 BLOCKED，不用 mock 冒充。
- UI/UX：五页面统一、深浅主题、数据集字段级 Diff、历史多选批量删除、实验 ZIP（SHA256SUMS）、focus-visible 与 1366/1920 无横向溢出。
- 回归：1147 单测通过。

## 0.5.98
- 5 unit tests for `yuejian_tools.redact` (per-kind text masking, plain passthrough, nested-object recursion, JSONL roundtrip, JSON + findings report); full suite 1086 -> 1091. No behavior change; wheel code unchanged.

## 0.5.97
- New packaged tool yuejian_tools.redact: mask sensitive values before sharing prediction/report files -- absolute paths (Windows + home|tmp|data Unix), API keys / bearer tokens / long hex secrets, emails, CN mobile phones, IPv4, and URL userinfo. Works on JSON / JSONL / text / HTML; emits a redacted copy plus an optional findings JSON (counts per kind, no original values). Pure stdlib, offline; --selftest/--demo deterministic. yuejian --list-tools now reports 115 modules. Unit-test count unchanged (1086).

## 0.5.96
- `yuejian` top-level CLI now supports `--list-tools` (prints JSON: installed `yuejian_tools` module names + count) alongside the existing `--version`, giving a single discoverable entry point to the ~112 tools. Verified on the installed wheel (`yuejian --version` / `yuejian --list-tools`). No change to evaluation behavior; unit-test count unchanged (1086).

## 0.5.95
- New packaged tool `yuejian_tools.g1_eval`: 3-class evidence-relation evaluation straight from a probability dump (rows {id,gold,order,probs}) -> accuracy / macro-F1 / per-class P-R-F1 / 3x3 confusion / bootstrap 95% CI (B=2000, seeded, deterministic) / optional confidence gate (coverage, precision-on-covered) / optional claim contamination overlap gate (exact-dup and near-dup>=0.9 by char-3gram Jaccard). Pure stdlib, offline; `--selftest` deterministic, `--demo` example in `examples/g1_eval/`. 6 tests. Implements the research G1 natural-tristate evaluation protocol (R_G1_PROTOCOL) as a reusable workbench plugin.

## 0.5.94
- New packaged tool `yuejian_tools.local_checkpoint_backend`: adapt a LOCAL HuggingFace sequence-classification checkpoint into workbench prediction JSONL ({id,status,relation,evidence_ids,spans}). Offline `--selftest`/`--demo` (keyword heuristic, no torch) prove the I/O contract and run in CI; `--ckpt` real mode (torch+transformers, GPU) is documented and validated on the server (R_REAL_CKPT: g25s4500_s17 single-seed 20-row slice -> macro_f1 .8611). Adds example `examples/local_checkpoint/` + 4 tests.

## 0.5.93

- **New tool `paper_tables`**: render paper-ready Markdown/LaTeX tables directly from research result JSONs by pointing at fields with a slash path — every number is pulled from the source JSON, never retyped. `--check <md>` regenerates the table and exits non-zero on drift, so a committed paper table provably equals the experiments. BOM-tolerant readers; cells may be a path string, `{ptr,fmt}` / `{ci:[lo,hi]}` / `{lit}` / `{file,ptr}`. LaTeX auto-escapes.
- 4 new tests in `test_paper_tables` (resolve/format, BOM, check-drift, latex escape).

## 0.5.92
- tools: 新增 `per_class_diag`——从 per-example 概率 dump（id/gold/order/probs）计算 **per-class P/R/F1 + 混淆矩阵 + 主导误差流**（binary / 3class / auto），补 `error_decomp`（硬标签分桶误差质量）之外的「哪一类欠召回、错误流向何处」视角。源自 r686 科研误差诊断方法，模型无关、离线。
- tests: 新增 `test_per_class_diag`（3 类数值、二分类排除 insufficient、auto 识别、CLI 写出）通过；全量单测通过；wheel 安装 + 工具 CLI 端到端通过。
- 说明：工具不含数据/权重，仅为方法复用；粤语三态正式合格=0 不变。

## 0.5.91
- examples: 新增 S2 数据审计工作台 `examples/data_audit_workbench`（植入 7 类已知缺陷→独立校验 7/7 全部检出；组合 audit_data.audit/conflict_report/leakage_audit→HTML 审计报告）。
- examples: 新增 S4.2 多 claim 拆分+检索 `examples/multi_claim_retrieval_demo`（一段→多claim精确偏移→逐claim trigram 检索 top-k；3段全多claim/9/9偏移/9/9检索命中）。
- examples: 新增一键工作台 `examples/workbench_all`（自动发现 examples 的 run+check 逐个跑→离线 index.html；6/6 示例 PASS；golden 漂移守卫防静默丢/未登记增）+ `examples/CATALOG.md` 能力矩阵。
- tests: 回归守卫 test_showcase_docs/test_docs_consistency 通过；全量单测通过；wheel 安装+verify_install 通过。
- 说明：examples 为演示（数据合成/受控，PASS=示例自校验，非模型能力）；示例与 repo-docs 不打包进 wheel；粤语三态正式合格=0 不变。

## 0.5.90
- service_config: autocalib 增加**语种来源(provenance)守卫**。scenario 可声明 `lang`，autocalib 可声明 `lang`；二者均给出且**不一致即报错**，防止把某语种拟合的逐类偏置/先验套到另一语种（r639：跨语言偏置不可迁移、错用约 −2pp 伤害）。向后兼容：`lang` 均可选，缺省不校验。扩展既有 calib.policy refit_required 的同类纪律。
- tests: test_service_config_autocalib 新增 3 项（lang 匹配通过 / 失配拒绝 / 无 scenario.lang 兼容）。

## 0.5.89 - 2026-12-27

- 扩展工具 `tools/prior_adjust.py`（`python -m yuejian_tools.prior_adjust`）：新增 **`--class-bias bs,br,bi`**（对数空间逐类偏置，argmax(log p + b)，可抬某类召回，如提 supports 修"支持被判信息不足"）与 **`--cv K`**（K 折**样本外**评估该偏置旋钮：每折在训练折按 macro-F1 网格拟合、在留出折打分，汇总 OOS 准确率/macro-F1/逐类）。向后兼容原 `--insuff-prior`/`--priors`。承 r630 科研发现（g25s4500 dev2：supports 召回 .6687→.7662、macroF1 +0.69pp OOS，但原始 acc McNemar p=.41 不显著）——把该"可行旋钮 + OOS 诚实评估"固化为可复用工作台能力。单测 test_prior_adjust.py（新增 4，共 8）。

## 0.5.88 - 2026-12-27

- 新增工具 `tools/domain_breakdown.py`（`python -m yuejian_tools.domain_breakdown`）：**分域表现拆解 + 跨 split 稳定性**——给概率 dump 与 id→域映射，报逐域 n/准确率/Wilson 95% CI/insufficient-argmax 率与总体准确率；可选第二份 dump 给**跨 split 秩稳定性**（Spearman 秩相关、逐域 Δ、各 split 最低域、bottom-k 交集）。二分类口径与 service_pipeline 一致（投影 {supports,refutes}）。stdlib-only、可离线。单测 `test_domain_breakdown.py`（7）。真实 E2E：CFEVER dev 2841 逐域 → 总体 .8902、12 域、自然科學 .8466 [.804,.881]，与 r604 逐位一致；把 r604/r605 分域分析固化为可复用工作台能力。

## 0.5.87 - 2026-12-27

- 新增工具 `tools/recipe_transfer.py`（`python -m yuejian_tools.recipe_transfer`）：**配方迁移审计**——给定一个服务配方（温度+门控）与目标概率 dump，判定该配方可**直接借用**还是**必须重拟合**：借温是否恶化目标 ECE（vs T=1）、借温与目标自拟合温度的差距；输出 `transfer_ok`/`refit_required`，并附借温/目标基线/目标重拟合三方 ECE 与门控覆盖/归档精度。复用 `lang_calib`+`calib_service`，stdlib-only、可离线。单测 `test_recipe_transfer.py`（7）。真实 E2E：用 dev 配方（T=1.95）审 CFEVER 官方 test 的 g25 probs → 判定 `refit_required`（test 自拟合 T≈1.15、已校准），复现 r601 发现。

## 0.5.86 - 2026-12-27

- 新增可运行端到端示例 `examples/annotation_campaign_demo/`（全合成数据）：演示 `source_screen`（筛源→规范化候选池，非金标）→ `pilot_pack`（盲包，可选）→ `consensus`（多标注员→共识/仲裁→金标）完整人工标注流水线，README 含四步命令与预期结果；新增 `test_annotation_campaign_demo.py`（3）自动跑通并断言（cand_hk 2 / cand_nli 4 / gold 4 = 2 unanimous + 2 adjudicated / disputes 0）。无运行时代码变更。

## 0.5.85 - 2026-12-27

- 新增工具 `tools/consensus.py`（`python -m yuejian_tools.consensus`）：把 **≥2 份标注员表（+可选仲裁表）合并成 gold 文件**——逐 id 取**严格多数**（票数 ≥ `--min-agree` 且多于次高）→ consensus gold（unanimous/majority）；否则取 `--adjudicator` 仲裁表 → adjudicated gold；再否则**不进 gold、写入 `--disputes`** 待人工。支持 `unknown`、缺失标注（abstain）、claim/evidence/source_id/group_id/license 等 passthrough，输出 `--report` 计数。补齐标注生命周期最后一环：**筛源(source_screen)→盲包(pilot_pack)→κ(annotate_kit)→共识/仲裁→金标(consensus)**，使 G1 等标注活动可按同一可复现流程产 gold。stdlib-only、可离线。单测 `test_consensus.py`（10）。

## 0.5.84 - 2026-12-27

- 新增工具 `tools/source_screen.py`（`python -m yuejian_tools.source_screen`）：把**异构原始数据集**（不同字段名、嵌套 payload、逐记录 licence/质量旗标、需分组隔离）筛成**规范化标注候选池**——字段路径映射（支持 `payload.text` 点路径）、按 claim 长度/质量旗标/许可要求/重复过滤、保留 provenance/分组/许可，输出 `relation/unknown/char_span` 全空（非金标）的候选行，供 `pilot_pack make`（盲包+封存键）与 `annotate_kit` 下游消费；附 `--report` 合规汇总（按源/组/许可分布/丢弃原因）。stdlib-only、可离线。单测 `test_source_screen.py`（10）。真实 E2E：HKCanCor 3 文件 303→199 候选（全 CC-BY-4.0，3 组），CantoNLU NLI 100 候选 → `pilot_pack make` 生成盲包且 `check`=clean（无金标泄漏）。研究侧 G1 数据建设（r592）候选筛选由此工具固化，不再靠一次性脚本。

## 0.5.83 - 2026-12-27

- Docs + runnable example for the calibrated-service plugin: new `examples/calib_service_demo/` (two synthetic over-confident prob dumps + README) that reproduces `python -m yuejian_tools.calib_service` end-to-end (T≈2.70 fixes ECE .1646→.0561, gate conf≥.72, holdout OOS acc .825). New `docs/CASE_STUDIES.md §43` documenting the calib_service research→software loop (r576–r582: out-of-sample honest-by-default, per-domain refit / refit_required, real CFEVER dev holdout .950/.9111). No runtime code change; 1023 tests unchanged.

## 0.5.82 - 2026-12-27

- `calib_service`: **honest out-of-sample by default**. New `--holdout-frac` (default 0.5) splits the dump, fits temperature + gate on the calib half, and reports gate coverage/accuracy **out-of-sample** on the held-out half (plus in-sample for reference), so an in-sample-optimistic gate can't masquerade as a real one. Card now shows both calib-in and holdout-OOS numbers with an explicit honesty line. `--holdout-frac 0` keeps the old in-sample-only behaviour. Tests `test_calib_service.py` (8). Embeds the r577 lesson (OOS gate Δcov<=0.8pp / Δacc<=+1pp on real data).

## 0.5.81 - 2026-12-27

- new tool `tools/calib_service.py` (`-m yuejian_tools.calib_service`): turn a probability dump (single or multi-seed ensemble) into a *calibrated + gated* service recipe in one command. Fits cross-validated temperature (honest out-of-fold ECE before/after), then fits the auto-archive gate on the **temperature-scaled** confidences (the correct order; gating on raw probs then serving a temperature is a silent mismatch), and emits a service_config-compatible scenario JSON + a markdown card + JSON summary. `--mode binary` projects a 3-class dump to supports/refutes. Honest by construction: ECE is out-of-fold, accuracy reported unchanged, gate reported with the coverage/accuracy it actually achieved. Tests `test_calib_service.py` (6).

## 0.5.80 - 2026-12-27
- 新增 `tools/capability_card.py`：把项目各项已验证能力（含来源/泄漏/备注）汇总为**单个自包含离线 HTML 能力看板**；内置**诚实闸门**——某能力声称 verified 但缺 provenance 时 status=blocked 且 CLI 退出码 1（`--allow-unverified` 可显式放行并仍告警）；仅当所有已验能力同指标时才画条形图，避免跨指标误读。stdlib-only、可离线。
- 单测 `test_capability_card.py`（14 项）。

# Changelog

All notable changes to YUEJIAN Eval. Versions follow the CLI `__version__`.

## 0.5.79 - 2026-12-27
- **新增工具 `holdout_gap_audit`（in-domain vs held-out 泄漏检测，第 105 个工具）**：把 r555/r556 研究教训固化为通用工作台步骤——逐模型比较同一指标的 **in-domain(dev)** 与 **held-out(lock/OOD)**，当落差**同时**超过绝对阈值（默认 0.10）与相对阈值（默认 0.15）即标 `leakage_suspect`；只报落差与旗标、不下真值结论。输入 JSON（裸列表或 `{"models":[{"name","dev":{...},"holdout":{...}}]}`），`--metric` 选指标键（默认 char_F1），`--abs-gap`/`--rel-gap` 调阈值，`--out` 落报告；有疑似退出 1、干净退出 0、缺文件退出 2。11 项单测。真实 E2E：中文 l1_zh_fix2 dev .7776/lock .7132→ok；粤语 canto dev .9903/held-out .1352→`leakage_suspect` blocked exit1（正复现 r555/r556「粤 span .99 是泄漏、真实 .14」结论）。

## 0.5.78 - 2026-12-26
- **data_admission_audit 新增 --require-answer-in-context（span 数据集准入）**：spans==[] 时须 answer 非空且 answer∈context 才算 verified_normal，否则标 unknown_as_normal（unknown≠[]）。报告新增 erified_normal_span。新增 2 单测（共 16 项）。真实 E2E：M2 m2_span_pool_full.jsonl(25963) 独立复现 r549 审计——verified_normal_span=18386、unknown_as_normal=2546、blocked exit1（与手写审计逐数一致）。

## 0.5.77 - 2026-12-26
- **data_admission_audit 升级为准入就绪闸门（编码 A3 硬教训：干净≠有足够正常）**：新增 erified_negative 计数（fully-observed：char_reference 全 0 且 quality==verified_negative）；新增数据集级 --require-verified-normal N（不足则 insufficient_verified_normal）与 --min-total N（不足则 elow_min_total，如正式启动 40000）；locked = 行级阻断 OR 数据集级。新增 2 项单测（共 14 项）。真实 E2E：A3 DS09 池 6529 行 + --require-verified-normal 12000 --min-total 40000 → verified_negative=0、insufficient_verified_normal + below_min_total、blocked=true exit1（正确拒绝，与 A3 正常率 RETRACTED 一致）。

## 0.5.76 - 2026-12-26
- **`data_admission_audit` 支持多文件排除并集**：`--exclusions` 现接受逗号分隔的多个 `.json`（`excluded_ids`/`excluded_groups`）与 `.jsonl`（每行 `{"id":...}`）文件，合并取并集，对齐 A6 加载门的 A1/A2/A5 历史组排除接线。新增 1 项多文件并集单测（共 12 项）。轮子/安装 E2E：对真实 A3 DS09 池（6529 行，去重后）配 A1(15 id+1 组)+A2(1 id) 排除并集跑审计 → `n=6529, blocker_rows=0, exit 0`。

## 0.5.75 - 2026-12-26
- **新增工具 `data_admission_audit`（数据准入审计 / 训练前守门，第 103 个工具）**：把 A3/A6 研究加载门固化为通用、可安装的工作台数据审计步骤（stdlib）。扫 JSONL 数据集，逐行查准入阻断类：`invalid_label`（char_reference 非 {None,0,1}）/ `duplicate`（同 id 重）/ `cross_group`（同 `input_sha256` 落不同 group，泄漏风险）/ `no_answer`（answer 空且无 context/evidence，不可答≠正常）/ `unknown_as_negative`（char_reference 含 0 但 `reference_quality≠verified_negative`，未知不可当负）/ `unmapped_source`（`--known-source` 给定但 source 不在内）/ `historical_exclusion`（id/group 命中 `--exclusions`）。输出逐类计数 + `blocked`；缺文件退出 2、有阻断退出 1、干净退出 0；`--out` 落 JSON 报告。脱敏（只报 id/index/issue，不含正文）。11 项单测。

## 0.5.74 - 2026-12-26
- **新增工具 `native_baseline`（原生 vs 训练后基线对比 + 配对 McNemar 精确检验，第 102 个工具）**：读两路概率 dump（`{id,order,probs,gold}`），按 id 配对；原生侧可经 `--native-map src:dst,...` 把任意标签名（如 CONTRADICTION/NEUTRAL/ENTAILMENT）翻译到规范三态后聚合成规范标签序，再逐行 argmax。输出两路 acc / macro-F1 / per-class F1、Δpp（acc/macro），以及不一致对 (b=native错trained对, c=native对trained错) 的双侧**精确** McNemar p 值（binomial n=b+c, p=.5，lgamma 稳定求和）。目的：把"超过原生基座"从一次性脚本变成可审计、可复现的工作台步骤（只出数、不下结论）。gold 不一致或标签非规范即拒跑。CLI：`python -m yuejian_tools.native_baseline --native n.jsonl --trained t.jsonl [--native-map ...] [--out gap.json]`。
- `test_native_baseline.py` 11 项；全套 **974 通过**。E2E：Erlangshen-330M 零样本 vs 同基座 4500 步 3seed 集成（dev2 n=2800）→ native acc .6546/macro .6040，trained acc .8671/macro .8455，Δ **+21.25pp / +24.16pp**，McNemar b=663 c=68 **p≈1.8e-123**（复现 r535）。

## 0.5.73 - 2026-12-26
- **新增工具 `ensemble_eval`（多模型概率集成评测，第 101 个工具）**：读 N 个模型的概率 dump（`{id,order,probs,gold}`，同一批 item），输出每个成员的 acc / macro-F1 / per-class recall，等权概率平均集成的同套指标，以及“集成 − 成员均值”的 Δ。目的：把“挑最好 seed”换成可测的集成增益——同 config 种子集成本应向上（方差收敛），异质 config 可能向下（r512）。`--mode binary` 可再加二元视角（`--binary-positive` 指定正类）。order 标签不一致或 probs 长度不符即拒跑（不按位对齐）。CLI：`python -m yuejian_tools.ensemble_eval --member s17=a.jsonl --member s29=b.jsonl ...`。
- `test_ensemble_eval.py` 7 项；全套 **963 通过**。E2E：R-Drop@4500 三 seed dev2 真实 probs → 集成 acc .8507 / macro .8257（member_mean .8482，Δ+0.25pp，复现 r523）。

## 0.5.72 - 2026-12-26
- **新增工具 `split_provenance_audit`（评测集来源/域公平性审计，第 100 个工具）**：读每条评测行声明的 `source_family` / `natural_gold` / `construction` / `license` / `language` 分布，并在给 `--train` 时比对评测集 source_family 是否与训练集重叠——**即使文本零逐字重叠，同源语料=域内，不能当域外泛化基准**。verdict 优先级：in-domain risk > constructed/translated labels（natural_gold 多为 False）> provenance unknown > clean（仍须 `contamination_audit` 查文本泄漏）。`--fail-on-source-match` 命中 exit 1。依据 r513/r514：n05 属 g05 同源(N03)域内、n05_v2/n03 为 CFEVER 译粤，零文本重叠仍非公平集。CLI：`python -m yuejian_tools.split_provenance_audit --eval e.jsonl [--train t.jsonl] [--fail-on-source-match]`。
- `test_split_provenance_audit.py` 11 项；全量 **956 通过**。

## 0.5.71 - 2026-12-26
- **新增工具 `span_context_audit`（span 定位对 context 的依赖审计，第 99 个工具）**：输入每行 `gold` / `with_context` / `without_context` 的字符 span；输出两条件的 char-P/R/F1、delta_F1、precision_gap 与 verdict（`context_load_bearing` / `context_hurts` / `robust` / `mixed`）。delta_F1 ≥ gap(默认 .20) 即判"分数依赖源文 context"，不得当作纯输入能力。依据 r502（粤语 span 带 context .9916 但无 context 崩到 .1352）。CLI：`python -m yuejian_tools.span_context_audit --in rows.jsonl [--load-bearing-gap .20]`，load-bearing 时 exit 1。
- `test_span_context_audit.py` 5 述；全量 **945 通过**。

## 0.5.70 - 2026-12-26
- **新增工具 `seed_stability`（多 seed 结论出货闸，第 98 个工具）**：输入各指标逐 seed 效果值，输出 n/mean/样本 sd/min/max/bootstrap 95% CI/同号性/verdict（`stable_positive|stable_negative|unstable|insufficient_seeds`）；仅当每指标 ≥min_seeds(3) 且同号且 CI 不含 0 才 `all_shippable`，否则 exit 1，可作 CI 闸。动机（r497→r498）：单 seed A/B +7.2pp 三 seed 后 −1.0pp±1.45pp 不稳定，此工具把"3 seed 且同号"铁律变成可执行检查。
- `test_seed_stability.py` 5 述；全量 **940 通过**。

## 0.5.69 - 2026-12-26
- **新增工具 `span_pool_audit`（span 监督密度审计，第 97 个工具）**：对一个 span 训练池按桶报 n / span 承载数 / 承载率 / span 总数 / 均值 / 坐标越界数，承载率 < `--min-ratio`（默认 .5）的桶标 `diluted`（空标签行教 all-zero）；有稀释桶则 exit 1。动机（r496）：M2 净池 25963 行仅 **19.4%** 带 span（normal_hard_normal 0%、replay_expand 24.5%、narrow_proof 100%），全量训练会被 80.6% 空标签稀释——先审计再烧 GPU。
- `test_span_pool_audit.py` 3 述；全量 **934 通过**。

## 0.5.68 - 2026-12-26
- **新增可部署 V9 服务策略工件 `examples/service_v9_policy.json`**：编码 r493 语言相关结论——粤语场景（`YUE_tristate_knob_on`，臂A conf.95）启用 `autocalib down_insufficient .5`；中文场景于固定 .95 闸门下**禁用**（文档说明，dev2 probs 不入 examples）。
- 可复现索引第 10 项（覆盖 .7103 / auto_acc .9612）+ 守卫测试；`test_reproducible_results_index` +1 述；全量 **931 通过**。

## 0.5.67 - 2026-12-26
- **`knob_audit` 增加可选闸门（服务）指标**：`--gate-conf/--gate-margin`，报告每集闸门前后的覆盖率/覆盖精度，并给**等覆盖率精度**（matched_coverage_acc_after）与 `matched_acc_delta`；`summary.gate.any_gate_harmful` 标出某集等覆盖精度跌 >1pp。动机（r493）：压 insufficient 在**中文 dev2 闸门下有害**（s43 matched −2.84pp、覆盖 .289→.086）而在**粤语 n05 利好**（+1~2pp、覆盖不降）——macro 无伤害 ≠ 闸门无伤害，语言相关。
- `test_knob_audit.py` +1 述（4 述）；全量 **930 通过**。

## 0.5.66 - 2026-12-26
- **修复 `contamination_audit` 短文本近重复假阳性**：新增 `--near-minlen`（默认 48 规范化字符）；不足该长度的 claim/evidence 跳过启发式 near-dup 层（记入 `near_skipped_short`），不再误报。来源：M2 净池泄漏审计中 dev2 15 条 insuff 行 32 字模板残句 `{{Infobox Roman Catholic diocese` 被 12-gram 覆盖率虚高成假阳性；修复后 dev2/n03_v2/n05 三集 exact=0、flagged=0。
- `test_contamination_audit.py` +1 述（11 述）；全量 **929 通过**。

## 0.5.65 - 2026-12-26
- **新增工具 `results_dashboard`（审计可视化，第 96 个工具）**：把 `knob_audit` 等审计 JSON 渲染成**单张自包含 HTML**（per-class F1 前后条形 + macro Δ + 无伤害/有类下跌徽标），无 JS、无外部资源，可直接随参赛材料打开。`--in a.json [--in b.json ...] --out dash.html`。
- `test_results_dashboard.py` 3 述；全量 **928 通过**。

## 0.5.64 - 2026-12-26
- **新增工具 `knob_audit`（无伤害/原能力保持审计，第 95 个工具）**：把后处理旋钮（压过预测类/护栏抬欠预测类）应用到**多个**评测集，逐集逐类 F1 前后对比，`harmful_classes` 标出下跌 >tol 的类、`summary.any_harmful` 汇总。`--set name|DATA|PROBS`（可重复）× `--down-insufficient/--target/--trigger/--weight/--ratio/--tol`。用于"涨 macro 但打垮某类"的安全闸。依据 r488（压 insufficient .5 在 dev2×3+n05×3 均值 +1.29pp、0 类受伤）。
- 可复现索引增第 9 项；`test_knob_audit.py` 3 述；全量 **925 通过**。

## 0.5.63 - 2026-12-26
- **可复现结果索引扩容 + 漂移守卫测试**：`docs/REPRODUCIBLE_RESULTS.md` 新增第 7 项（`calib_auto --target-class refutes --down-insufficient .5` → macro .8474→.8561 +0.87pp）与第 8 项（`service_pipeline --config examples/service_autocalib_demo.json` → model_acc .8621、auto 覆盖 .7931/acc .9304）。新增 `examples/service_autocalib_demo.json` 与守卫测试 `test_reproducible_results_index.py`（3 述：引用文件必须存在 + 第7/8项离线命令数值锁定防漂移）。
- 全量 **922 通过**。

## 0.5.62 - 2026-12-26
- **`service_config` 增 `autocalib` 场景块（把"压过预测类"科研插件接入场景配置）**：每场景可写 `"autocalib": {"target","trigger","weight","ratio","down_insufficient"}`，`service_pipeline --config` 在温度/platt 之后自动应用 `calib_auto.adjust_probs` 并写入 `rep.auto_calib`。简化部署已验证的稳健旋钮（r472/r483），无需手写 `--auto-calib` 参数。校验范围（target∈标签集、trigger∈(0,1]、weight∈[1,10]、ratio∈[0,1]、down_insufficient∈(0,1]）。
- `test_service_config_autocalib.py` 4 述；全量 **919 通过**。

## 0.5.61 - 2026-12-26
- **`calib_auto` 泛化目标类（`--target-class`，默认 supports）**：护栏抬升对象可为任意类（如粤语迁移里的 `refutes`），触发用 `mean_p_<target><trigger`；`adjust_probs`/`calibrate` 增 `target_class` 参数并报 `mean_p_target`。`calib_audit_report`/`service_pipeline` 同步 `--target-class`/`--ac-target` 透传。**后处理旋钮，非模型能力**。依据 r483（中粤迁移：压 insufficient +0.97pp 3/3）。
- `test_calib_auto_target.py` 3 述；全量 **915 通过**。

## 0.5.60 - 2026-12-26
- **新增 `calib_audit_report`（校准 + 数据审计一体化离线报告）**：一次输入 `--data` + ≥1 个 `--probs` 视图，输出 JSON/HTML 工作台报告——各视图 macro-F1/accuracy（error_attrib.diagnose）、label-free 自动校准决策与 macro 前后（calib_auto.adjust_probs）、≥2 视图时多视图标签噪声分桶（error_attrib.triage）。把 r468–r481 的有效插件串成可复现交付。自包含 HTML、纯离线。
- `test_calib_audit_report.py` 4 述；全量 **912 通过**；工具 **94** 个。

## 0.5.59 - 2026-12-26
- **`error_attrib` 增 `triage` 子命令（多视图标签噪声分桶，r479）**：输入同一批数据的 ≥2 个概率视图（多 seed / 多模型），对某一 gold 类（如 supports）按"跨视图一致性 + 2-gram 重叠"分桶：correct_multiview / recoverable_multiview / unstable / hard_representation / suspected_label_noise，并报 `recall_if_exclude_suspected`。**一致性=标签噪声代理，非金标裁定**。
- `test_error_attrib_triage.py` 3 述；全量 **908 通过**。

## 0.5.58 - 2026-12-26
- **`service_pipeline.py` 接入自动校准插件（`--auto-calib`）**：把 r468–r477 的 `calib_auto` 作为生产开关接进服务流水线——按整批 `mean_p_supports<--ac-trigger`(.28) 决定是否护栏式抬 supports（`--ac-weight` 2.5/`--ac-ratio` .6），可选 `--ac-down-insufficient` 压过度预测 insufficient；调整后 probs 重归一，下游 conf/margin 一致；报告新增 `auto_calib`（enabled/proxies）。`calib_auto` 增 `adjust_probs()` 返回调整行。**场景开关、非全局增益**。
- `test_auto_calib_pipeline.py` 4 述；全量 **905 通过**。

## 0.5.57 - 2026-12-26
- **`calib_auto` 增 `--down-insufficient <w<1>`**：先按 `prior_adjust` 式下压过度预测的 `insufficient`（×w），再叠加门控式 supports 抬权（`mean_p_supports<trigger` 且 supports 为接近次高）。两者可单独或组合使用；报告新增 `down_insufficient_changed`。依据 r472（压 insufficient 是最稳健单操作 4/5 集；组合在部分集协同）。
- `test_calib_auto.py` 6 述（含压 ins 恢复 supports / 关闭不变）；全量 **901 通过**。

## 0.5.56 - 2026-12-26
- **新增 `tools/calib_auto.py`（无标签自动校准 / 场景开关）**：三态模型在"证据稀疏/信息框"语料上会过度保守（过度判 insufficient/refutes，supports 召回低），在已均衡语料上再抬 supports 会掉分。本工具**只读模型输出**：算 `mean_p_supports`（及 pred-supports%/pred-insuff%/mean_max_prob），**低于 `--trigger`（默认 .28）才启用**，并只对"supports 是接近次高（≥`--ratio`·p_top，默认 .6）"的行做护栏式抬权（`--weight` 默认 2.5）。有 gold 时输出前后 macroF1/逐类。纯 stdlib、`utf-8-sig`。
- 依据 r468–r470（触发阈值在 5 个同域子集上拟合，启发式、需按语料复核）。
- `test_calib_auto.py` 4 述；全量 **899 通过**。

## 0.5.55 - 2026-12-26
- **新增 `tools/error_attrib.py`（错误归因）**：给定标注集 + 一个模型的概率，输出混淆矩阵 + 逐类 P/R/F1，并对指定 `--label`（如 `refutes`）的错误按**表面证据充分性**拆成两类：`error/low_evidence_artifact`（证据稀疏：2-gram 重合 < `--overlap-min` 且 claim 数字覆盖 < `--digitcov-min` ⇒ 判其它标签、常为 insufficient 其实可辩护 ⇒ 疑构造/标签瑕疵）与 `error/fine_conflict_missed`（证据重合/含 claim 数字但仍漏判 ⇒ 真模型弱）。每桶报 n / 平均置信 / 平均重合 / 平均数字覆盖 / 预测分布。纯 stdlib。
- 随包真实数据复现 r461+r462：`n05_ref_eval.jsonl`（145 粤语三态受控集）+ `n05_ref_probs_s17.jsonl` → acc .8552 / macroF1 .8474 / refutes 召回 .6458；refutes 桶 **正确 31 / 疑标签瑕疵 6（全→insufficient、重合 .088、数字覆盖 0）/ 真冲突漏判 11（9→supports、2→insufficient）**。
- `test_error_attrib.py` 3 述；全量 **895 通过**。

## 0.5.54 - 2026-12-26
- **`cross_model_agree` 增 `--target NAME` 误差分解**：把目标模型的误判（相对 assumed 标签）拆成【候选标签噪声】（≥`--consensus-min`（默认 2）个其它模型也判非标签 ⇒ 该对其实相关、标签本身错）与【真误差/目标特异】（附和的其他模型不足）。输出 `decomposition`：整体 + 按噪声桶的 `target_fp / label_noise_fp / genuine_fp / label_noise_share_of_fp / genuine_rate`。
- 随包真实数据复现研究 r458：`--target g25` → 整体 27 FP = **17 标签噪声 + 10 真误差**（噪声占 63.0%，真误差率 4.67%）；干净桶 3 FP 全为真误差（0 噪声），高重叠桶 24 = 17 噪声 + 7 真误差。
- `test_cross_model_agree.py` +2 述（合成分解 + 真实数据分解）；全量 **892 通过**。

## 0.5.53 - 2026-12-26
- **新增 `tools/cross_model_agree.py`：多模型鲁棒性 + 一致性筛查（区分"模型误差"与"候选标签噪声"）**。给定一份构造候选集（每项含 assumed 标签 + 噪声代理如 char_jaccard）与多个模型在同一批上的 argmax 概率，报告**每个模型整体/分桶误判率**，以及**跨模型一致性**（任一/≥2/全部模型判"非 assumed"的条数与比例）。若多模型一致判"非不足"，则更可能是候选本身相关（标签噪声）而非模型弱。纯 stdlib、导入不拉 torch；`_NOT_gold=true`（鲁棒性筛查、非金标）。CLI：`python -m yuejian_tools.cross_model_agree screen --cands c.jsonl --probs g25=p1.jsonl --probs g22=p2.jsonl [--label-key --noise-key --thresholds --out]`。
- 随包真实数据回收：`examples/data/{cm_cands.jsonl,cm_probs_g25.jsonl,cm_probs_g22.jsonl,cm_probs_g18b.jsonl}`（214 自然粤语 insufficient 候选 + 3 模型概率）→ 复现研究 r453：干净桶(≤0.10) g25/g22/g18b 误判 3/0/0；高重叠桶(>0.10) **≥2 模型一致判"非不足" 30/89、三模型全一致 17/89**、干净桶 ≥2 一致 0（回归测锁死）。
- 新增 `test_cross_model_agree.py`（4 述）；全量单测 **890 通过**。

## 0.5.52 - 2026-12-26
- **`robust_screen screen` 增"服务闸门"评估**：新增 `--gate-conf F` / `--gate-margin F`——模拟部署闸门（accept 需 `max_prob≥conf` 且 `top1−top2≥margin`），在整体与各噪声桶上报告**覆盖率 / 自动接受数 / 接受集错误率**；并给 `by_noise` 每桶补 `mean_conf` / `mean_margin`，把"数据鲁棒性"直接接到"服务闸门安全"（研究 r451 G1 S2-v2 闸门分析的软件化）。
- 随包真实数据回收锁死：`screen --gate-conf 0.90 --gate-margin 0.00` → 干净桶（≤0.10）覆盖 **92.7%（51/55）**、接受集错误 **0.0%**、整体接受集错误 7.46%。
- 新增 2 述（gate 只接受高置信、随包真实数据 gate 回收）；`test_robust_screen.py` 9 述；全量单测 **886 通过**。

## 0.5.51 - 2026-12-26
- **新增 `tools/robust_screen.py`：构造候选的鲁棒性/误报筛查（AI 可靠性测试）**。`construct` 子命令把自然语句池按"多句页"构造**同页异句候选**（evidence 取同页字符重叠最小句，`assumed_relation` 默认 insufficient，**`_NOT_gold=true`** 构造标签）；`screen` 子命令对给定 `{id,order,probs}` 概率文件算 argmax，报告**整体误判率 + 预测分布 + 按噪声代理（char_jaccard）分桶误判率**，把"模型误差"与"候选标签噪声"分开。纯 stdlib、模块导入不拉 torch。诚实定位：构造候选集是**鲁棒性初筛、非金标评测**。
- 随包真实数据复现：`examples/data/{s2_cands_110.jsonl,s2_g25_probs.jsonl}`（G1-S2 真实自然粤语 110 条 insufficient 候选 + g25 概率）→ `screen` 复现整体误判率 **0.2091**、**干净桶（重叠≤0.10, n=55）误判率 0.0182**（与 G1-S2 研究一致，回归测锁死）。
- 新增 `test_robust_screen.py`（7 述：同页配对/单句页跳过/长度过滤/char_jaccard/argmax/FP 分桶/真实数据 CLI 复现 `.2091/.0182`/construct CLI）；全量单测 **884 通过**。
- CLI：`python -m yuejian_tools.robust_screen construct --sentences s.jsonl --out c.jsonl` / `... screen --cands c.jsonl --probs p.jsonl --thresholds 0.10 [--out r.json]`。

## 0.5.50 - 2026-12-26
- **新增 `tools/gen_judge_eval.py`：通用生成式 LLM / 任意文本预测器的证据判别评测**，填工作台"多模型/API"缺口（既有工具只覆盖 encoder 选择器）。给定带标签集，跑判官并报告 **关系 macro-F1**（supports/refutes/insufficient，含 per-class recall、gold 分布）或 **证据选择 selector_acc**（候选确定性洗牌去位置偏置）。设计铁律同全仓：模块导入**不拉 torch**（核心纯 stdlib，模型经 `predict_fn` 注入）；`make_hf_predictor` 为可选懒加载后端（AutoModelForCausalLM，关 thinking）；**失败/空/不可解析=计错、绝不静默当对**。CLI：`python -m yuejian_tools.gen_judge_eval --self-test` / `--demo --task relation|select` / `--task relation|select --data d.jsonl --model DIR --out r.json`。
- 新增 `test_gen_judge_eval.py`（28 述：norm_label/parse_pick/macro_f1 完美与全错与部分已知、prompt 构建、HF 懒加载、evaluate 的 raising/empty 计错、select 正确/错位/不可解析、span char_span_prf/locate/parse/merge/evaluate+raising、difflib 基线、随包真实数据复现 .3325、CLI self-test/demo/缺参返回 2/离线 baseline、HTML 报告 relation/select/span/CLI 写文件）；全量单测 **877 通过**。
- **接入一键 demo**：`examples/run_demos.py` 增 `gen_judge_eval --demo --task relation|select|span` 三行（模拟预测器，离线，含 `--html`），`examples/README.md` 升为八个核心 Demo 并补真实数据用法，`test_showcase_docs.py` 的 `DEMO_TOOLS` 纳入 `gen_judge_eval`。
- **内联 SVG 可视化 HTML 报告**：`--html PATH` 生成自包含离线报告（relation：per-class F1 条形图 + 3×3 混淆矩阵 + macro-F1/acc；select：selector_acc 条；span：char-P/R/F1 条），图表只含数值不含原文，可安全分享演示。全量单测仍全绿。
- **新增 `--task span`（字符定位评测）**：把生成式判官的"引用原文片段"输出解析为字符偏移，与金标 `gold_spans` 算 **字符级 P/R/F1**（`char_span_prf`）+ 行级 macro-F1 + 覆盖率；`无误/无错`→空预测、找不到的片段计漏（不伪造）；数据模式 `{id,answer,context,gold_spans}`（偏移针对 answer）。填补工作台"证据定位统一评测"缺口，可直接评测 Qwen 等生成式模型或任意 quote 预测器。
- **内置 difflib 确定性基线 + 随包真实粤语样例**：`--task span --baseline difflib` 用字符 diff（answer vs 另一来源版本）作基线，**无需模型/GPU 即可离线跑**；随包附 `examples/data/span_valslice_150.jsonl`（真实粤语证据定位 150 抽样，含金标）可一键复现 char-F1=**0.3325**（与 QMAX-02 研究一致，回归测锁死）。便于离线展示与对照。
## 0.5.48 - 2026-12-26
- **新增 `tools/select_riskcov.py`：选择器风险-覆盖（选择性弃权）可靠性测试**。给定关系证据 dump（候选带 g25 probs + 正确性）与一个或多个外部选择器分数（`--scores name=path`，可重复），按选择器自身置信（top1−top2 分差）从高到低接受，输出**覆盖率曲线**（选择精度 / 端到端关系准确率）与**信任闸门**（达到目标精度如 .95 时的最大自动覆盖率）。离线确定、纯 stdlib、含可选离线 HTML（内联 SVG 精度曲线）。把 RISKCOVERAGE_20261226 研究（自动覆盖 50% 精度 .883）接入工作台。
- 新增 `test_select_riskcov.py`（4 测试：100% 精度=整体、单调、错误行计、CLI demo）；全量单测 **845 通过**。CLI：`python tools/select_riskcov.py --dump d.jsonl --scores listwise=s.jsonl --out r.json --html r.html`。

## 0.5.47 - 2026-12-26
- **`tools/service_select_judge.py` 增加"选择器对比小结"**：在 K=Kmax 处给出每个选择器（coverage 基线 + 所有注入的外部选择器）的 `selector_acc`、`selected_acc` 及 **Δselacc vs coverage**，标注 best，渲染到 HTML 并把 `selector_summary` 写入 `--json_out`。这样多选择器（如 v2 逐点 vs listwise）一眼可见相对增益，`--rel_scores` 支持重复注入多臂。向后兼容（无外部选择器时小结不出）。
- 集成 r419 **listwise 重排器（LISTWISE_20261226，有效）** 作为新选择臂：真实分数经工作台生成对比 HTML（coverage vs v2 vs listwise vs oracle）。扩展 `test_service_select_judge.py`（小结结构 + Δ=0 正确 + HTML 含小结）；全量单测 **841 通过**。

## 0.5.46 - 2026-12-25
- **`tools/service_select_judge.py` 扩展：可选外部选择器 arm（模型适配 → 可视化）**。新增 `--rel_scores name=path.jsonl`（可重复，`{id,scores[]}` 每候选分数），把**任意外部关系选择器**（如训练 cross-encoder 重排器 RERANKER2_20261225）作为额外曲线/列，与训练无关覆盖度基线、oracle、all_mean 并排渲染在同一离线 HTML（内联 SVG，无外部依赖）。外部选择用 `rerank_select.evaluate` 同口径计算；图仍只含曲线数值、不含原文。这样"训练重排器→适配层→服务可视化"闭环，可直接作演示/参赛材料。
- 扩展 `test_service_select_judge.py`（新增外部选择器=覆盖度时逐值相等 + 渲染含 `sel:` 系列），全量单测 **840 通过**。CLI：`python tools/service_select_judge.py --rel_dump rel.jsonl --rel_scores rerank2=s.jsonl --out cmp.html`。

## 0.5.45 - 2026-12-25
- **新增工具 `tools/rerank_select.py`（可插拔外部证据选择器评估 / 模型适配插件接口）**：把**任意**证据选择模型（训练重排器 / LLM / API）插入工作台，量化其"选证据"对验证准确率的恢复程度（对比 oracle 上界与训练无关覆盖度基线）。四种后端：`coverage`（内置训练无关基线）、`scores`（离线 `{id,scores[]}` 注入）、`python`（`module:func(claim,texts)->[scores]`）、`command`（任意 CLI/API 实现 JSON-lines ABI：stdin `{id,claim,texts[]}`→stdout `{id,scores[]}`）。设计铁律：**失败即 error 计行、绝不静默当预测**；默认离线确定（`--demo` 无网络）。报告逐 K 的 oracle/all_mean/coverage_selected/coverage_selector_acc/ext_selected/ext_selector_acc。CLI：`python tools/rerank_select.py --dump d.jsonl --backend command --cmd "python3 scorer.py" --K 1,2,3,4,5`，或 `--backend scores --scores s.jsonl`，或 `--demo`。
- 新增 `test_rerank_select.py`（5 测试：覆盖度自洽/与 rel_evid_stress 基线一致/scores 复现覆盖度/command 后端分歧/错误计行）；全量单测 **839 通过**。

## 0.5.44 - 2026-12-25
- **新增工具 `tools/service_select_judge.py`（两阶段“先选证据→再判断/定位”服务评估 + 离线可视化报告）**：合并 rel_evid_stress 与 span_evid_stress，一次跑出关系+定位两类 K-证据压力曲线，生成**自包含 HTML（内联 SVG，无外部依赖）**，含各臂曲线、K 表与服务裁决（selected vs all 在 Kmax 的对比）。报告只含曲线数值、不含原文，可安全分享/演示。CLI：`python tools/service_select_judge.py --rel_dump rel.jsonl --span_dump span.jsonl --out report.html`（或 `--demo`）。
- 新增 `test_service_select_judge.py`（4 例，含“报告不含原文”守卫）；全量单测增至 834。

## 0.5.43 - 2026-12-25
- **新增工具 `tools/rel_evid_stress.py`（关系级证据压力 K 曲线）**：`span_evid_stress` 的关系孪生。纯 python、关系概率注入式。给定每条 claim 的候选证据及其 (supports/refutes/insufficient) 概率 dump，对 K=1..N 条证据算四臂：`oracle`(仅正确证据)、`all_mean`(全证据均值→argmax)、`all_maxcf`(取最自信证据)、`selected`(claim 覆盖度选 top-1)，报各臂准确率+selector_acc。复刻研究 SELECTION_PREREQ_20261225：全证据混 1 条干扰准确率 .807→.402，覆盖度选择器≈oracle .80。CLI：`python tools/rel_evid_stress.py --demo` / `--dump file.jsonl --K 1,2,3,4,5`。
- 新增 `test_rel_evid_stress.py`（7 例，ML-free）；全量单测增至 830。

## 0.5.42 - 2026-12-25
- **新增工具 `tools/span_evid_stress.py`（字符定位级证据压力测试）**：纯 python、无第三方依赖、char-prob 注入式。给定每条 answer 的逐字符"幻觉/无据"概率 dump（schema 见模块 docstring），对 K=1..N 条证据（正确+干扰）计算三臂 char AP/best-F1：`oracle`(仅正确证据上界)、`all`(全证据逐字符取 max)、`selected`(按答案覆盖度选 top-1 passage)，并报 selector_acc。复刻研究 EVIDSTRESS_20261225 的实测：全证据混入 1 条干扰即崩(AP .529→.279)，覆盖度选择器近无损恢复(≈oracle, 选对率 .98)。CLI：`python tools/span_evid_stress.py --demo` / `--dump file.jsonl --K 1,2,3,4`。
- 新增 `test_span_evid_stress.py`（8 例，ML-free）；全量单测增至 823。

## 0.5.41 - 2026-12-25
- **Real fix — `span_backend.predict` no longer silently scores on EMPTY context when the sample uses `context` instead of `evidence`.** RAGTruth-style datasets put passages under `context`; the old `predict` only read `evidence`, so such a sample was run with an empty passage block and produced a *wrong* prediction with **no error** (this bit the r394 localization run). Added `context_texts(sample)` which prefers `evidence` but falls back to `context` (string or list, dict/str entries), and returns `[""]` only when neither is present (answer-only). 5 new unit tests (`test_span_backend` 26→31 OK). Backward compatible.

## 0.5.40 - 2026-12-25
- **New research-plugin tool `collab_gate.py` (cross-model conditional collaboration gate).** Ports the validated §3 arm (r391/r392) into the workbench as a **model-agnostic** CLI: feed two models' per-item relation probabilities (`--probs-a` primary, `--probs-b` secondary; rows may be `{id,gold?,order?,probs[3]}` or relation-preds `{id,scores[3]}`), and it **auto-accepts when the two argmax agree, sends the item to human review when they disagree**, with an optional `--conf-accept` high-confidence-primary overrule. Outputs a per-sample trace (a_label/b_label/conf_a/decision/reason) + summary (auto_cov, handoff_rate, a_acc, b_acc, auto_acc, handoff_acc_ifA/ifB) + offline HTML (`--html`). Rationale: naive probability fusion helps Chinese but collapses Cantonese (r391 .8105→.30–.53); the agreement→handoff gate trades coverage for safety and kept Cantonese auto accuracy at .79–.84. **Cross-impl verified** on dev2 (g25s4500_s17 vs L55 s17: auto_cov .8882 / auto_acc .9043 / handoff .1118, identical to research). 9 new unit tests. Auto-packaged as `yuejian_tools.collab_gate`.

## 0.5.39 - 2026-12-25
- **New research-plugin tool `emc_select.py` (multi-evidence aggregation & selection: MAX vs EMC).** Ports the validated Rank-EMC plugin (`service_emc.py`, I09/I10) into the workbench as a **model-agnostic** CLI: input rows `{id,gold?,evidences:[{entail,contradict,neutral,own?,text?}]}` (probabilities from *any* backend/API; optional `--thr`), output a **per-sample trace** (`max`/`emc` label + cited index) + summary (acc_max/acc_emc, fixed/broke, decided) + optional offline HTML (`--html`). EMC decides by max-entail vs max-contradict across sentences (neutral/insufficient only when both are below threshold), so a high-neutral distractor no longer vetoes a genuine sentence. **Cross-implementation equivalence verified:** on the real R1 per-evidence probabilities (n03_v2 sub48, K=1 distractor) the tool reproduces the research service *exactly* (acc MAX .7917 / EMC .8958, fixed 6 / broke 1). The gain appears **only under distractors** (no-distractor MAX==EMC) and is documented as such. 9 new unit tests; full suite **801 OK**. Auto-packaged as `yuejian_tools.emc_select` (package-dir tools).

## 0.5.38 - 2026-12-25
- **Statistical-rigour fix (`paired_test.py`) — a non-significant McNemar p can no longer be silently read as "equivalent / no regression".** `compare()` already ran the exact McNemar on per-item **correctness** (discordant b/c), never on macro-F1; it now also reports `discordant_rate` and an approximate **`mde`** (minimum detectable accuracy difference ≈ `2.8·√(p_d/n)` at α=.05 / power .80), plus a `note` stating that `p>=.05` means *no difference was detected at this n* — **not** equivalence or proof of no regression. Two guard tests lock that McNemar counts item correctness and that `mde`/`note` are present. `test_paired_test`+`test_ab_seeds` 20 OK.

## 0.5.37 - 2026-12-25
- **Fail-closed egress fix — `api_backend.py` real network now requires explicit `G_REMOTE` authorization.** Previously a run without `--dry-run` POSTed to the configured `base_url` with no authorization check, i.e. "unauthorized ⇒ zero external calls" was not actually enforced. Now `predict()` **raises `PermissionError` before any request** unless `G_REMOTE` is an affirmative value (`1/true/yes/on/authorized`); the CLI prints `g_remote_not_authorized` and **exits 3 with nothing sent**; `--dry-run` and test-injected openers (no real egress) always work. 3 new unit tests (fail-closed no-network, CLI exit 3, dry-run unaffected); `test_api_backend` 12 OK.
- **sdist published and install-verified.** `yuejian_eval-0.5.37.tar.gz` (748,494 B, sha256 `7d6e58598fdf007827bd5bf5a36d6d0ccfbb6f24a7bc2da1dbeb51d215a82fae`) built via the setuptools PEP 517 backend; `pip install --no-index --no-deps --no-build-isolation --target <t> <sdist>` succeeds offline and `python -m yuejian_eval --version` → 0.5.37. Wheel **and** sdist now buildable/installable at the same version.
- **Cross-platform user-flow receipt (Linux).** The W04 real user-operation receipt (`scripts/w04_user_receipt.py`) re-run on the **installed wheel under Linux** (`/usr/bin/python3`, neutral cwd, `PYTHONPATH=target`): all checks green, span F1 `.8676` / stress acc `.9286` identical to Windows. Receipt `scripts/w04_receipt_linux.json`.

## 0.5.36 - 2026-12-25
- **P0 fix — `branch_align.py` no longer passes a common-row intersection off as the system metric.** The paired McNemar verdict and intersection accuracy remain, but are now clearly a *paired diagnostic*. Added per-branch `coverage` (covered / missing / extra ids), a **full-denominator `metrics_full` where a gold row with no prediction counts as WRONG** (never silently dropped), `coverage_ok`, `warnings`, duplicate-id rejection (silent last-wins would corrupt the denominator), and a `--strict` CLI flag that exits non-zero when branches do not all cover the full gold id set. Backward compatible: `n`/`metrics`/`pairs` keep their intersection meaning. Tests 7→ OK.

## 0.5.35 - 2026-12-25
- **P0 fix — relation-only truth is no longer faked as spans (cfever_to_samples + schema + evaluate).** 0.5.33's `cfever_to_samples.py` put a whole-answer placeholder span on `refutes`, an empty span on `supports`, and an empty `evidence_ids` on `insufficient`, i.e. it turned a sentence-level relation label into pseudo span/citation truth. Now:
  - `reference.spans` / `reference.evidence_ids` are **null = unknown** for every relation (supports included, unless a source proves an empty span); the old "refutes ⇔ non-empty spans" schema rule is removed. `provided_evidence_ids` preserves the actual input evidence ids (known) and `relation_only: true` is set.
  - `evaluate()` counts relation metrics normally, but a null (unknown) span/evidence reference is **excluded from the span/citation denominator → NA, not 0**; `span_ok`/`citation_ok` are `None` (unknown) rather than `False`. A *known* empty list `[]` is still scored as known-empty (distinct from null). New fields `char_scored`, `span_scored`, `span_unknown`.
  - Renderer shows "（证据引用未知）" for unknown citations and marks nothing for unknown spans.
  - Training admission rejects a `relation_only` reference that still carries a fabricated span.
- Backward compatible for all known-span datasets (refutes/supports with real span lists behave exactly as before). **782 tests OK**; `verify_install` ok.

## 0.5.34 - 2026-12-25
- New tool `pr_metrics.py`: row-level **average precision reported together with equal-FPR F1** (and the false-alarm cost of the unconstrained best-F1 point), one-vs-rest per class (`--positive`) or macro over all classes (`--macro`), with `--fail-on-ap-below` / `--fail-on-eq-fpr-f1-below` release gates. Fills the README Scope "AP 待开发" gap; undefined denominators (no positives → AP, no negatives → FPR) are reported as **null, never 0**.
- Dogfooded on real V9 dev2 dumps (2,800 rows, 3-class): baseline g25s4500 **macro AP .8960 / equal-FPR F1@5% .8110** vs Erlangshen-330M capacity arm **macro AP .8962 (ranking ~flat) / equal-FPR F1@5% .8313 (+2.0pp at the operating point)** — exactly the AP-vs-equal-FPR split this discipline exists to expose.
- 10 new unit tests (`test_pr_metrics.py`).

## 0.5.33 - 2026-12-25

Four additive workbench tools that turn milestone-B research findings into reusable, ML-free CI pieces
(each with unit tests; no core loader change; existing behaviour untouched).

- `tools/evidence_stress.py` — **multi-evidence pressure test + training-free evidence select**. The measured
  failure mode is attention *dilution* as passages grow (not truncation: maxlen 2048 is no better), and selecting
  the single passage most lexically overlapping the claim (bigram-Jaccard top-1) recovers accuracy to within ~0.5pp
  of the single-evidence ceiling (`--multi-evidence`). Pure-python; the scorer is injected so it runs with a
  deterministic stub in CI or any real backend.
- `tools/backend_preflight.py` — **fail loud instead of silently scoring nothing**. `assert_backend_available()`
  raises with the reason when torch is missing, disabled by transformers (e.g. the torch>=2.6 pin), or the model
  classes are unavailable — so a "coverage 0.0 / still wrote a report" run is caught before it is mistaken for success.
- `tools/branch_align.py` — **same-gold / same-denominator alignment of multiple prediction branches** with a paired
  McNemar net-fix / net-harm verdict. Dogfooded on the real CFEVER span->evidence branches (s17): single .8618, base6
  .6185, select6 .8570; single vs base6 −24.33pp p~0 (net_harm), base6 vs select6 +23.85pp p~0 (net_fix), single vs
  select6 −0.48pp p=.031 (selection recovers all but 6 items, still a hair below no-dilution).
- `tools/cfever_to_samples.py` — **ingest sentence-level relation-only open datasets** (CFEVER / RAGTruth-NLI) into
  schema-valid samples. `refutes` gets a whole-answer placeholder span (Unicode-span check passes; span metrics are
  meaningless for such data — use relation metrics only), `supports` empty spans, `insufficient` empty evidence_ids.
  Verified end-to-end: installed wheel runs CFEVER natural test (1266 rows) one-click, coverage 1.0, independent
  acc .8618, match:true.

## 0.5.32 - 2026-12-24

`tools/error_anatomy.py`: is a class's error budget a threshold job or a training job?

- For every gold class: confusion pairs, error count, and the **margin** (p(best) - p(runner-up)) distribution of
  exactly the errors. Errors within `--close-margin` of the boundary are `close calls` (a threshold / prior /
  temperature change has somewhere to bite); the rest are **confident errors** that calibration cannot reach.
- Per-class verdict `threshold_may_help` (>50% close calls) vs `representation`, plus a dataset-level verdict, so the
  next repair budget is chosen by evidence instead of by habit.
- `--samples` joins claim/evidence text to report two cheap covariates per class (evidence length, claim-evidence
  character-2-gram Jaccard) because "errors are short and lexically disjoint" is itself a mechanism hint.
- `--fail-on-confident-share PP` exits 1 when the confident share (percent) exceeds PP: a release job can refuse a
  "just recalibrate it" plan when the errors are demonstrably not near the boundary.
- 11 tests, smoke gate 82 (750 total). Dogfooded on the real L50 finding: dev2 with g25s4500 shows supports->insufficient
  errors at median margin .632 with only 8% close calls and shorter, lexically more disjoint evidence (.159 vs .234
  Jaccard) -> verdict `representation`; insuff recall 1.00 with precision .865 (over-abstention). Same numbers as the
  research run, recomputed from the shipped wheel.

## 0.5.31 — 2026-12-24

`tools/abstain_audit.py`: did a three-class gain come from learning to abstain?

- Reports **two views of the same rows**: `three_class` (argmax, what deployment sees) and `two_way`
  (abstention removed: gold-supports/refutes rows only, renormalised over those two classes).  A macro-F1 rise
  bought purely by predicting `insufficient` cannot hide a rotting two-way skill in this report.
- `--baseline old.jsonl` adds a paired McNemar (exact binomial, two-sided) on **both** views, so gains/losses are
  judged on the same items rather than on two independent rates.
- `--fail-on-two-way-drop PP` exits 1 only when the two-way drop exceeds PP points **and** p<0.05 - no gate on noise.
- Tests: 10 cases (the inflation pattern above, renormalisation, insufficient-gold exclusion, per-class F1,
  rows without probs skipped, gate fires / does not fire, out file, bad input).  Smoke gate 81.

Real check (123 real Cantonese, base vs g25s4500, the L49 dumps): three-class .6437 -> .8107 (paired b=12/c=23,
p=.0895); two-way .8842 -> .8316 (delta -5.26pp, b=8/c=3, **p=.2266**) - i.e. the gain is not a trade of two-way
skill for abstention, and the tool refuses to call the small-set drop significant.

## 0.5.30 — 2026-12-24

`tools/contamination_audit.py`: train-vs-evaluation overlap, reported in four independent tiers.

- **`exact_claim`** (危险), **`exact_pair`**, **`exact_evidence`** (byte-identical after stripping every whitespace
  character, so Chinese corpora that differ only in spacing still match), and **`near_dup_*`** (≥ threshold of
  12-char n-grams shared - a hint, not a verdict).  A row may fire several tiers; `flagged_rows` is the union.
- Reads both eval dumps (`claim`/`evidence`) and sample files (`question`/`answer`, evidence as a list of
  strings or of `{"text": ...}` objects).
- `--fail-on exact_claim` exits 1 so a release job can refuse to publish a number that was in the training file.
- Honest limits printed with the report: text-level only; does not catch “same page, different sentence” leakage.
- Tests: 10 cases (spacing-only match, each tier isolated, threshold sensitivity, samples schema, CLI gating,
  unusable input).  New smoke gate: 80 total.

Measured on the real V9 training file (28,235 rows) against the four reported eval sets: no evaluation claim appears
verbatim; overlap is 37/2800 on dev2 (1.32%, 8 exact-evidence + 28 near-duplicate + 1 near-duplicate claim),
4/600 on n03_v2b, 0/230 n03_v2, 0/180 n03_v1 and **0/123 on the real Cantonese set**.  Dropping the flagged rows
moves every metric by ≤ 0.14pp, so the published conclusions stand.

## 0.5.29 — 2026-12-24

`tools/gate_fit.py`: the auto-archive gate (`conf>=` / `margin>=`) becomes a fitted, per-artifact object
instead of a constant that gets copied between models.

- **`fit`**: maximise coverage subject to archived accuracy >= target (default .95), per probabilities file;
  returns the gate plus the realised coverage/accuracy, or an explicit `ok: false` when no gate can reach the target.
- **`check`**: score one file under one explicit gate; exits 1 when the target is missed, so a release job can gate on it.
- **`compare`**: quantifies the drop-in fallacy - artifact B under artifact A's gate vs each under its own fitted
  gate - and says `refit required` when transferring silently raised coverage while lowering archived accuracy.
- Rows without gold are counted and skipped rather than scored as errors; the gate is never fitted blind.
- Tests: `test_gate_fit.py` (12 cases, synthetic so no torch needed), incl. one that reproduces the measured L47
  pattern (more coverage, lower archived accuracy) and asserts it is flagged. New smoke gate: 79 total.

Measured on real data (same probs the research side used): g25 1500-step artifact fits `conf>=.86 & margin>=.80`
(dev2 coverage .543, archived acc .950), the 4500-step artifact fits `conf>=.95 & margin>=.00` (.521 / .955);
dropping the newer artifact into the older artifact's gate would archive 70.1% of dev2 at .924 instead of 52.1% at
.955 - exactly the failure `compare` reports as `refit required`.

## 0.5.28 — 2026-12-24

**真实使用中撞到的第二个集成崩溃：`task_stress run` 配 `kind: local_tristate` 后端直接 TypeError。**
`backends.LocalClassificationBackend` 的入口是 `predict(premise, hypothesis)` + `verdict(sample)`，
而 `tools/task_stress.py::run` 只写了 `be.predict(sample)` ⇒
`TypeError: LocalClassificationBackend.predict() missing 1 required positional argument: 'hypothesis'`。
也就是说：**文档里"用本地三态模型跑多源任务压力测试"这条路径，装完轮子根本跑不起来**（源码树里若用
`local_backend` 的同名类则侥幸能跑，所以单测没抓到）。

修法：`run` 走统一入口 `_predict(be, sample)`——适配器有 `verdict` 就用 `verdict(sample)`，
否则回落到 `predict(sample)`（兼容 `local_backend` 的 sample 式接口）。
回归测试 `test_run_prefers_verdict_entry_point` 用"只有 verdict 的 pair 式后端"锁死，防止再退回去。

同轮：706→**707 单测 OK**、78 门 smoke 全过、`verify_install` 全绿；装 wheel 后用真实权重跑通
120 对真实文本任务压力集与 42 对 W03 套件（gold/probe 两路），这是第一个能用本地模型跑通该路径的版本。

## 0.5.27 — 2026-12-24

**真实使用中发现并修掉的输入健壮性缺陷：UTF-8 BOM。** 中文 Windows 上由 Excel / PowerShell `Set-Content` /
`Out-File` / 记事本导出的 JSONL 与 JSON 常带 BOM；此时 `encoding="utf-8"` 会让 `json.loads` 在第 1 行抛
`Unexpected UTF-8 BOM (decode using utf-8-sig)`，而文件在编辑器里看起来完全正常。

这个坑是在把**真实的概率 dump** 喂给 `tools/paired_test.py` 时撞上的（不是构造出来的），因此：

- `tools/` 下 50 个文件的 **66 处读取**统一改为 `utf-8-sig`（严格超集：剥掉 BOM，其余字节不变）；
  **写入仍用 `utf-8`**——写 `utf-8-sig` 会反过来给别人的文件塞 BOM。
- 新增 `test_bom_inputs.py`：①BOM 的预测 dump 能被 `paired_test` 正常配对；②CLI 能读 BOM 的 samples 与
  predictions 并正确计数；③**扫描式守卫**：任何 `tools/*.py` 用裸 `utf-8` 读文件即失败（写模式排除）。
- 706 单测 OK / 78 门 smoke 全过 / `verify_install` 全绿，装 wheel 后用真实权重跑通 123 条真实粤语样本。

## 0.5.26
- **Packaging fix (found by a real install, not by tests):** `labels` was missing from
  `[tool.setuptools] py-modules`, so an installed wheel could not resolve the label order and
  `python -m yuejian_tools.real_backend_check --model-dir ...` died with `ModuleNotFoundError:
  No module named 'labels'`. The source tree hid it because the repo root is on `sys.path`.
- New packaging guard: every root module that a packaged tool imports must be listed in
  `py-modules` (a missing one now fails the suite instead of waiting for a user install).
- Adds a documented real end-to-end run (installed wheel + real tristate weights + real data,
  `docs/REAL_RUN.md`).
- Docs: adds an **English Quickstart** and fixes a stale `0.5.1` wheel filename in the install snippet;
  `docs/RELEASE.md` now carries the 0.5.26 gate numbers (703 tests / 78 smoke gates) and the packaging lesson.

## 0.5.25

### `api_backend`: plug any OpenAI-compatible model into the workbench (offline-testable)
- Fills the "支持多种模型和 API" gap: until now every tool consumed stored scores or a local checkpoint. Now a config plus
  an API key environment variable turns any OpenAI-compatible chat endpoint into normalised predictions
  (`{"id","label","spans","raw","ok","error"}`) that `span_eval` / relation metrics / the HTML report already understand.
- Rules that keep it honest:
  - **A failure is never a result.** Each row ends `ok` or `error` with the failing stage; output that contains no known
    label is `unparsable_label`, *not* silently "insufficient". (`summarize()` reports `error_rate` so a broken endpoint
    cannot masquerade as a low-scoring model.)
  - **The secret lives in the environment, never in the config** - config only names the variable
    (`api_key_env`); tests assert no Authorization header is invented when it is unset.
  - **`--dry-run` renders the exact request and touches no network**, so a user can inspect the prompt before spending a
    token.
  - Retries only on 429/5xx with exponential backoff; other HTTP errors and transport errors are recorded per row.
- Tested against a **local mock HTTP server** (no real network, no credentials): request shape, list-evidence joining,
  retry-then-success, hard-error reporting, unparsable output, mixed-batch summary, CLI exit codes.
- 9 new tests (**702 total**) + a 78th smoke gate. — 2026-12-24

## 0.5.24

### Operating curve + operator decisions (`span_service --curve / --decisions-out / --allow-partial`)
- A service is not a metric: an operator needs to know, at a given threshold, **how much gets auto-flagged, how much gets
  silently archived, and what silence costs**. `route_curve()` sweeps thresholds and reports
  `flagged_share / auto_clean_share / detect / auto_clean_miss (=1-detect) / false_flag_share_of_clean / char F1`.
- Measured on the external 8,000-row slice (4,000 positives, zero overlap with the eval sets):

  | thr | flagged | row detection | **auto-clean miss** | false flags on clean rows | char F1 |
  |---:|---:|---:|---:|---:|---:|
  | .50 | 49.98% | .9995 | **0.05%** | 0.00% | .9960 |
  | .90 | 49.71% | .9942 | 0.58% | 0.00% | .9919 |
  | .99 | 49.44% | .9888 | 1.12% | 0.00% | .9881 |

  **Zero false flags at every threshold on 4,000 clean rows**; the only error of the operating point is the auto-clean
  miss, which is exactly `1 - detection` - so "silence = no contradiction" costs 0.05%-1.12% depending on the gate, and that
  is now a number an operator can choose, not a footnote.
- `--decisions-out` writes `decisions.csv` (task/id/decision/source/row_conf/spans_text/answer) - the human-facing artefact:
  every row is either `flagged` (report the finding) or `auto_clean` (archive), each with provenance. `--allow-partial`
  audits one sub-task of a multi-task config.
- 4 new tests (**693 total**) + a 77th smoke gate (curve monotone, false flags zero at every point, auto-clean miss ==
  1-detect, decisions cover all rows with provenance). — 2026-12-24

## 0.5.23

### External holdout: the assembled chain on 1,000 rows that never touched any previous experiment
- `examples/num_slot/pool_holdout_1k.jsonl`: the first 1,000 rows of `yue_fix_pool_eval` (8,000) - **zero id overlap and
  zero split_group overlap** with yue_test (800) and yue_misattr (870), verified in a test. Selector, rule and model all
  came from earlier rounds, so this run is out of sample.

  | policy | char F1 | clean-row FA | row detect |
  |---|---:|---:|---:|
  | A-L0.10 model, thr .5 | **.9950** | **0.0000** | .9981 |
  | numeric rule (after record selection) | .7232 (P 1.0000 / R .5665) | 0.0000 | .5181 |
  | rule_then_model, gate .95 | .9801 | 0.0000 | .9924 |
  | applicable-record selection | agreement 1.000, coverage 1.000 | - | - |

- **What the external run changes:** the 99% numbers survive on unseen rows (model .9950 with zero false alarms on 475
  clean rows), and it independently reproduces the decision embedded in the config - putting the rule first costs ~1.5 F1
  points here, because the rule can only mark digits while gold spans are token-expanded. So `model_only` for version
  check is now a measured choice on out-of-sample data, not a preference.
- Full 8,000-row run (not shipped: 6 MB of scores): model F1 **.9960** / FA **0.0000**, rule P 1.0000 / R .5830,
  rule_then_model .9736. Rule recall varies with the numeric share of the changed spans (.134 on yue_test, .583 here) -
  reported as data composition, not as a capability change.
- 5 new tests (**689 total**) + a 76th smoke gate that re-asserts all of the above, including the zero-overlap property.
- CAVEAT kept in the report and the test docstring: same generator family (d40k_v4_yue). Zero overlap with the eval sets,
  but not a new domain and not natural Cantonese - a distribution-shift check, not a generalisation proof. — 2026-12-24

## 0.5.22

### Natural-language instruction surfaces for record selection (`record_select` keyword stage)
- Round 122 left a stated gap: the five templates are a closed set, so a paraphrase was not understood at all. This adds a
  keyword stage (version-number comparisons incl. 較高版本號/版本數字大/後出, publish-time wording, approval wording incl.
  核准/批咗, 組N without a 第, and applicable-range wording) and keeps the abstain-on-unknown rule.
- **The numbers, including the unflattering one:**

  | set | coverage | agreement |
  |---|---:|---:|
  | original 800 template rows | 1.000 | 1.000 |
  | self-written paraphrase dev set, 800 rows, 30 surfaces (in-sample) | 1.000 | 1.000 |
  | **same bank seen by the OLD regex-only parser** | **.356** | 1.000 |
  | **independent 60 rows, measured once BEFORE generalisation** | **.600** | 1.000 |
  | same 60 rows after generalisation (now in-sample) | 1.000 | 1.000 |
  | fresh 60 rows, new word set (weakly clean) | 1.000 | 1.000 |

- **The design property that matters: agreement is 1.000 on every set.** Every failure costs a coverage point and an
  abstention, never a wrong record - so upstream the row goes to a human instead of being checked against the wrong version.
- Honest caveat recorded in the report, the tests and this file: all paraphrase sets were written by me, and the later two
  were written after seeing the rule shape, so they are not a clean generalisation estimate. A clean number needs
  third-party or real-user instructions.
- Ships `record_select_paraphrase_800.jsonl` + `record_select_holdout_60.jsonl` + `record_select_holdout2_60.jsonl`;
  4 new tests (**684 total**) and a 75th smoke gate asserting coverage >= .99 and agreement == 1.0 on all three.
- The bump also carries the max-version regex widening (版本(號)?(最|較)?大 plus (最|較)(大|高)版本) and a group-number
  widening (組N without 第) - both found by the paraphrase sets, not by guessing. — 2026-12-24

## 0.5.21

### Applicable-record selection (`tools/record_select.py`) - the prerequisite the version-check service was missing
- Version-check rows carry several candidate records and the question says which applies. Five instruction templates
  cover all 800 rows of yue_test; each is a pure function of the question:
  `請用第N組嘅資料` (by group) / `邊份版本號大就用邊份` (max version) / `只核對編號N適用嘅記載` (by 適用編號 range,
  Chinese numerals included) / `核對最先發布嘅記載` (earliest publish day) / `根據獲批版本核對` (the 已通過審批 record).
- **Measured on all 800 rows: coverage 1.000, agreement with the gold-implied record 1.000, and every template at 100%.**
  The chosen record's textual diff against the answer has mean char-F1 **.7929** vs gold; the other record's is **.0013** -
  so the selection is decisive rather than a coin flip. Agreement is judged by argmax of diff-F1 because gold spans are
  token-expanded, not char-minimal (a plain set-equality check reports a misleading 51%).
- `span_service` gained `preselect: true`: raw rows (question + multi-version context, **no** evidence) are servable end to
  end - preselect picks the record, the A-L0.10 model then reproduces **F1 .9966 / 0.0% clean-row false alarms**. This is
  what unlocks the numeric-slot rule on version check too (silent on the whole context, .134 recall after selection).
- An unrecognised instruction returns `rule: "unknown"` and empty evidence - the tool abstains instead of guessing. Natural
  instructions ("the version in force on 2019-03-01") are NOT covered and are logged as an open gap.
- **Regression lock on my own withdrawn number:** with an empty evidence string the rule fires on everything (measured
  clean-row FA **.8209**) - that is literally where the withdrawn "82.1%" came from. It is now an executed test, so it can
  never be re-reported as a property of the rule.
- 11 new tests (**681 total**) and a 74th smoke gate (per-template agreement + preselect end-to-end). — 2026-12-24

## 0.5.20

### Per-sub-task span service + a withdrawn number of my own (`tools/span_service.py`)
- New `tools/span_service.py`: one config declares a policy per sub-task (`rule_only` / `model_only` /
  `rule_then_model` with `gate`/`thr`/`scores`), `--rows task=path` supplies rows, and the tool audits every task plus a
  macro average, writing per-task predictions (with `source`) and an offline HTML card.
- **Measured, same code, two policies:**

  | sub-task | policy | char F1 | row detect | clean-row FA |
  |---|---|---:|---:|---:|
  | numeric misattribution (870) | rule_then_model (gate .95) | **.9952** | 1.0 | **0.0%** |
  | version check (800) | model_only (A-L0.10 @thr .5) | **.9966** | 1.0 | **0.0%** |
  | macro | - | **.9959** | 1.0 | **0.0%** |

  Sources on the misattribution task: rule 435 / model 0 / abstain 435 - the gate keeps the model out, as measured.
- **Correction: my "82.1% false alarms on a version-check subset" from 0.5.17 was wrong and is withdrawn.** It had been
  measured with an **empty evidence string** (a harness bug). Measured properly on yue_test: with the real multi-version
  context the rule is **silent** (recall 0, FA 0 - every number also appears in another version's record), and after
  selecting the applicable record from the context it reaches **precision 1.0 / recall .134** with 0 false alarms (only
  the numeric share of changes is catchable). So the rule is a harmless high-precision add-on there, never the detector -
  which is exactly why the service config assigns `model_only` to that task.
- Policy isolation is locked in tests and a 73rd smoke gate: `model_only` on misattribution really does inherit 61.8%
  false alarms and `rule_only` on version check really does drop to .134 recall - policies are not portable.
- Ships two real fixtures with evidence merged: `examples/num_slot/chars_yue_mis_870.jsonl` (L27) and
  `examples/num_slot/chars_yue_test_800.jsonl` (A-L0.10), plus `examples/service_configs_span_tasks.json`.
- 9 new tests (**670 total**). — 2026-12-24

## 0.5.19

### Rule-primary / model-gated span routing (`tools/span_route.py`) - and the number that motivated it
- Same 870 real rows, same model (L27 3-seed character scores dumped over the full set):

  | | char P | char R | char F1 | clean-row false alarms |
  |---|---:|---:|---:|---:|
  | model alone @thr .5 | .5769 | .9197 | .7091 | **61.8%** |
  | numeric-slot rule | .9905 | 1.0 | **.9952** | **0.0%** |
  | naive fallback (model whenever the rule is silent) | .6095 | 1.0 | .7574 | 61.8% |
  | **gated route (this tool, gate .95)** | .9905 | 1.0 | **.9952** | **0.0%** |

- The headline is the last column: the span model fires on **61.8% of clean rows** at threshold .5. Its char F1 .7091 hid
  that (precision .5769 / recall .9197). Any pipeline that "falls back to the model" inherits that false-alarm rate -
  measured here, the naive fallback is **worse than abstaining** (.7574 vs .9952 F1, same 61.8% FA).
- So `span_route.py` consumes the rule first and only asks the model when the rule is silent **and** the model's own row
  confidence >= gate (default .95); otherwise it abstains and labels the row `source: none`, so the caller can send it to a
  human instead of silently trusting a model. Measured: gate .90 -> FA 0.2%; gate .95 -> the model contributes nothing
  (the honest finding, not a defect). (0.5.20 adds tools/span_service.py, which declares these policies per sub-task in a
  config and audits them together - see below.)
- `--pred-out` emits pred jsonl with a `source` field, directly ingestible by `tools/span_eval.py`.
- 8 new tests (**661 total**) and a 72nd smoke gate asserting the routed F1, zero false alarms, model-alone F1 < .75, and
  that the un-gated fallback really does inherit > 50% false alarms.
- (0.5.18, recorded here for continuity: `slot_num`'s numeral normaliser was fixed - 萬/千/百 multipliers became values
  while spans stay digit-only, thousands separators only in `1,234` form, idiom runs like 千萬/十分/百分 are not numbers:
  surface F1 .9931 -> .9952, cross-form false alarms 14.0% -> 7.8%.) — 2026-12-24

## 0.5.17

### Deterministic numeric slot-consistency detector (`tools/slot_num.py`)
- Extracts numerals from an answer and its evidence (Arabic, Chinese numerals incl. year digit strings, percentages, unit
  suffixes) and returns the **character spans** of answer numbers the evidence does not support - a span, not a flag.
- Measured on the real Cantonese numeric-misattribution set (`examples/num_slot/yue_misattr_870.jsonl`, 435 swapped-number
  rows + 435 clean): char **P .9905 / R 1.0 / F1 .9952**, row detection **1.0**, **false alarm 0.0%** on the clean rows.
  Value matching (accepting a different surface with the same value) gives F1 .9945 - no better, and it can mask a real
  swap when the value appears elsewhere as an ordinal.
- **Gating is mandatory and measured**: on a version-check subset (answers legitimately contain numbers the evidence
  lacks) an earlier draft reported **82.1%** false alarms - **that was measured with an empty evidence string and is
  withdrawn** (L36): with the real multi-version context the rule is silent (recall 0, FA 0) and after selecting the
  applicable record it reaches precision 1.0 / recall .134 with 0 false alarms; under a form stress test (evidence
  rewritten with Chinese numerals) F1 drops to .9473 with **7.8%** false alarms. (0.5.18 refines the numeral normaliser: Arabic numbers
  followed by 萬/千/百 now carry their multiplier as a VALUE while the span still covers only the digits, thousands
  separators are only accepted in \d{1,3}(,\d{3})+ form, and a bare 萬/千 is not a number. Surface F1 .9931 -> .9952 and
  cross-form false alarms 14.0% -> 7.8%.) Both numbers are in the module docstring, the README row
  and the tests - this tool is a high-precision detector for "same statement, different number", never a general verdict.
- Why it matters scientifically: on that sub-task this deterministic check (F1 .9931) is far above our best trained span
  model (char F1 .7091 at threshold .5), which says the sub-task is a slot-consistency construction - benchmark reports
  must say that instead of quoting model F1 there.
- 13 new tests (**650 total**) and a 71st smoke gate that asserts F1 >= .99, row detection >= .99, zero false alarms, and
  that value mode is not "better" than surface mode. — 2026-12-24

## 0.5.16

### Character-level calibration tool + a correction to the previous round's headline (`tools/span_calib.py`)
- New `tools/span_calib.py`: fits a character-level temperature `T*` by minimising character BCE on labelled rows, then
  **re-picks the threshold after scaling** and reports NLL/ECE/AP plus character P/R/F1 and normal-character FPR.
  `--pred-out` emits span predictions ready for `span_eval.py`; `--out` renders an offline HTML report.
- **Threshold rule = plateau rule (default).** Measured on the shipped real slice: the validation F1 curve is a plateau
  spanning 86 of 97 candidate thresholds, so the plain argmax is *not reproducible* (it landed on .05 in one run and .75
  in another). The tool therefore takes the plateau point **closest to 0.5** — the fixed point of temperature scaling —
  and reports `plateau_lo/hi/n/flat` so a reader sees the ambiguity instead of trusting one number.
- **Correction (self-audit prompted by that plateau finding):** last round's "character F1 .7482 -> .8385 on the
  misattribution subset thanks to calibration" was largely an artifact of that unstable argmax threshold. Re-measured on
  the FULL sets with a stable operating point (research L33): char F1 at threshold .5 is **.7091 with and without** the
  temperature (yue_test .9975 both). What calibration genuinely buys is (a) NLL .00848 -> .00254 and ECE .0068 -> .0007
  and (b) usable high-precision thresholds — at thr .9 the T=1 scores collapse (recall .078) while T=0.30 still selects
  spans (recall .81). MODEL_CARD §14 and the research receipts are corrected; F1 must not be quoted as the calibration win.
- Ships a **real** fixture (not synthetic): `examples/span_char/chars_{val,yue_mis}_slice.jsonl`, 400 rows each of genuine
  L27 character scores (group-disjoint validation slice vs the harder sub-task).
- 14 new tests (`test_span_calib.py`): temperature monotonicity/fixed point, misaligned-dump rejection, T recovery on
  synthetic sharpened data, plateau rule, `to_preds` span merging, end-to-end `span_calib -> span_eval -> HTML`, CLI paths,
  and the real-slice invariants (NLL/ECE improve, AP invariant, F1 at the plateau threshold does NOT improve, high
  thresholds become usable). 70th smoke gate locks all of it.
- `tools/span_eval.py`: script-mode import fallback now puts the repo root on `sys.path` (`python tools/span_eval.py` used
  to fail with ModuleNotFoundError). — 2026-12-24

## 0.5.15

### Platt scaling for binary row scores (r338 software, from L30)
- **`service_config.py`**: optional per-scenario `platt: [a, b]` (slope must be > 0 so the mapping stays monotone in the
  score). `service_pipeline.py`: new `platt(rows, a, b)` (q = sigmoid(a*logit(p_span) + b), 2-class rows only, 3-class
  rows untouched), applied after temperature in both the config path and a new `--platt a,b` CLI flag.
- Why: L29 showed a **row-level temperature is not identifiable** when the row score (max character probability) is
  saturated (69% > .99) — val NLL just decreases as T → 0. L30 measured the fix: Platt's bias moves saturated scores off
  0/1, and on NON-saturated scores it is a real calibrator. `C_span_yue_misattr` now carries `platt [2.92, -1.237]`
  fitted on the group-disjoint val (3745 rows): argmax accuracy on yue_misattr **.6713 → .8874**, row-level ECE
  .2346 → .0829, and the conf gate auto-archives 52.6% of rows at .9716 accuracy.
- Honest labels: `conf 0.9` there is a **policy choice** (no target-domain val exists for the misattr subset) and the
  notes say so; `C_span_yue_version_check` stays temp 1.0 and gets an explicit "do not calibrate a saturated row score".
- 5 tests in `test_span_scenarios_yue.py` (**623 total**) incl. monotone/identity/toy-value checks for `platt`; the 69th
  smoke gate now asserts Platt must beat the raw score by >15pp or fail. — 2026-12-24

## 0.5.14

### Cantonese span scenarios + artefact→workbench bridge (r337 software)
- **`tools/span_dump.py`** (new, optional; needs torch/transformers): trained span artefacts → the workbench's
  row-level `{id,gold,order,probs}` dump. One checkpoint, or **several comma separated to ensemble by averaging
  per-character probabilities** — shipped Cantonese artefacts are 3-seed means, so a single seed would not reproduce
  the documented numbers. Row score = max character probability inside the answer, the same statistic the reported
  row-level FPR / positive recall use. `span_dump.row_prob` / `row_record` are pure and unit-tested without torch.
- **`examples/service_configs_span_yue.json`** (new): the two Cantonese span sub-tasks as separate scenarios, because
  L28/L29 showed one weight cannot serve both (with the row-level negative loss the numeric-misattribution subset's
  gold spans are missed 65% of the time):
  - `C_span_yue_version_check` — A-L0.10 3-seed ensemble; pipeline: model_acc **1.000**, auto-archived 789/800
    (98.6%) with **0 errors archived**; group-disjoint val normal-row FPR 0% at conf .8.
  - `C_span_yue_misattr` — L27 3-seed ensemble (**uncalibrated**: no target-domain val exists); pipeline: model_acc
    .6713 but the conf gate only auto-archives 306/870 (35.2%) at .9837 accuracy — the artefact refuses to archive what
    it is unsure about. Thresholds do not transfer between the two sub-tasks (normal-row FPR 62% at conf .5).
  Both use `policy: "refit_required"` + `domain: "yue"` (cross-language temperature transfer is not verified) and
  **temp 1.0**: row probabilities are saturated (69% > .99), so a "fitted" temperature is not identifiable — val NLL
  decreases monotonically as T -> 0, which is a degenerate optimum, not calibration.
- `examples/span_yue/probs_yue_test.jsonl` (800 rows, 532 with spans) and `probs_yue_mis.jsonl` (870 rows, 435 with
  spans) shipped as the real dumps those scenarios consume.
- 4 new unit tests (`test_span_scenarios_yue.py`) — **622 total** — plus a **69th smoke gate**
  (`span_yue_version_check` acc 1.0 / auto .9862 / err 0, `misattr` acc .6713 / auto .3517 / auto_acc .9837: the unsure
  artefact must refuse to auto-archive). — 2026-12-24

## 0.5.13

### Version-regression slice guard (r314 software)
- `tools/version_regression.py`: report a `coverage` block (`base_rows/new_rows/common_ids/base_only/new_only/ids_identical`)
  and **exit 3 when the two runs do not cover the same ids** unless `--allow-partial` is passed — a delta between two
  different item sets is meaningless. Per-policy rows now carry `delta`.
- 3 new unit tests (604 total) + a 68th smoke gate (`version_regression id_slice_guard rc=3/allow_partial rc=0`). — 2026-12-23
### Arm × seed A/B judgement (r311)
- **`tools/ab_seeds.py`** (new): several runs per arm (decision `{id,gold,pred}` or probability dumps), aligned
  item-wise across every run of both arms → per-arm accuracy per run / mean / sample sd / **MDE (3×SE)**, and per
  pair a per-seed exact McNemar plus pooled b/c, with verdict `significant / directional_only / inconclusive /
  inconsistent`. Exists because a real harness showed **>6pp dispersion across runs** — partly genuine seed
  variance and partly a re-drawn evaluation slice per run; the tool therefore aligns every run of every arm on the
  same items before it reports or tests anything (that alignment is not optional). 67th smoke gate pins
  n/delta/pooled b,c/verdict.

### Power arithmetic + comparison MDE + single-model CI (offline report suite)
- **`tools/power.py`**: exact-binomial McNemar power — `smallest_n(pi_d, delta)`, `mde(n, pi_d)`, `se_pp(n)`,
  `n_for_ci(half_width)`. Settles the "n>=600 pairs" rule numerically: 600 pairs detect ~4.0pp at 10% discordance;
  3pp needs 915; a single accuracy +/-3pp needs 1,068. 53rd smoke gate pins 915/295/4.0pp/1068. See `docs/POWER.md`.
- **`tools/model_compare_report.py`** (new): two-model preds -> one self-contained offline HTML — side-by-side
  accuracy, exact McNemar, paired-bootstrap CI, prediction-shift table, per-domain deltas, **and MDE** (pi_d,
  MDE@80% via `power.mde`, a "detectable / NOT detectable" claim flag to stop over-claiming on small n).
- **`tools/eval_report.py`**: single-model offline report now carries a **bootstrap accuracy 95% CI** (`--boot`),
  symmetric to the comparison MDE; per-class recall + optional `--by` stratified table retained.
- **`tools/build_showcase.py`**: new generic **N-model data-driven scorecard** mode — `--model NAME=probs.jsonl`
  (repeatable) + optional `--data/--by/--mode`: one offline HTML with an absolute-metrics table (accuracy +
  bootstrap 95% CI, macro-F1, auto-coverage/accuracy), bars, and an optional per-domain table; legacy
  `--results` path kept. Reuses `compare_models.score` + `eval_report.bootstrap_acc_ci` + `report_html`.
- **`span_backend.py` W02 defect fixes**: (1) actually pass `revision=` to `from_pretrained` and report the
  resolved commit hash separately from `revision_requested`; (2) model/tokenizer load moved inside `try` so a
  load failure returns `status=failed` instead of crashing; (3) honor per-sample `question` (was overwritten by
  the fixed default); (4) slow-tokenizer boundary heuristic is flagged (`boundary="heuristic"`) and downgraded to
  `partial`, never silently trusted; (5) `gold_spans` null/missing is **gold_unknown** (excluded), distinct from
  explicit `[]` (clean); (6) `load_preds` rejects duplicate ids and tolerates a UTF-8 BOM; (7) clean-row
  false-alarm rate uses only **scored** clean rows (failed/unknown no longer dilute it). Mirrored exactly in
  `studio_workbench` Python `span_metrics_like_js` + inline JS `spanMetrics` (equivalence test extended). Also fixed a
  **Unicode defect in the inline JS** `spanMetrics`: it compared span text via UTF-16 `ans.slice` (astral/emoji
  answers mismatched) — now iterates **Unicode code points** (`Array.from(ans)`), matching the spec's code-point
  half-open offsets. Verified by executing the real extracted JS with **Node** against `char_span_prf`
  (shipped 30 / null-[]-failed / emoji fixtures) — field-for-field PASS.
- **`relMetrics` (inline JS) ↔ `relation_metrics` parity fix**: the browser recompute (line init) now matches the Python
  authority: gold relation defaults to `"missing"` (was bare `undefined`), empty-prediction is `unknown` (not a
  status-string heuristic), the confusion matrix is dense `LABELS+missing × LABELS+missing`, and accuracy/macro-F1/
  per-class values are rounded to 4 dp (macro from unrounded per-class F1). New `test_js_parity.py` extracts the real
  `relMetrics`/`spanMetrics` from the generated studio.html and **executes them under Node**, asserting field-for-field
  equality with `relation_metrics`/`char_span_prf` (fixtures include missing/null gold, failed/partial, emoji).
- **`test_e2e_subprocess.py` (new): process-level end-to-end.** Every other test calls `main()` in-process;
  these drive the **real CLI and demo as subprocesses** on external-style files copied into a temp dir and
  assert files are actually written, the JSON report carries `total/completed/abstained/failed/macro_f1/sha256/
  regression`, the `--html` output is the single-file Studio report, and the HTML is offline/self-contained
  (no `http(s)://`, no external `<script src>`/`<iframe>`). Also asserts a missing input exits non-zero
  (no silent success). This covers the "install and run on my own data" path that in-process tests miss.
- **`verify_install.py` (new): independent-install end-to-end.** One command builds the wheel, installs it
  into a **clean `--target` (no deps)**, and runs **from the installed copy only** (source tree off
  `sys.path`): asserts `import yuejian_eval` resolves *inside* the target; `python -m yuejian_tools.demo`
  runs offline and writes a self-contained Studio report; `python -m yuejian_tools.check_examples` runs the
  packaged fixture; and the real CLI scores **external** files into a `total=36` JSON report. Prints the
  built wheel's sha256. `test_verify_install.py` locks the self-containment predicate (the full
  build+install run is an operator script, kept out of the fast unit suite). Verified on Windows/CPython
  3.12: build→install→run all pass, `ok=true`, wheel sha256 `d54e4ce4…` (0.5.13, 673,477 B; after the P0 relation fix rebuilt to `2295d486…`, 673,955 B).
- **`test_studio_dom.py` (new): browser-interaction (DOM) test under Node.** No browser and no third-party
  DOM library: the test builds the real `--html` Studio with the real CLI, extracts the generated inline
  `<script>`, and runs it against a tiny purpose-built DOM shim (only `getElementById`, `querySelectorAll`,
  `addEventListener`, `dataset`/`textContent`/`hidden`) — then drives the `input` handler across filter
  states and asserts which `<details>` rows become hidden. Locks the render→filter behaviour that
  string-presence tests miss (empty filters show all; a query/id shows exactly its row; an impossible
  query hides all; a tag filter keeps its rows). Skips when Node is absent. (Also fixed the test harness to
  decode Node's UTF-8 output explicitly — Chinese labels previously tripped the GBK default on Windows.)
- **P0 relation-metric semantic fix (known-only denominator).** `relation_metrics` (Python authority) and the
  inline JS `relMetrics` no longer count an unknown-gold row (`reference.relation` missing/null) as a correct
  "missing==missing". Accuracy and macro-F1 are now computed over **known-gold rows only**; a known-gold row
  that abstained/failed still counts as *wrong* (not dropped). On the 9-row parity fixture (4 unknown / 5 known /
  2 correct) this is **known-acc 2/5 = .4 and macro-F1 .5**, replacing the inflated 4/9 = .4444 / .4667. The
  `completed/unknown/failed` status counts and the dense confusion matrix still cover all rows. Locked by
  `test_js_parity.test_relation_known_only_denominator` (runs under Node, Python+JS both must give .4/.5) and the
  **54th smoke gate** (`PASS relation-known-only known=5 acc=0.4 macro=0.5`).
- **`test_studio_browser.py` (new): real-browser render test.** Renders the generated single-file Studio in a
  real Chromium (headless Chrome/Edge `--dump-dom`, no third-party packages) and asserts the page's **own JS
  actually ran**: KPI cards (`<div class="kpi">`) and sample cards (`<details>`) are rendered, the sanitized
  export report (`#report`) is populated with valid JSON (`schema=yuejian-eval/sanitized-report/1`, keys
  relation/span/stress/samples/span_rows), the page is offline (no `http(s)://`, `<script src>`, `<iframe>`),
  and no raw `SECRET` text leaks into the export. This is the "does the browser UI really work when opened"
  check that string-presence and Node-shim tests cannot fully give. Skips when no Chrome/Edge is found.
- **`tools/real_backend_check.py` (new): reusable real-backend end-to-end checker.** Drives a real backend
  (local HF tristate model via `LocalRelationAdapter`, or a deterministic ML-free `StubAdapter`) over a
  schema-valid samples file → `infer` → `summary` → offline Studio report (`report.json`/`report.html`/
  `preds.jsonl`), then **independently recomputes** relation accuracy/macro-F1 from the predictions and asserts
  they match the software's own `macro_f1`/`per_class` (exit 0 iff match). This is the durable form of the r265
  manual server run. `--stub` exercises the whole path with no torch. Locked by `test_real_backend_check.py`
  (4 tests) and the **55th smoke gate** (`PASS real_backend_check stub n=36 … match=True`).
- **`tools/multiseed_compare.py` (new): multi-model / multi-seed paired comparison + MDE.** Given ≥2 probability
  dumps (`{id,order,probs,gold}`) over the same items, reports per-model acc/macro-F1/per-class recall/auto point
  (reuses `compare_models`) and, for every pair, exact two-sided McNemar + the **MDE** at that n and discordance
  (reuses `paired_test` + `power`). |Δ|≤MDE (or p≥.05) ⇒ **inconclusive** (not "no difference"), so seed noise is
  not read as a ranking. Locked by `test_multiseed_compare.py` (3 tests) + the **56th smoke gate**
  (`PASS multiseed_compare g18=0.6806 g34=0.8583 diff=-17.78pp MDE=7.5pp p=0.0`).
- **`power.mde` robustness fix**: `mde(n, pi_d<=0)` now returns `0.0` instead of raising `ZeroDivisionError`
  (no discordant pairs ⇒ nothing to detect). Locked by `test_power.test_mde_zero_discordance_is_zero_not_crash`.
- **CLI `--backend-config <json>` (new): run any registry backend through the unified CLI.** `yuejian_eval.py`
  now accepts a JSON backend spec (`kind` ∈ mock|openai|command|local|local_tristate) and drives the whole
  `infer → summary → report/html` path through `backends.build_backend` — so an OpenAI-compatible endpoint, an
  external program, or a local HF model can be evaluated with the same CLI (no Python glue). Mutually exclusive
  with `--predictions`/`--local-model`/`--pairwise-*`; a `verdict()`-style backend is adapted via a thin shim.
- **`backends.build_backend` openai policy flags**: the `openai` kind now honours `allow_hosts`, `tls_verify`
  and `allow_http_loopback_mock` (default deny) so offline loopback-mock demos work without weakening safety.
  Locked by `test_backend_cli.py` (4 tests: mock CLI end-to-end, openai loopback real-HTTP end-to-end, arg
  exclusivity, default-deny) + the **57th smoke gate** (`PASS backend_registry openai_loopback n=5 all=insufficient`).
- **`docs/BACKENDS.md` + install proof**: documented every backend kind (mock/openai/command/local/local_tristate)
  with config samples, the verdict contract, and the fail-closed safety defaults. `verify_install.py` gained a
  **7th step** (`backend_cli`) that runs `--backend-config` (mock) against the **installed wheel copy** and requires
  `total=36, coverage=1.0` — so "install and run any backend" is proven end-to-end, not just import.
- **`verify_install_portable.py` (new): cross-platform install proof.** Installs the built wheel into a clean
  `--target` on any OS and runs from the installed copy only: import-from-target, `yuejian_tools.demo`,
  `yuejian_tools.check_examples`, and `--backend-config` (mock) → `total=36, coverage=1.0`. Proves the
  `py3-none-any` wheel is portable; **verified on Ubuntu 22.04 / Python 3.10 (`ok=true`, all steps)** as well as Windows.
- **`lang_calib.risk_coverage` (new): selective-prediction risk-coverage + AURC.** Accepting items from highest
  top-1 confidence down, reports `risk = 1-accuracy` over confidence-ranked prefixes, the AURC (mean selective risk;
  lower = confidence better isolates its own mistakes) and a decile coverage curve; `lang_calib.run` now embeds an
  `aurc` summary. Locked by `test_lang_calib.RiskCoverageTest` (4 tests: perfect→0.0, all-wrong→1.0, correct-first
  beats wrong-first, empty→None) + the **58th smoke gate** (`PASS risk_coverage n=360 base_acc=0.6806 aurc=0.2132`).
- **`lang_calib.temperature_cv` (new): cross-validated temperature scaling, measured.** Fits T out-of-fold and
  reports honest ECE and AURC before/after. Key nuance it documents: temperature keeps each item's argmax (so
  correctness is unchanged) but the per-item softmax renormalisation can **reorder items across the set**, so AURC
  is **not** invariant — measured, not assumed. Locked by `test_lang_calib.TemperatureCvTest` (3 tests) + the
  **59th smoke gate** (`PASS temperature_cv n=360 medianT=1.25 ece 0.0634->0.0685 aurc 0.2132->0.2099`).
- **`calib_check` (new): one-command calibration/selective diagnostic + ship/hold verdict.** Reads a prob dump
  and reports accuracy, ECE, AURC, a τ sweep, and cross-validated temperature ECE/AURC in one pass, ending in a
  **declared-rule verdict** (`--min-acc`/`--min-coverage`): "ship auto-archive at τ=…" only if a real band exists,
  else "DO NOT ship" with the best available band shown. The verdict uses the τ sweep, not post-temperature ECE
  (temperature does not reliably improve ranking). Locked by `test_calib_check.py` (5 tests) + the **60th smoke gate**
  (`PASS calib_check n=360 acc=0.6806 aurc=0.2132 ship=False`). See `docs/CALIBRATION.md`.
- **`threshold_transfer` (new): within-dataset and cross-dataset threshold stability.** `within()` runs repeated
  dev/holdout splits and reports whether a dev-fitted τ (declared rule) holds on the holdout; `cross()` fits τ on
  one model and scores it on the others (transfer matrix). Locked by `test_threshold_transfer.py` (6 tests) + the
  **61st smoke gate** (`PASS threshold_transfer within_pass=0.0 fit_rate=0.2 median_tau=0.85` on canto360).
- **`service_preflight` (new): config-driven ship gate.** For each scenario in a `service_config` (or inline
  `--probs`), runs the declared-rule calibration check on its own prob dump, reports the band the config's
  `(conf, margin)` would actually accept, and **exits non-zero if any scenario fails** (`--allow-fail` to defer).
  Turns "a threshold must be fitted and checked" into a fail-closed pipeline step. Locked by
  `test_service_preflight.py` (5 tests) + the **62nd smoke gate** (`PASS service_preflight n=360 all_pass=True`).
- **Packaged preflight demo + install step 8.** `data/preflight_demo.json` ships three real Cantonese-legal model
  dumps and is exercised by `verify_install.py`'s **8th step** (`preflight_cli`): from the installed wheel copy,
  `python -m yuejian_tools.service_preflight --config <installed data> --min-acc 0.85` must return `all_pass=true`.
  So "install, then gate a service config" is proven end-to-end. `test_service_preflight.py` adds 2 tests that the
  packaged demo all-passes at .85 and fails at .90 (tests now 7).
- **`lang_report` (new): cross-language / cross-condition diagnostic + offline HTML.** Over the SAME item set it
  reports each arm's accuracy / ECE / AURC / ship-hold and the A→B shift (accuracy delta, 4-way transition,
  agreement — reused from `xling_probe.compare_conditions`), rendered as a **single self-contained offline HTML**
  (no external refs). Locked by `test_lang_report.py` (3 tests) + the **63rd smoke gate**
  (`PASS lang_report delta=17.77 agreement=0.7333 html_ok`).
- Tests 562 (source tree), wheel verified on Linux (`verify_wheel all_pass`, module CLI user-flow).
- **`verify_install_portable.py` now mirrors the gate + diagnostic steps.** Its user-flow grew from 5 to **7 steps**:
  `install / import / demo / check_examples / backend_cli / preflight_cli / lang_report` (the last two run the new
  tools from the installed `--target` copy on packaged data). Verified locally end-to-end (`ok=true`, all 7 steps);
  a fresh Linux re-run is pending because the server SSH key is currently rejected (`Permission denied (publickey)`),
  logged in Issue #2 — not a code failure.
- **Fail-closed hardening of `service_preflight` (+ error-path tests).** Two real gate holes fixed: (1) an **empty
  scenario list** used to `all_pass=true` vacuously — now it fails closed with a note; (2) `min_n` was accepted but
  **never enforced** — a 3-row dump could pass — now `gate_ok = ship AND n >= min_n`. New `test_error_paths.py`
  (6 tests) covers empty config, tiny-n rejection, impossible rule non-ship, impossible-threshold → None,
  lang_report no-shared-ids → ValueError, and single-class OK. Tests 562→**568**.
- **`repro_audit` (new): documented metrics → pass/fail from raw preds.** Given prediction dumps and a spec of
  *documented* values, it recomputes acc / ECE(10) / AURC / 5-fold temperature-CV (and, under a declared rule,
  ship / chosen τ / coverage) independently and compares field-by-field with explicit tolerances; CLI exits 1 on any
  mismatch (`--allow-mismatch` to defer). Turns "every result must be traceable" into a reusable capability.
  Locked by `test_repro_audit.py` (4 tests) + the **64th smoke gate** (`PASS repro_audit all_match=True`). Tests
  568→**572**.
- **`repro_audit` shipped as an install step; verify flow now 9 steps.** Packaged `data/repro_spec_demo.json` (g18
  documented metrics) is exercised by `verify_install.py`'s **9th step** (`repro_audit_cli`, from the installed copy,
  must `all_match=true`) and by `verify_install_portable.py`'s **8th step**. `test_repro_audit.py` adds a packaged-spec
  test (now 5). Tests 572→**573**. (Linux re-run attempted but the server SSH keeps flaking → Issue #2.)
- **Reproducibility regression manifest (`examples/repro_specs/`).** `canto_arms.json` pins all documented metrics
  (acc/ECE/AURC/median_T/after-values/ship/chosen) for the three packaged Cantonese-legal arms (g18/g34arm/zh).
  `test_repro_audit.py` now iterates **every** spec under `examples/repro_specs/` and requires `all_match` — so a
  silent drift in any shipped spec fails CI. Tests 573→**574**.
- **README refreshed to v0.5.13 (bilingual) + docs-consistency gate.** The README still described v0.3.0 and indexed only
  a fraction of the workbench; it now states the current version, lists the calibration / selective / ship-gate /
  cross-language / reproducibility tools with a quickstart (calib_check, threshold_transfer, service_preflight,
  lang_report, repro_audit, paired_test/power) and the "ECE vs AURC" caveat. `MODEL_CARD.md` version bumped. New
  `test_docs_consistency.py` fails CI if README/MODEL_CARD version drifts from `pyproject.toml` or the tools index
  drops a key tool. Tests 574→**576**.
- **`stress_report` now reports a confusion matrix + error direction.** Output adds `confusion` (expected×predicted),
  `errors`, `error_pairs` and `top_error`, because a bare per-label F1 hides *which* class is confused with which.
  On the packaged real balanced-900 set the dominant error is **refutes→supports 17/300 (5.7%)** (a systematic
  negation blind spot), spread evenly across policy kinds (8/8/8) — so it is not a rule-specific artifact; train to
  harden refutes detection, don't patch per rule. Regression: `examples/stress_balanced_real/report_balanced.json`
  regenerated; `test_stress_report.py` adds a confusion test. Tests 576→**577**.
- **`slot_features --by-label`: class-wise cue-coverage audit.** New `aggregate()` groups the surface fact-slot
  features (numeric mismatch / negation flip / direction / compare / bigram overlap) by any label field and reports
  the share with **no cheap surface cue** — i.e. does the dataset actually carry learnable signals per class. On the
  real CFEVER binary pool (17,558): refutes have 28.94% numeric mismatch (vs supports 11.17%) but **49.74% have no
  surface cue at all** (support: 65.75%), and among high-overlap refutes (≥0.60, n=1,388) **62.32% have no cue** —
  these require semantic contradiction and explain the refutes→supports confusion measured in r289. Tests
  577→**578**.
- **`audit_data --shortcut-cue FIELD`: shortcut-risk audit.** New `shortcut_audit()` asks a different question
  than leakage/duplicates: *does one cheap surface cue almost answer the label?* Given a boolean-ish cue field per
  row (e.g. a numeric-mismatch flag) and the label, it reports tp/fp/fn/tn, precision/recall/F1, base rate, lift,
  and raises `shortcut_risk=True` when recall≥0.95 **and** precision≥0.80 ("do not train on this cue"). Motivated by
  a real self-check: a rule-generated numeric hard-negative set was **100% separable** by `miss_num>0⇒refutes`
  (that rule: real-pool precision 63.3% / recall 28.9%), i.e. it would teach a hack. CLI `--shortcut-cue`,
  `--shortcut-label-field`, `--shortcut-positive`, `--shortcut-out`. Starred data-risk parity with leakage audit.
  Tests 578→**582**, 64→**65** smoke gates.
- **`audit_data --shortcut-cues F1,F2` + `docs/DATA_AUDIT.md`.** Multi-cue mode runs the shortcut audit over
  several surface fields at once and returns a risk-ranked shortlist (`risk_fields` + per-cue precision/recall/F1/
  lift), so a data owner can see *which* cheap cue is the hack. New one-page decision guide `docs/DATA_AUDIT.md`
  puts the three data risks side by side — **leakage** (`--leakage`), **conflict** (`--conflict-report`), **shortcut**
  (`--shortcut-cue[s]`) — with a pre-upload order and the real "synthetic set was 100% shortcut-separable" lesson.
  Tests 582→**584** (smoke gate extended to cover multi-cue).
- **`audit_data --shortcut-auto`: derive the cues for you.** `derive_cues()` computes five surface cues straight from
  `claim`+evidence via `slot_features` (numeric mismatch / negation flip / direction / compare / high-overlap≥0.60),
  then runs the multi-cue shortcut audit — no hand-built boolean fields needed. Rows missing claim/evidence get
  `None` cues (counted as `cue_missing`, never a silent 0). Output adds `auto_cues`. Tests 584→**587**.
- **Install verification now exercises `--shortcut-auto` (10 steps / portable 9).** `verify_install.py` gained a
  **10th step** `shortcut_auto_cli` and `verify_install_portable.py` a **9th step** `shortcut_auto`: they build a small
  claim/evidence set, run `python -m yuejian_tools.audit_data --shortcut-auto` **from the installed copy**, and require
  `risk_fields==["num_mismatch"]`. This closes the r234 "installs but won't run" gap for the newest tool (the
  `slot_features` lazy-import path is now proven post-install, not just at import time). Both verify flows re-run
  end-to-end: `ok: true` (wheel `7478542f…`, 699,617B).
- **`lang_report` now shows a per-arm confidence-band table (τ .80/.85/.90/.95) with Wilson CIs.** Motivated by r301:
  the "canto has no ≥.90 confidence band" claim must be reproducible *and* impossible to over-read. `build()` adds
  `band_table` + `rule_pass` + a `headline` ("no arm reaches the declared rule — do not claim a band"), and the HTML
  gains a section listing only **threshold bands** (deployable rules) — explicitly **not** an oracle top-k slice,
  which is labelled as not-a-rule. Tests 587→**590** (band_table/rule_pass/headline/html section); smoke gate now
  pins `band90 cov/acc` on the real canto arms.
- **New tool `error_decomp.py`: error-mass decomposition + fixable ceiling (equal coverage).** Buckets rows by
  `label × surface-overlap` (or `label`/`overlap`) and reports per bucket — n, errors, **share of all errors vs share of
  data**, acc + Wilson, and `oracle_gain_pp` — plus a global ceiling and realistic 30%/50%-fix scenarios. Generalises the
  r303 research analysis into a reusable diagnostic for ANY prediction dump (`--data`, optional `--pool --id-field`).
  Overlap reuses `slot_features` (identical containment definition), so buckets match the research pipeline exactly
  (c0 dev: `refutes|high` = 118 rows / 94 errors / 24.87% of errors / +6.27pp ceiling — same as r303). Tests 590→**595**;
  new smoke gate pins `error_decomp base/errors/ceiling`. Install verification extended to **11 steps** (portable **10**):
  the new `error_decomp_cli` / `error_decomp` steps run `python -m yuejian_tools.error_decomp` from the installed copy.


## 0.5.12 — 2026-12-22
### Unified evaluation surface + stratified/interop/report tools
- **`tools/stratified_eval.py`**: `--by` now accepts any categorical field (domain/lang/source/scenario) or the
  numeric `len|count|sent`; `--min_n`; backward compatible.
- **`tools/preds_normalize.py`** (new): probs dump / decoded / plain-label row -> `{id,predicted,gold}` (argmax,
  binary, abstain), reusing `compare_models` decode; `version_regression` now accepts raw probs dumps directly.
- **`tools/eval_report.py`** (new): model prob dump -> self-contained offline evaluation HTML.
- **`tools/span_eval.py`** (new): character-span localization gold+pred -> offline HTML (P/R/F1, unknown/failed/
  partial, clean false-alarm, per-source), reusing `span_backend.char_span_prf`.
- Tests 490 (source tree).

> Intermediate 0.4.0–0.5.11 added, across rounds: stress kit + `stress_report`, `paired_test` (McNemar/bootstrap/
  equal-coverage), `service_pipeline --bundle`/`--conflict-queue`, `scenario_sheet`, `config_matrix`, calibration &
  cross-language tools (`calib_report`, `lang_calib`, `xling_probe`), `acceptance`/`agreement`/`review_pack`/
  `scenario_demo`/`human_loop`, `studio_workbench` offline HTML. See `git log` for the exact per-version history.

## 0.3.7 — 2026-12-22
### Packaging fix + first real Linux verification (W01)
- **Bug found by installing the wheel on Linux**: `studio_workbench build` and `smoke_ci` resolved example data
  relative to the module path, so an installed wheel had no examples and crashed with `FileNotFoundError`.
- New `span_backend.find_examples_root()`: resolves example data via explicit arg → `$YUEJIAN_EXAMPLES` →
  `<pkg>/data` → `<pkg>/yuejian_tools/data` (wheel layout) → `<pkg parent>/examples` → `./examples` → `.`,
  and only accepts a candidate that actually contains `span_w02/` or `v7_pairwise/` (an unrelated `data/` can never shadow it).
- The wheel now ships the small Studio demo subset (`yuejian_tools/data/span_w02`, `data/stress_w03`, ~24 KB) so
  `python -m yuejian_tools.studio_workbench build out.html` works right after `pip install`, offline.
- `smoke_ci` stays a source-tree tool (it needs 8 example groups); it now prints actionable instructions instead of a
  traceback, and importing the module no longer exits (the fatal check moved into `main()`).
- `studio_workbench build --examples=DIR` to point at any example root.
- Verified on **Linux (Python 3.10.12, glibc 2.35)**: wheel installs with `--no-index --no-deps`; all three module
  versions 0.3.7; `studio_workbench build` → 60,364 B with span F1 .8676; `span_probe score` reproduces
  P .9365 / R .8082 / F1 .8676 / clean-FA 0/11; **294 tests OK** on Linux (same count as Windows);
  `smoke_ci` 26 gates pass when pointed at the source examples.
- 3 new tests (294 total): packaged copies byte-identical to `examples/`, payload builds from the packaged dir alone,
  `$YUEJIAN_EXAMPLES` resolution.

## 0.3.6 — 2026-12-22
### Studio local workbench (W04)
- `tools/studio_workbench.py`: builds **one self-contained offline HTML** (no network, no server, no upload) with five panes — 概览 (KPI + per-class relation + char-span table), 样本 · 证据高亮 (per-sample card, predicted spans highlighted with `<mark>`, gold-vs-pred chips, failure reasons), 压力 (per-category stress accuracy + every pair with the probe prediction), 对照 (prediction A vs B with "only differences"), 脱敏导出 (JSON download + print/PDF).
- Local import: drag/select JSONL files; rows are auto-classified (span sample / span prediction / stress pair / relation sample / prediction) in the browser via `FileReader`; "对导入数据重算指标" recomputes relation accuracy/macro-F1 and char-span P/R/F1 in JS.
- `sanitize` CLI: desensitized report — ids, labels, offsets and metrics only (no question/answer/evidence text), plus **input SHA-256** for reproducibility.
- Verified: HTML has zero remote references; rendered in headless Edge (DOM check: KPIs `86.8%` span F1, `92.9%` stress acc, `0/11` clean false alarms, 18 `<mark>` highlights, 31 sample cards); Python and embedded JS metrics agree.
- 11 tests (291 total); `smoke_ci.py` gains a **Studio gate** (26 gates). `docs/CASE_STUDIES.md §21`.

## 0.3.5 — 2026-12-22
### Real span localization (W02)
- `span_backend.py`: `HFCharSpanBackend` — optional-dependency (lazy torch/transformers) adapter for any HF token-classification model; emits **character spans on the original answer in Unicode code point half-open** coordinates, always validated (`answer[start:end] == text`, in-range, sorted, non-overlapping); failures are `status="failed"` with a reason, never guessed. `char_span_prf` gives character-level micro P/R/F1 with a **fixed denominator**, `unknown`/`failed` and **clean-row false alarms** broken out, plus per-source stats.
- `tools/span_probe.py`: `check` (gold set validation: ids, bounds, codepoint text match, whitespace spans) and `score` commands.
- `examples/span_w02/`: 30 engineered samples (19 with injected number/entity/time/negation errors, 11 clean; zh 27 / yue 3) + the Chinese QA prompt template.
- Verified with a real model (`lettucedect-v2-mmbert-base` = `ModernBertForTokenClassification`): 30/30 completed, 0 failed, micro **P .937 / R .808 / F1 .868**, clean false-alarm **0/11**; weakest = short numeric spans (recall .476).
- 13 new tests (280 total); `smoke_ci.py` gains a **span-probe gate** (25 gates). `docs/CASE_STUDIES.md §20`.

## 0.3.4 — 2026-12-22
### Annotation kit (human 3-class gold)
- `tools/annotate_kit.py`: `sample` (stratified by label, uncertainty-first when `--probs` given), `check` (completeness/confidence validation), `kappa` (Cohen's κ + per-class agreement + interpretation). `docs/ANNOTATION_PROTOCOL.md` with decision-order rules and κ thresholds. 7 tests (140 total).

## 0.3.3 — 2026-12-22
### Data audit tool
- `tools/audit_data.py`: duplicate ids, missing fields, label balance/imbalance, evidence-length stats, near-duplicate (3-gram signature) detection, one-line `verdict`; handles `evidence` as string or list-of-{text}. `test_audit_data` (6 tests). `tools/smoke_ci.py` gains a **data-audit gate** (8 gates total).

## 0.3.2 — 2026-12-22
### Scenario switching docs + CI gates
- README: new "Scenario switching" section (binary / tristate / truncated / multi-language) mapping each regime to `prior_adjust` / `quality_route` / `compose`.
- `tools/smoke_ci.py`: added gates for `quality_route` and `prior_adjust` (7 gates total, all pass with no ML deps).
- `tools/prior_adjust.py` independently confirmed on real g17 official test (3 seeds): `--insuff-prior 0.1` → acc .8752±.0065 (+1.13pp vs tristate, +1.74pp vs v4).

## 0.3.1 — 2026-12-22
### Binary-mode prior adjustment (V8)
- `tools/prior_adjust.py`: scale p(insufficient) by `--insuff-prior` before argmax to convert a tristate model to binary (supports/refutes) inference; input is a probability dump (`id/order/probs`); reports accuracy/macro-F1. `test_prior_adjust` (4 tests). Measured on real g17 test dump: w=.05 → acc .8697 (reproduces research).

### Evidence-length quality routing (V8)
- `tools/quality_route.py`: route by evidence char length between a short-evidence model and a long-evidence model (`--pred short=.. --pred long=.. --threshold N`); `test_quality_route` (3 tests); `examples/quality_route_demo/`.
- Motivated by measured results: partial/long-augmented model wins on truncated evidence; complete-evidence mixed model wins on full Chinese evidence.

### Per-language model composition (V8)
- `tools/compose.py`: route each sample to a per-language model prediction (`--pred key=path --lang-map zh=zh,yue=yue`) and report unified metrics; `test_compose` (4 tests); `examples/compose_demo/` real demo (q15 zh + g11 canto, n=488, acc .9201).

### Offline HTML report (visualisation)- `tools/report_html.py`: render a self-contained offline .html (inline SVG bars + tables, no CDN/JS/network) from a small JSON spec. `tools/gen_report_demo.py` builds `examples/report_demo/` from real balanced-stress + version-regression metrics. `test_report_html` (4 tests).
- `examples/report_research/`: research-results offline report (v4/q15/g09/g10 main table + bars); README now has a `Tools 索引` listing every tool and its role.

Research-plugin integration + reproducibility hardening.

### Added
- **Pairwise two-stage backend** (`PairwiseTwoStageAdapter`) + `--pairwise-stage1/--pairwise-stage2/--pairwise-threshold` for the YuJian v7 evidence-relation model (Stage-1 insufficient-vs-has-evidence + Stage-2 supports-vs-refutes). `local_backend.combine_pairwise_scores`, `pairwise_relation`.
- **Profile presets**: `--profile profiles/v7_pairwise.json` loads stage dirs / threshold / max_length / label_order / soft_band in one flag.
- **Soft-band annotation**: `--soft-band` (or profile `soft_band`) adds an auxiliary 4-band label (`partially_supported` / `abstain`) derived from continuous scores; does **not** change gold 3-class metrics. `--soft-band-weak-refutes` adds the symmetric `partially_refutes` band.
- **Torch-free CI**: `tools/smoke_ci.py` (end-to-end eval pipeline, reproduces macro .8208), `tools/quickstart_check.py`, `tools/regression_summary.py` (version-regression table vs baseline).
- `docs/V7_PAIRWISE_QUICKSTART.md`; `examples/v7_pairwise/` (samples, predictions, report_v7, report_v7_bands).

### Fixed
- Replaying predictions from models **without citation capability** (pairwise/API) previously failed schema validation. `load()` now falls back to `validate_output(require_citation=False)` on a citation error for completed predictions, while still validating evidence ids and spans.

### Tests
- 87 unit tests (was 84): `test_pairwise_adapter` (5), `test_soft_band` (3). Now 90 with `test_version` (2).

### Docs / release (Issue#3, #6)
- `MODEL_CARD.md` (architecture, data provenance, controlled metrics, intended use, limitations, licenses).
- `LICENSE_INVENTORY.md` (code MIT, demo CC BY 4.0, deps, model/data licenses; redistribution status).
- Export `__version__` in `local_backend` (and `yuejian_eval`); `pyproject.toml` bumped to 0.3.1 (fixes Issue#6 P6 "venv prints n/a").

### Balanced stress reporting (Issue#6 P2)
- `tools/stress_report.py`: torch-free per-label P/R/F1 + macro-F1 + Wilson CI + confusion + explicit imbalance flag + `--min-macro` CI gate, so an insufficient-heavy auto-stress set cannot pass as high robustness. `examples/stress_balanced_report.jsonl` (balanced 4/4/4) + `test_stress_report` (5 tests).

### Upstream rule-based evidence selector (research plugin, Issue#1 remediation)
- `tools/rule_select.py`: deterministic applicable-record selection from rule-tagged evidence (`修訂次數N` / `其他地區適用|本區適用` / `仍然有效|已經失效`) by question rule; `audit()` reports per-rule selection accuracy. Verified **4000/4000** on D40K dev. `test_rule_select` (5 tests). Rationale: bypasses model region-localisation blindness (region gold recall ≈ .0007).
- `rule_select --filter IN OUT`: pre-filter each sample's `evidence` to the rule-applicable record before model inference (workbench pipeline step; `examples/rule_select_demo.jsonl`).

### Version regression (generic, torch-free)
- `tools/version_regression.py`: compare two prediction runs (`id/predicted/gold[/policy]`) → accuracy, macro-F1, transitions (kept/fixed/regressed/persistent), per-policy; exits non-zero on regression. Demo on real g05 v4 D40K dev: `examples/regionsel/` (rule .9613 vs first .4945; fixed 1867, regressed 0). `test_version_regression` (3 tests).
- `tools/smoke_ci.py` now gates both new tools: version_regression on `examples/regionsel/` (acc≥.95, regressed=0) and balanced stress_report on `examples/stress_balanced_real/` (imbalanced=False, macro≥.90).

### Label-order resolution (r59 mismatch guard)
- `labels.py` + `--label-order auto`: derive positional class order from `config.id2label` names when all three are recognised (mDeBERTa: entail/neutral/contradict → supports/insufficient/refutes), else fall back to positional [supports,refutes,insufficient] (g05 v4/v5 stale-config case). Prevents insufficient↔refutes swaps. `test_labels` (6 tests).

## 0.3.0 — baseline
- Unified eval CLI: samples/predictions, `--local-model` adapter, calibration (ECE), selective abstain policy, HTML/JSON reports, data audit, mock adapters.

## 0.3.8 — 2026-12-22
### Generic backends (any model / any API) + multi-source task stress
- `backends.py` (new module): one config-driven entry point `build_backend({...})` for four families —
  `mock`, `openai` (any OpenAI-compatible endpoint, key only via env-var NAME), `command` (ANY local program),
  `local` (bundled HF pairwise adapter). Inline `api_key` in a config file is rejected outright.
- `CommandBackend`: speaks one-JSON-in / one-JSON-out over stdio. No shell (argv list only), wall-clock timeout,
  output cap, size cap, explicit env allow-list (child does not inherit secrets), and it forwards **inference fields
  only** — gold/reference/ids/split never leave the harness. Every non-clean outcome (timeout, non-zero exit,
  non-JSON stdout, bad label, span not an exact substring of the answer, unknown evidence id) becomes
  `status="failed"` with a reason. It never guesses a verdict.
- `tools/task_stress.py` (new): the reliability check applied across **QA / summary / structured text** —
  `check` (schema + per-task coverage), `score` (per-task accuracy, **fixed denominator**, missing/failed shown and
  counted wrong, confusion by gold label), `run` (drive any backend over the pairs, write per-pair predictions).
- `examples/stress_tasks/task_pairs.jsonl`: 24 hand-built pairs, 8 per task × (3 supports / 3 refutes / 2 insufficient).
- Real measurement (g25 seed 17, 24/24 completed): **overall .9583 (23/24), qa 8/8, table 8/8, summary 7/8**;
  the single miss is one summary `refutes` called `supports`.
- **Label-order trap hit again**: g25's `config.id2label` says entailment/neutral/contradiction, but this derived
  model decodes **positionally [supports, refutes, insufficient]**. Reading it by name flips refutes↔insufficient and
  yields a fake .375; positional decoding gives the real .9583. Both numbers are in the release notes on purpose.
- 16 new tests (310 total): command-backend contract/failures/no-leak, registry (unknown kind, inline key rejected),
  OpenAI adapter against the loopback mock, task-stress check/score/run end-to-end, packaged data parity.
- 27th smoke gate: task-stress pairs validate, recorded g25 run reproduces .9583 with 0 unknown / 0 failed.

## 0.3.9 — 2026-12-22
### REAL-text multi-shape task stress (120 pairs from CFEVER train)
- `examples/stress_tasks/task_pairs_real.jsonl`: **120 real-text pairs** — claims and evidence are REAL
  CFEVER **train** sentences (human labels), presented in three shapes: `qa_short` (1-2 sentences),
  `summary_para` (paragraph), `table_kv` (key-value rows that always keep the source sentence verbatim as 原文).
  Every pair carries `perturbation` + `source_uid` + `page_title` so the label's provenance is auditable.
  `insufficient` pairs are the validated construction (same page, different real sentence, char-3gram Jaccard ≤ .10).
- `tools/task_stress.py`: `check(..., expected_tasks=...)` so the same scorer covers any shape vocabulary.
- Real run (g25 seed 17, positional decoding, 120/120 completed): **overall .775 (93/120)**;
  `qa_short` .850, `summary_para` .700, `table_kv` .775. supports 40/48 (**.833**), refutes 28/42 (.667),
  insufficient 25/30 (.833). Weakest cell: `summary_para` refutes 8/14 (.571).
- Two corpus bugs were found and fixed while building it (both recorded in the research note, both changed the
  numbers): presenting page sentences that were **not** the claim's evidence (label error), and truncating
  **multi-sentence** gold evidence to one sentence (fake collapse of table `supports` from 12/16 to 4/16).
- 3 new tests (313 total) + 28th smoke gate (real pairs validate, recorded score reproduces, per-shape parity).

## 0.3.10 — 2026-12-23
### Held-out format-stress set (CFEVER dev pages) + a matched-augmentation training arm
- `examples/stress_tasks/task_pairs_real_dev.jsonl`: **120 pairs from CFEVER dev pages** — a target no training arm
  has ever seen (page-level disjoint from the train-page set, asserted by a test). Baseline (g25 seed 17):
  **overall .7583 (91/120)**, `qa_short` .825 / `summary_para` .700 / `table_kv` .750.
- The train-page set scored .775 and the dev-page set .7583 — close enough that the earlier finding is not memorisation.
- 3 new tests (316 total) + 29th smoke gate (held-out pairs validate, source is `CFEVER-dev`, recorded score reproduces).

## 0.3.11 — 2026-12-23
### 600-pair POWER stress set — and a correction to the format-effect claim
- `examples/stress_tasks/task_pairs_600.jsonl`: **600 pairs** (200 per shape; 240 sup / 210 ref / 150 insuff) from
  **CFEVER dev+test pages** (412 dev / 188 test), **363 distinct pages**, page-disjoint from the train-page set.
  At n=600 the standard error is **1.6pp**, so a 4pp mechanism effect is ~2.5 SE - measurable, unlike at n=120.
- g25 seed 17 baseline: **overall .805 (483/600)**; `qa_short` .805, `summary_para` .790, `table_kv` .820.
- **Correction:** on 120 pairs the shapes looked like .85/.70/.775; on 600 they are .805/.790/.820. The large
  "presentation format dominates" gap was mostly **small-sample noise**. Annotation recorded in CASE_STUDIES §25.
- 4 new tests (320 total) + 30th smoke gate (600 pairs validate, held-out splits only, >=300 pages, SE < 2pp).

## 0.3.12 — 2026-12-23
### `task_stress.py compare` — judge a delta against noise instead of eyeballing it
- `python tools/task_stress.py compare PAIRS a.jsonl b.jsonl [--labels=g25,g27]` prints one row per model with
  accuracy, **standard error in pp**, per-shape accuracy, and for every model after the first a
  `delta_vs_<base>_pp` plus `sigma` (delta / base SE). A +3pp delta at sigma 0.9 is noise; at sigma 3 it is not.
- Motivation: rounds W06-W08 produced a +3.3pp "gain" on a 120-pair set that vanished on 600 pairs. The tool now
  forces every comparison to state its noise scale, which is exactly the discipline the research line needs.
- 1 new test (321 total).

## 0.4.0 — 2026-12-23
### `tools/stress_build.py` — ship the stress-set CONSTRUCTOR, not just the sets
- `build CORPUS.jsonl OUT.jsonl --per-shape=N --splits=dev,test` and `check OUT.jsonl`.
- Encodes the label rules that cost two rebuilds in W06: evidence always carries **every** gold sentence
  (never truncated), `insufficient` is a **same-page different real sentence** (len>=10, char-3gram Jaccard <= .10,
  never gold), one page at most once per shape, and three presentation shapes (qa_short / summary_para / table_kv,
  where table_kv keeps the source sentence verbatim as `原文`).
- A row may carry `page_pool` (all known sentences of its page) so a one-row-per-claim corpus can still supply
  same-page donors - without it no honest `insufficient` pair can be built from that page.
- `examples/stress_tasks/corpus_dev_mini.jsonl`: 50 real CFEVER **dev** rows with their page pools, used by the tests
  and by the new smoke gate. Building from it yields 66 pairs (27 sup / 24 ref / 15 insuff), reproducible per seed.
- 5 new tests (326 total) + 31st smoke gate.

## 0.4.1 — 2026-12-23
### `tools/calib_report.py` — reliability report: calibration + selective prediction
- `calib_report PAIRS.jsonl PREDS.jsonl [--thresholds=...] [--markdown]`.
- Reports, on any task-stress run carrying per-label `scores`: accuracy, **ECE** (10-bin top-1), selective
  accuracy at 100/90/80/70/60/50% coverage, reliability bins for plotting, per-shape ECE, per-label mean
  confidence, and a **threshold routing policy** (coverage, auto accuracy, deferred count, share of all errors
  deferred, share of refutes<->insufficient confusions deferred).
- Why it ships: accuracy hides the operational question (how much can be auto-archived, how much of the error
  reaches the human). The ref<->ins deferral column is the one that decides queue sizing.
- Shipped artifact `examples/stress_tasks/calib_report_600_g25s17.json`: on the 600-pair power set g25 gets
  **ECE .026**, and conf>=0.80 auto-archives **61.7% at .892** while deferring **65.8% of all errors**
  (53.1% of ref<->ins confusions). Per-shape ECE: qa .056 / summary .079 / table .050.
- 6 new tests (332 total) + 32nd smoke gate.

## 0.4.2 — 2026-12-23
### `tools/calib_report.py --fit-on/--eval-on/--target` — fit a routing policy on one split, score on another
- Fits per-shape or single-global confidence thresholds so covered rows reach `--target` accuracy
  (`fit_policy` / `apply_policy` / `markdown_fit`), then reports coverage, auto accuracy, deferred count and
  the share of all errors / ref<->ins confusions that reach the human queue **on the held-out split**.
- Result on the 600-pair set (`calib_report_600_g25s17`): fitting per shape on CFEVER-dev and scoring on
  CFEVER-test looks like a win at target .90 (.511 coverage vs .388 for a global threshold) but loses at .85
  (.761 vs .851) and reverses when fitting test->dev (.502 vs .675). A 400x half-split bootstrap puts the
  coverage difference at **+4.4pp, 95% CI [-17.5, +28.2]** with per-shape auto accuracy .887 < target .90.
- Verdict recorded in W13: **per-shape thresholds are not supported at this sample size** (58-142 rows per
  shape); the global threshold from W12 stands. The tool exists so this claim can be re-tested when the
  per-shape sample grows, and so fitting never silently grades itself on its own rows.
- 6 new tests (338 total) + 33rd smoke gate.

## 0.4.3 — 2026-12-23
### `tools/aggregate_audit.py` — measure "per-evidence judgment + aggregation" on YOUR model
- `aggregate_audit CORPUS.jsonl --model=local:/path/to/model [--out=report.json]`, library form `audit(items, judge)`.
- Four arms over the same claims: `concat` (join all evidence, today's service), `max` (p_sup=max, p_ref=max,
  p_ins=min over evidence), `vote` (label-consistent: any supporting sentence wins), `first` (control).
  Reports accuracy, supports recall, per-n_evidence breakdown and `delta_concat_minus_vote_pp`.
- Measured on CFEVER multi-evidence claims with g25: concat **.8684 (dev 1132) / .8593 (test 533)** vs vote
  .7253 / .6792 and max .6882 / .6473 - i.e. **-14.3pp / -18.0pp** for map-reduce inference. The cause is
  train/inference distribution mismatch (g25 was trained on joined evidence blocks; single sentences drift to
  insufficient), not long-input dilution: concat accuracy *rises* with more evidence (test n_ev=3 .917, n_ev=4 .933).
- See W14: aggregation needs paired TRAINING to be viable, and now has a threshold (+14..18pp) to beat.
- 4 new tests (342 total) + 34th smoke gate.

## 0.4.4 — 2026-12-23
### Packaging contract + install guide (W01 gap closed)
- `test_packaging.py` (7 tests): pyproject declares name/version/description/readme/license/requires-python/
  keywords/classifiers/urls; the version string matches `__version__` in all three CLI modules; console-script
  targets resolve to real modules; **every file under `tools/data/**` is matched by a `package-data` glob**
  (a wheel can no longer silently ship without the stress sets or calibration fixtures); the core tools import
  cleanly while torch/transformers/numpy/pandas are absent.
- `pyproject.toml`: added keywords, Development Status / Intended Audience / MIT license / Python 3.10-3.12 /
  AI topic classifiers, `[project.urls]`, and `[project.optional-dependencies] ml = [torch>=2.1, transformers>=4.40]`.
  The core still declares **no** required dependency.
- `docs/INSTALL.md`: offline quick start, model-backed commands, per-platform status table (Windows 10/11 py3.12
  and Ubuntu 22.04 py3.10.12 verified; macOS not verified - no hardware, pure-Python wheel), packaging guarantees,
  uninstall notes.

## 0.4.5 — 2026-12-23
### `task_stress.py export-probs` + service end-to-end smoke (W16)
- `export-probs PAIRS PREDS OUT.jsonl` turns a stress run into the probability dump `service_pipeline.py`
  consumes. It keeps each prediction's own `order` (so a binary/derived model's real label order survives),
  carries `gold`/`shape`, and **drops rows without a completed score vector instead of zero-filling them**.
- `test_backends_task_stress.ExportProbsTest` (4 tests) covers shape/coverage, drop-not-fill, order survival,
  and an actual pipeline run.
- 35th smoke gate: export the 600-pair run and run the SOP -> coverage .6167, auto_acc .8919 vs model .805,
  detect_then_rework .8686.
- Measured end-to-end (600 pairs, g25): at conf 0.70 the pipeline auto-archives 73.0% at .8699, queues 162 rows
  (27%) + 22 audit samples, and lifts expected accuracy **.8050 -> .8956** against a full-rework ceiling of .9000
  (i.e. **99.5% of the rework value for 30.7% of the human work**). Conflict queue on the same data: rules catch
  only .145 of errors, the low-confidence queue catches .658 - rules are a sort key, confidence is the key.

## 0.4.6 — 2026-12-23
### `service_pipeline --slot-report`: are fact-slot flags a useful SECOND key for the queue? (W17)
- New `slot_report(rows, data_rows, conf_min)` + CLI `--slot-report` (needs `--data`). For a labelled run it
  prints per-flag error rates (miss_num / neg_flip / char-bigram overlap), the same split inside the queue,
  and the honest ordering test: error-recall@10/25/50% for "confidence only" vs "flag first, then confidence",
  plus an explicit verdict string.
- Measured on the 600-pair set (g25, conf<0.80): flags do separate errors globally (overlap<0.5 .2425 vs
  >=0.5 .1353; neg_flip .2404 vs .1855) and inside the queue (.3815 vs .1930), **but re-ordering gains
  nothing** (dev +3.8pp at 50%, test -8.0pp) because the flags are already correlated with confidence.
  Verdict: `no re-ordering gain: keep confidence as the only key`.
- 3 new tests (356 total) + 36th smoke gate. `compare`-type flags were shown to reverse across splits and are
  documented as not product-usable.

## 0.4.7 — 2026-12-23
### Binary projection denominator fix + config path proven end to end (W18)
- **Bug fixed**: `binarize()` projected 3-class probabilities onto supports/refutes but left a 3-class `gold`
  in place, so the 150 `insufficient` golds of the 600-pair set could never be right yet still sat in the
  denominator -> model accuracy read **.6417** instead of **.8556**. Now they are dropped explicitly and
  counted as `run()["gold_dropped"]`; the split denominator (`n`) is unchanged.
- Fair comparison on the same 450 scorable rows: tristate argmax .8133 -> binary projection .8556 (+4.2pp),
  i.e. the projection is right and the accounting was wrong.
- **Binary confidence does not inherit tristate thresholds**: auto-archive accuracy at conf .80 is **.7985**,
  *below* the model's own .8556; you need conf .95 for .9355 (coverage .258). Re-fit thresholds whenever the
  task shape changes.
- `ok()` is now safe when `gold` is absent (no KeyError).
- 4 new tests (360 total) + 37th smoke gate (`binary_projection dropped=150 binary_acc=.8556 tristate=.805`),
  including a test that a config file run equals the direct command line. Shipped example
  `examples/stress_tasks/service_config_600.json` (6 scenarios, one command).

## 0.4.8 — 2026-12-23
### `tools/counterfactual_build.py`: provable counterfactual stress sets + paired audit (W19)
- `build CORPUS OUT [--kinds number,direction] [--per-kind N]` turns gold-SUPPORTS pairs into
  **paired control/alter** rows: change one number in the evidence, or flip one direction word (增长<->下降...)
  inside the evidence sentence that actually carries the claim's proposition (guards: word occurs once in
  claim and sentence, antonym absent, char-bigram overlap >= .5). Output is explicitly synthetic.
- `audit PAIRS PREDS` reports per-arm accuracy, prediction distribution and the paired
  `detection_gap_pp` (alter minus control) - the number that says whether the model notices the contradiction.
- Measured with g25: numeric alter **.8246** vs its own control **.8289** (-0.4pp), direction 8/8 (tiny n).
  So the model *does* detect explicit contradictions; the real weakness is **over-flagging numeric claims as
  refutes** (35/228 control false refutes), i.e. natural refutes .781 is a false-positive problem, not a
  detection problem. Next training should add numeric-consistency POSITIVES, not more contradiction rows.
- 4 new tests (364 total) + 38th smoke gate; sample set shipped in examples.

## 0.4.9 — 2026-12-23
### `local_tristate` backend: any HF relation model, with the label order YOU declare (W20)
- New backend kind `{"kind": "local_tristate", "model_dir": ..., "labels": [...], "max_length": 384}`.
  `labels` is required and must have 2 or 3 distinct names; decoding is **positional against that list**,
  never `config.id2label` (that field is stale in several of our checkpoints and reading it by name once
  produced a fake .375 collapse that was really .9583).
- A model that emits a different number of logits than declared raises `BackendError` instead of quietly
  taking the first N - verified on a real checkpoint ("produced 3 logits but 2 labels were declared").
- Real-model verification on the Linux box: g25 driven through this backend reproduced the pipeline's stored
  predictions on all 120 checked pairs (agreement 1.000, accuracy .8083); a second checkpoint (g33_numpos)
  runs through the identical path (accuracy .8333).
- 4 new tests (368 total) + 39th smoke gate.

## 0.5.0 — 2026-12-23
### `tools/decision_rule.py`: post-hoc rules must survive a holdout, not a one-row gain (W21)
- `sweep ROWS.jsonl [--fit dev --holdout test] [--taus ...]` evaluates the built-in rule
  (`revert_low_margin`: if the model says `refutes`, the pair is numeric - a numeral appears in BOTH claim and
  evidence - and the top-1 margin is below tau, use the runner-up instead).
- Every row of the table reports **fired / fixed / broke / net**, not just accuracy. `audit()` refuses to
  promote a rule whose holdout net gain is under 3 rows: `do not promote: tau=0.300 holdout net=-1 (needs >=3)
  acc -0.53pp on n=188 - too few flips to trust`.
- Measured on the 600-pair set: the dev-selected tau=.30 looked like +0.25pp but that was **one** row
  (3 fired of 412); on the 188 test pages it went **-0.53pp** (3 fired, net -1). Eighth mechanism closed.
- 4 new tests (372 total) + 40th smoke gate; rows shipped as `examples/stress_tasks/numeric_rule_rows_600.jsonl`.

## 0.5.1 — 2026-12-23
### Release readiness: the quick start now actually works from a wheel (W22)
- **Doc bug fixed**: the README quick start began with `git clone https://github.com/YEHO-ha/yuejian-eval.git`,
  a repository that is private and not published - so the first instruction could not work for anyone outside.
  It now installs a wheel and runs the bundled demo, and says plainly that this is private / not on PyPI yet.
- **`python -m yuejian_tools.demo`**: one command, offline, no model - scores the two synthetic prediction
  files against the 36-sample en/zh/yue fixture and writes an offline HTML review
  (36 samples, both runs .9167, one row fixed / one broken by construction). The fixtures ship **inside** the
  package (`--paths` prints them), so an installed copy needs no repository checkout.
- **`yuejian --version`** added (it used to print usage and exit non-zero).
- **`docs/RELEASE.md`**: pre-release checklist, what has actually been verified (Windows 3.12 + Ubuntu 3.10),
  what has NOT (macOS), and the five claims that must not be made before a real PyPI upload.
- Verified: wheel **and** sdist build; sdist contains `tools/`, `pyproject.toml`, `README.md`, `LICENSE` and the
  packaged data; a **clean venv** install runs `--version` and the demo from site-packages.
- 3 demo tests + 1 version test (376 total), 41st smoke gate (`PASS demo n=36 acc=.9167 fixed=1 broke=1`).

## 0.5.2 — 2026-12-23
### `tools/agreement.py`: an expert panel needs more than a two-sheet kappa (G5)
- `fleiss --sheet A=... --sheet B=... [--sheet C=...]`: Fleiss' kappa with **variable raters per item**, plus
  per-class "when called, how often unanimous" agreement and a `disagreements()` triage list ordered by the
  least-agreed items, with 1-1-1 ties explicitly flagged (`unresolved_tie`).
- `gold ... --out`: majority gold at `--min-agree` (default 2). Anything below the bar and every tie goes to
  `unresolved` **instead of being silently outvoted**.
- `plan --kappa 0.7 --half-width 0.10`: how many items are needed before kappa's 95% CI is narrow enough to
  conclude anything. Simulated, and labelled as such: at kappa~0.70, n=30 gives +-0.159, n=50 +-0.126,
  **n=80 +-0.099**, n=120 +-0.081 - so "label 30 items and look" has no statistical value.
- `model --preds --gold`: kappa plus per-class P/R/F1 between a model and expert gold.
- 9 new tests (385 total) + 42nd smoke gate; `docs/ANNOTATION_PROTOCOL.md` section 9 documents the workflow and
  states plainly that the planning curve is simulated, not a real annotation result.

## 0.5.3 — 2026-12-23
### `tools/pilot_pack.py`: blind pilot packets that are actually blind (`make / check / score`)
- `make --data ... --probs ... --n 80 --split dev`: half "model least certain" + half random, writes
  `pilot_items.jsonl` (id/claim/evidence + empty label fields - this is what annotators get), a **sealed**
  `pilot_key.json` (gold / model prediction / margin), and `pilot_README.md`.
- `check --items`: leakage gate - refuses a sheet that carries `gold/probs/pred/expected/margin/relation`
  (non-zero exit), so "we forgot to strip the answer key" cannot reach an annotator.
- `score --sheet A=.. --sheet B=.. --key ..`: agreement + disagreement triage + majority gold + expert-vs-sealed-gold
  + expert-vs-model (kappa with per-class P/R/F1).
- `--split dev` keeps test untouched so it stays a clean final check set.
- 8 new tests (393 total), 43rd smoke gate (`PASS pilot_pack blind=True gold=1 unresolved=1`),
  `docs/ANNOTATION_PROTOCOL.md` section 10 documents the workflow and restates: no real annotation yet, so G5 is blank.

## 0.5.4 — 2026-12-23
### `tools/difficulty.py`: difficulty grading and label-noise triage, with the measurement that says don't use them
- `grade`: scores items on sentence count, evidence/claim length, claim-evidence trigram overlap and
  "claim numbers missing from the evidence", cuts tiers, and - when predictions are supplied - reports accuracy
  per tier plus a `verdict`. On the 600-pair set: easy .8850 / mid .7550 / hard .7750, **not monotone**, verdict
  "grading NOT supported". So the tier names are not a difficulty claim and not a queue key.
- `screen --split dev|test`: splits each signal at its median and reports the accuracy gap, so a signal has to
  survive a held-out split before you believe it. Measured: dev ranks sentence count (-11.1pp) and overlap
  (-10.7pp) top, test flips sentence count to +5.1pp; only "longer text is slightly harder" keeps its sign.
- `suspects`: label-noise candidates (supports with no content overlap, insufficient with near-identical
  evidence, supports with numbers absent from evidence). Measured precision ~10%: 86 of 600 flagged, 10 read by
  hand, 9 were legitimate paraphrase - **never auto-delete rows with this**.
- 9 new tests (402 total), 44th smoke gate, `docs/AUDIT.md` documents both the usage and the measured caveats.

## 0.5.5 — 2026-12-23
### `tools/review_pack.py`: measured numbers and the must-not-claim list on one offline page
- Builds `review_pack.json` + `review_pack.html` (no external assets, no scripts) from whatever is available:
  service routing from a probability dump, blind-pilot status (present / item count / leak check / not yet
  annotated / 80-item kappa plan), and the difficulty-audit verdict.
- Carries a **hard-coded unverified inventory** as data - G5 expert gold blank, Cantonese tristate pass = 0,
  natural-domain R09 BLOCKED, "beyond a native LLM" not claimable, not on PyPI, macOS unverified - plus the nine
  falsified mechanisms, so a demo cannot silently round tooling up into capability.
- Every number is paired with the exact reproduce command; a test asserts the warning and the reproduce section
  survive (a review pack without its warning is worse than none).
- 7 new tests (409 total), 45th smoke gate, `docs/REVIEW_PACK.md` documents the rules.

## 0.5.6 — 2026-12-23
### Cross-language slice in the review pack: `--xling NAME=probs.jsonl`
- `review_pack.build(xling=[...])` adds a "3b. 跨语言切片" table with tristate accuracy, binary projection
  coverage/accuracy and the auto-archive band per language, so the Chinese numbers and the Cantonese numbers sit
  side by side and the degradation is visible instead of implied.
- Ships a real Cantonese fixture (`examples/canto_legal/`, also packaged): 360 rows, g18 tristate probabilities on
  **translated** Cantonese claims over Chinese evidence. Measured: Cantonese tristate .6806, binary .825 coverage
  @ .8249, but at the same conf>=.90 threshold the auto-archive band is 16 items @ .6875 versus 210 @ .9333 on the
  Chinese slice - the calibrated threshold does not transfer, which is exactly why the pack must show both.
- 2 new tests (411 total), 46th smoke gate pins the direction (`zh auto_acc > yue auto_acc`),
  `docs/CROSS_LANGUAGE.md` records what may and may not be said (Cantonese tristate pass is still 0; the data is
  translated, not natural).

## 0.5.7 — 2026-12-23
### `tools/lang_calib.py`: fit a threshold on one language, then judge it on the holdout
- Closes the loop W27 opened. Protocol is fixed before any number is seen: fit temperature on dev by 3-class NLL,
  sweep thresholds on dev, pick ONE with a pre-declared rule (`--min-acc`, `--min-n`), evaluate that one on the
  holdout, and print `holds` plus a one-line verdict. Picking no threshold is a valid answer, not a failure.
- Measured on Cantonese (dev 100 / holdout 360, g18 tristate): best temperature 1.35, best dev band .8387 at 31
  items, no band reaching .90 => `chosen=null`; the dev-best band on the holdout gives 89 items @ .8539; ECE .0805
  dev / .0634 holdout. Verdict: Cantonese has no >=.90 band at this model quality (~.85 @ ~25% coverage versus
  .9333 @ 35% in Chinese), so no auto-archive rule should be shipped for it.
- 8 new tests (419 total), 47th smoke gate asserts the tool is *allowed* to report "no usable band",
  `docs/LANG_CALIB.md` records the discipline; dev fixture ships in the wheel.

## 0.5.8 — 2026-12-23
### `tools/paired_test.py`: same items, two sides, one honest difference
- Two accuracy numbers reported side by side can differ by noise or by sample difficulty. This tool aligns two
  probability dumps by `id`, then reports accuracy per side and the paired difference, an exact two-sided McNemar
  test on discordant pairs, a paired bootstrap CI over items, and a label-shift table that locates the gap.
- Measured on the real Cantonese set (360 items, same model, same evidence, Chinese vs Cantonese claim): .7194 vs
  .6806, paired difference +3.89pp, 95% CI [0.83, 7.22]pp, McNemar b=25/c=11 p=.0288; shifts concentrate on
  refutes->insufficient (11) and refutes->supports (9), i.e. the damage lands on refutation detection.
- 9 new tests (428 total), 48th smoke gate pins the paired direction and significance,
  `docs/PAIRED_TEST.md` records the discipline (alignment required, exact test, no CI borrowing across models).

## 0.5.9 — 2026-12-23
### `paired_test --equal-coverage`: abstention is not a free lunch
- `compare_equal_coverage()` reports three numbers together: full-set accuracy with abstention counted wrong (the
  operating point a user feels), each side's coverage, and accuracy on jointly answered items (the fair
  discrimination comparison). A model that abstains can otherwise post a high accuracy on the subset it answers.
- Measured on the W30 Cantonese arms: baseline tristate .6806 over all 360 versus a binary fine-tuned arm .8583,
  but on the 297 jointly answered items .8249 versus .8687 - so ~13.4 of the 17.8 points were the removal of the
  abstain option, and the genuine discrimination gain is 4.4pp (p=.035). Pinned by a smoke gate so no report can
  quote the headline gain without the equal-coverage number beside it.
- 3 new tests (431 total), 49th smoke gate, docs/PAIRED_TEST.md carries the table.

## 0.5.10 — 2026-12-23
### `tools/scenario_sheet.py`: one offline page for "which scenario is weak" and "how much can be auto-filed"
- Renders from a probability dump: headline (accuracy, auto-file coverage and accuracy, human queue, ECE), a
  per-shape table with bars, a reliability diagram with ECE, a gold-vs-prediction confusion table, and a preview of
  the 20 least confident items for the human queue. Inline SVG/CSS only, no scripts, no external assets.
- Measured on the 600-pair set (g25/s17): accuracy .8050, ECE .0259, auto-file 164 items = 27.33% at .9451 with
  abstentions excluded from the band, per shape table_kv .8200 / qa_short .8050 / summary_para .7900.
- States the口径 difference from `service_pipeline` (35% includes confident-but-abstaining rows) so the two numbers
  are never mixed; 6 new tests (437 total), 50th smoke gate asserts per-shape output and zero external references.

## 0.5.11 — 2026-12-23
### `service_pipeline --bundle DIR`: one command, one offline folder, two denominators stated
- Wires `review_pack` and `scenario_sheet` behind a single flag and writes `index.html` with the headline numbers,
  links to both pages and the reproduce commands. Because all pages come from one probability dump, their numbers
  agree by construction instead of by careful copying.
- The index prints BOTH coverage figures side by side - 35.00% @ .9333 (service_pipeline: confident rows including
  abstentions) and 27.33% @ .9451 (scenario_sheet: abstentions excluded) - and says they must not be mixed, because
  quoting only the higher one overstates automation and quoting only the lower one hides the production figure.
- 5 new tests (442 total), 51st smoke gate builds the bundle and asserts four offline pages with both coverage
  values; `docs/SERVICE_BUNDLE.md` documents the layout and the rule. `--pilot/--audit/--xling` pass through so a
  submission folder can carry the pilot status, audit verdict and cross-language slice in the same run.

## 0.5.12 — 2026-12-23
### `tools/config_matrix.py`: run A/B/C together, and block cross-item-set ranking
- Builds one table for every service configuration in a `service_config` file and attaches a comparability verdict
  per row, plus an explicit warning for each pair whose item sets differ, because printing three configs in one table
  invites readers to rank rows that were measured on different questions.
- Measured: A (Chinese tristate, 600 pairs) 35.00% at .9333; B (same 600, binary projection) 49.67% at .8691 - more
  coverage at lower accuracy, a tradeoff rather than a gain; C (Cantonese legal 360) 49.44% at .9101, declared
  incomparable with A/B.
- Records an asset correction: the previously quoted "Cantonese legal 72.87% @ 99.47%" cannot be reproduced from the
  shipped `canto_test360_probs.jsonl` (it holds g18 tristate probabilities; its binary projection scores .7917), so
  that figure now requires naming the model and probs source or is treated as unreproducible.
- 5 new tests (447 total), 52nd smoke gate asserts three rows, two "meaningless difference" warnings and an empty
  comparability list for the Cantonese row; `examples/service_configs_v9_matrix.json` ships as a runnable config.

## 0.5.13

### Version-regression slice guard (r314 software)
- `tools/version_regression.py`: report a `coverage` block (`base_rows/new_rows/common_ids/base_only/new_only/ids_identical`)
  and **exit 3 when the two runs do not cover the same ids** unless `--allow-partial` is passed — a delta between two
  different item sets is meaningless. Per-policy rows now carry `delta`.
- 3 new unit tests (604 total) + a 68th smoke gate (`version_regression id_slice_guard rc=3/allow_partial rc=0`). — 2026-12-23
### `tools/power.py`: exact paired sample size, so "n>=600 pairs" is a calculation not a slogan
- Exact-binomial McNemar power (no normal approximation): `smallest_n(pi_d, delta)`, `mde(n, pi_d)`, `se_pp(n)`,
  and `n_for_ci(half_width)` for the separate question of how many items a descriptive accuracy needs.
- Numbers this fixes for the project: with 600 pairs and 10% discordance the minimum detectable paired effect is
  4.0pp (80% power); a 3pp effect needs 915 items; a 5pp effect needs 295; a single accuracy of +/-3pp needs 1,068
  items and +/-2pp needs 2,401. Consequence: any "no difference" claim from the 600-pair set must state a 4pp MDE,
  and a natural-Cantonese evaluation set should be sized near 1,068 rather than reusing 360 (whose descriptive
  interval is about +/-5.2pp).
- 43 new tests (490 total), 53rd smoke gate pins 915/295/4.0pp/1,068 so the arithmetic cannot drift;
  docs/POWER.md states the reporting rule (significance needs n/pi_d/delta; non-significance needs the MDE).
