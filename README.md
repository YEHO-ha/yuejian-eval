# YueJian Eval · 多语言 AI 应用的证据核验与可靠性测试工作台

Evaluate evidence-grounded answers in English, Chinese and Cantonese. The project aims to show **which words may contradict the evidence**, how often correct answers are flagged, and which examples could not be evaluated.

粤鉴 AI 面向知识库问答开发者。我们希望让开发者能从一条可疑回答追溯到原始证据，检查模型标出的字符，并看清误报、漏报和未完成的样本。

**v1.0.0b5 · Evaluation Agent 1.0 Beta 候选**  Python 3.10+，核心运行时仅用标准库（模型后端另需 torch/transformers）。包含 RC7 离线评测工作台与 Evaluation Agent 1.0 Beta：自然语言任务理解、规则/本地LLM/兼容API混合规划、数据集能力描述、真实评测执行、科研诊断、项目隔离实验记忆和统一 Studio。**包内不含内置模型，也不发起任何外部网络请求；Agent 的兼容 API 模式必须显式授权，否则 BLOCKED。**

P11 候选验收与证据索引：[docs/P11_AGENT_0.8.0_20261231/README.md](docs/P11_AGENT_0.8.0_20261231/README.md)。P13 产品收敛与真实验收：[docs/P13_PRODUCT_1.0.0b1/README.md](docs/P13_PRODUCT_1.0.0b1/README.md)。P14 工作台深度与真实验收：[docs/P14_PRODUCT_1.0.0b2/README.md](docs/P14_PRODUCT_1.0.0b2/README.md)。P15 核心专精与 UI 整改：[docs/P15_PRODUCT_1.0.0b3/README.md](docs/P15_PRODUCT_1.0.0b3/README.md)。P16 核心产品验收与真实科研验证：[docs/P16_CORE_ACCEPTANCE_20270101/README.md](docs/P16_CORE_ACCEPTANCE_20270101/README.md)。

首页三个核心入口是 **模型诊断 / 数据诊断 / 可靠性评测**；工业图像异常、点云配准等专业工具仍保留在既有页面，不新增无实际需求的页面。功能台账见 [docs/FEATURE_CATALOG.json](docs/FEATURE_CATALOG.json)。

Audit JSONL, score external predictions and compare two runs locally. The demo predictions are synthetic. No model runs in this package.

## Start here · 从这里开始

**[下载中英粤示例集 · 36 条 JSONL](data/examples.jsonl)** · [数据卡与署名](data/README.md) · [外部数据来源](data/SOURCES.md) · **[10 分钟 Demo](docs/DEMO.md)** · [真实数据案例研究](docs/CASE_STUDIES.md)

The public fixture contains four fictional scenarios in three languages. Change the evidence while keeping the answer fixed. The fixture is available under CC BY 4.0. Software and docs: [MIT](LICENSE).

先看同一回答在三种证据下的变化，再用 Python 3 标准库验证样本。无需下载模型。

```bash
# 1) install the workbench (offline, zero runtime deps; only model backends need torch/transformers)
python -m pip install yuejian_eval-<version>-py3-none-any.whl   # or: python -m pip install .
# 2) one command runs the bundled demo: 36 en/zh/yue samples, two synthetic prediction files, offline HTML
python -m yuejian_tools.demo
# 3) your own data (external prediction JSONL; pass both to compare two runs)
yuejian samples.jsonl --predictions preds.jsonl --baseline base.jsonl --html review.html --include-text
# 4) discover the packaged tools and check the version (1.0.0b5+)
yuejian --version      # -> "yuejian-eval 0.6.0rc1" (frozen engine version; package 1.0.0b5)
yuejian --list-tools   # -> JSON {"yuejian_eval": "...", "n_tools": 120, "tools": [...]}
# 5) Agent Studio (local only; no JSON editing required for normal users)
yuejian-studio --port 8877
# 6) Agent CLI (plan / run / memory; real model execution still requires a local config)
yuejian-agent --help
```

> This repository is **private and not published on PyPI yet**, so there is no `git clone` quick start:
> install the wheel above, or run `python -m pip install .` inside the source tree. The demo fixtures ship
> **inside** the package (`python -m yuejian_tools.demo --paths` prints their location) - no network, no model.

打开 review.html。两组演示预测是从参考标签构造的模拟输出，故意让一例修复、一例退化。总分相同也要看 changes。每次使用新报告文件名，避免覆盖已有结果。无需安装也可用 python yuejian_eval.py 替代 yuejian。

默认报告隐藏原文，但保留 ID，请使用匿名 ID。--include-text 会将回答、证据和失败原因写进 HTML，仅用于本地复查。标准输出为 JSON，可重定向到文件。

[格式与指标](docs/FORMAT.md) · [开发计划与验收](docs/ROADMAP.md) · [参与贡献](CONTRIBUTING.md) · [安全反馈](SECURITY.md)

## English Quickstart

**What it is.** An offline workbench for *evidence-grounded* answers: audit a JSONL dataset, score external
predictions, compare two runs, calibrate and route selectively, run evidence stress tests and version
regressions, gate a service threshold fail-closed from a config, and export a single self-contained HTML
report. Core runtime is stdlib-only; only the local model backends need `torch`/`transformers`.

**What it is not.** No model is bundled and **no network request is ever made**. It does not decide "truth":
it reports relation labels, character spans inside the answer, false-alarm rate on clean rows, and which
samples could not be evaluated at all.

```bash
# install (wheel, offline; or use `python -m pip install .` in the source tree)
python -m pip install yuejian_eval-<version>-py3-none-any.whl

# bundled demo: 36 en/zh/yue samples, two synthetic prediction files, offline HTML
python -m yuejian_tools.demo

# your own data: samples + external predictions (add --baseline to diff two runs)
yuejian samples.jsonl --predictions preds.jsonl --baseline base.jsonl \
        --html review.html --report summary.json --include-text
```

**Run your own model.** A local HuggingFace tristate directory can be scored directly; the label order is
**positional** and must be stated explicitly — legacy checkpoints have a stale `config.id2label`
(`entailment/neutral/contradiction`) while the head is really `[supports, refutes, insufficient]`:

```bash
yuejian samples.jsonl --local-model /path/to/tristate_model \
        --label-order supports,refutes,insufficient --max-length 384 --device cuda \
        --html review.html --save-predictions preds.jsonl
```

**Any OpenAI-compatible endpoint** can be used as the backend (key read from an environment variable only,
`--dry-run` renders the request with no network I/O):

```bash
# installed wheel: python -m yuejian_tools.api_backend ...   |   source tree: python tools/api_backend.py ...
python -m yuejian_tools.api_backend --config cfg.json --rows samples.jsonl --out preds.jsonl --dry-run
```

**Proof that the installed wheel works on real weights and real data** (commands, logs and numbers, including
a genuine packaging defect this step caught): [docs/REAL_RUN.md](docs/REAL_RUN.md).

## YueJian Studio · 本地交互报告

打开上一步生成的 review.html，可按语言、编号、修复或退化筛选，展开原文与两版定位。模拟示例中两版三态总分相同，各有一个修复和退化。当前支持同一份输入文件；请勿混用不同输入。修复统计按关系判断，位置与引用另列。

生成无标签的压力测试输入（Python 3.10+），将五种显式证据改动交给自己的模型后再导入预测：

```bash
python yuejian_eval.py data/examples.jsonl --stress data/edits.json > probes.jsonl
python yuejian_eval.py probes.jsonl
```

变体不继承参考标签。没有人工或可信参考时不能评估翻转是否正确。数据审计支持可选 split 的同组跨区检查，尚未支持语义查重。SDK 可通过 infer(samples, backend) 接收实现 predict(sample) 的本地适配器，仅传问题、回答、证据和语言。真实模型需自行配置，工具不联网调用。

## Example · 接口示例

A fictional example with two competing records. The answer uses the time from the wrong record.

```json
{
  "id": "demo-001",
  "question": "海棠場嗰場講座幾點開始？",
  "evidence": [
    {"id": "E1", "text": "海棠場講座下午三點開始。"},
    {"id": "E2", "text": "松林場講座下午五點開始。"}
  ],
  "answer": "海棠場嗰場係下午五點開始。"
}
```

A reviewer should be able to inspect the conflicting phrase `下午五點`, its original character offsets, and the relevant record `E1`. Missing evidence should remain distinguishable from an execution error.

## 本地模型、集成与证据压力测试（v0.3+）

可选：直接对本地 HuggingFace 三态模型（supports / refutes / insufficient）评测，需自行安装 `torch`/`transformers`；工具不联网、不内置权重。

```bash
# 单模型评测（位置序由 --label-order 给出，不是 config.id2label 名字）
yuejian samples.jsonl --local-model ./model_v4 --label-order supports,refutes,insufficient \
  --max-length 256 --report report.md --report-format md

# 两模型概率集成（平均 softmax）
yuejian samples.jsonl --local-model ./model_v4 --ensemble-local-model ./model_v5 \
  --max-length 256 --report ens.md --report-format md

# 证据压力测试（对 stress 对做真实评估；可加 --ensemble-local-model）
yuejian --stress-eval stress_pairs.jsonl --local-model ./model_v4 --report stress.json

# 版本回归（v5 与 v4 对比）
yuejian samples.jsonl --local-model ./model_v5 --baseline-local-model ./model_v4

# 两阶段 pairwise（v7 候选：Stage1 insuff-vs-有证据 + Stage2 sup-vs-ref）
yuejian samples.jsonl --pairwise-stage1 ./m_stage1 --pairwise-stage2 ./m_stage2 \
  --pairwise-threshold 0.5 --max-length 256 --report v7.md --report-format md
# 两阶段约为单模型 2× 延迟（两次前向）；stage1 阈值 0.3–0.8 表现平稳
```
详细上手/复现与 Python API 见 [docs/V7_PAIRWISE_QUICKSTART.md](docs/V7_PAIRWISE_QUICKSTART.md)；自检 `python tools/quickstart_check.py`。

报告在基础指标外，还给出**校准 ECE**、按置信覆盖的 **selective 准确率**，以及**弃判策略**（覆盖率 / 自动准确率 / 错误捕获率 / refutes↔insufficient 混淆错误捕获率），均基于预测 `scores`。`--label-order` 是模型输出**位置序**，请按训练时的标签顺序填写；搞错会把 refutes 与 insufficient 颠倒。

> 数据合法性提示：`insufficient` 必须是**同页异句（缺必要信息）**的真实“不足”；**不得**用无关页面的 donor 句冒充，否则会把三态指标虚高（本项目已因此作废一批粤语 dev 数字）。

## Tools 索引（`tools/`，均为 stdlib-only、可离线）

> 0.5.84–0.5.85 新增 `source_screen.py`：异构原始数据集（不同字段名/嵌套 payload/逐记录许可/质量旗标）→ 规范化标注候选池（字段映射 + 过滤 + provenance/分组/许可保留），供 `pilot_pack.py` / `annotate_kit.py` 下游使用；另新增 `consensus.py` 将多标注员表合并为 gold（严格多数；否则取仲裁表，或进 dispute 队列待人工）；`examples/annotation_campaign_demo/` 提供筛源→盲包→共识金标的可运行端到端示例。

| 工具 | 作用 |
| --- | --- |
| `smoke_ci.py` | 端到端自检门：评测流水线 + version_regression 门 + 均衡 stress 门 + offline report 门（`PASS offline_report inline_svg=True no_network=True`）。 |
| `report_html.py` | JSON spec → **单文件离线 HTML**（内联 SVG 柱状图 + 表格，无 CDN/JS/网络，HTML 转义）。 |
| `compose.py` | **按语种组合推理**：按样本 `lang` 路由到各单语种模型预测并统一评测（`--pred key=path --lang-map zh=zh,yue=yue`）。 |
| `quality_route.py` | **按证据长度路由**：短证据走 short 模型、长证据走 long 模型（`--pred short=.. --pred long=.. --threshold N`），适用于可能截断/多句的输入。 |
| `prior_adjust.py` | **二分类先验下调**：对 `insufficient` 概率乘 `--insuff-prior w`（<1）再 argmax，把三态模型拉到 supports/refutes 二分类场景；输入为概率 dump（`id/order/probs`）。 |
| `aggregate.py` | **多证据聚合**：同 claim 多条候选证据逐条打分后池化（mean/max/noisy_or/top1/weighted）。实测朴素池化会崩（.85→.01–.08）；正确用法是先按 `p(insufficient)` 选相关证据再分类（见 CASE_STUDIES §15）。 |
| `audit_data.py` | **数据审计**：重复 id、缺失字段、标签分布/失衡、证据长度统计、近似重复（3-gram 签名）→ 一键 `verdict`，适合上传前体检。`--conflict-report` 额外给出**标注冲突候选清单**（否定极性相反/数字缺失/字面覆盖低，只出清单不改标签）。`--shortcut-cue FIELD` / `--shortcut-cues F1,F2` 做**捷径风险审计**：单个廉价线索若几乎决定标签（recall≥.95 且 precision≥.80）就告警"别拿这个线索训"，多线索模式给风险排序短名单，`--shortcut-auto` 直接由 claim/证据算出五条表面线索再审计。三类数据风险决策见 [docs/DATA_AUDIT.md](docs/DATA_AUDIT.md)。 |
| `annotate_kit.py` | **三态人工标注**：`sample`（按标签分层，可选按模型不确定性优选边界样本）/ `check`（完整性校验）/ `kappa`（Cohen's κ + 各标签一致率）。配合 `docs/ANNOTATION_PROTOCOL.md`。 |
| `calib_check.py` | **校准/选择性上线判定**：对单个概率 dump 报 acc/ECE(10)/AURC/温度CV，并按**声明规则**（`--min-acc/--min-coverage`）给出 SHIP / DO NOT ship 与选定 τ（诚实回答"这条规则下到底能不能上线"）。 |
| `threshold_transfer.py` | **阈值可迁移性**：`within`（同一 dump 多切分 dev→holdout 通过率）/ `cross`（一个 dump 拟合阈值迁移到其余）→ 说明小样本定阈是否可靠。 |
| `recipe_transfer.py` | **配方迁移审计**：给定服务配方（温度+门控）与目标概率 dump，判定配方可**直接借用**还是**必须重拟合**——借温是否恶化目标 ECE、与目标自拟合温度差距；输出 `transfer_ok`/`refit_required`（把「温度不跨 split 迁移」结论固化为可复用上线门）。 |
| `domain_breakdown.py` | **分域表现拆解**：概率 dump + id→域映射 → 逐域 n/准确率/Wilson 95% CI/insufficient 率与总体；可选第二份 dump 给**跨 split 秩稳定性**（Spearman、各 split 最低域、bottom-k 交集）。回答「模型在哪类弱、这个弱跨 split 稳不稳」。 |
| `service_preflight.py` | **配置驱动 fail-closed 上线闸门**：逐场景用自身概率跑声明规则，报配置 `(conf,margin)` 实际接纳刀；任一场景不达标 **exit≠0**（`--allow-fail` 可暂缓）。 |
| `lang_report.py` | **跨语言/跨条件诊断**：同批 items 两臂并排 acc/ECE/AURC/ship + A→B 位移 + **逐臂置信阈值带表**（τ .80/.85/.90/.95 的覆盖/带内acc/Wilson CI，并给"是否达到声明规则"结论；只报可部署阈值带，不报乐观 top-k 切片），出**单文件离线 HTML**（无外链）。 |
| `repro_audit.py` | **可复现审计**：给定原始概率 dump 与归档**已记载指标**，独立重算并逐字段比对，任一不符 **exit≠0**——把"可追溯"变成可执行能力。仓库 `examples/repro_specs/` 为回归清单。 |
| `paired_test.py` / `power.py` | **配对显著性与把握度**：精确 McNemar、等覆盖比较、`MDE(n,π_d)`——任何"无差异"结论必须先报 MDE，禁止拿小 n 宣称微小差异。 |

### 校准 / 选择性 / 可复现 快速上手
```bash
# 单档校准 + 上线判定（声明规则：acc>=.90 且 coverage>=.20）
python -m yuejian_tools.calib_check --probs probs.jsonl --min-acc 0.90 --min-coverage 0.2 --out calib.json

# 阈值稳定性 / 跨集迁移
python -m yuejian_tools.threshold_transfer --probs a=a.jsonl --probs b=b.jsonl --min-acc 0.90 --min-coverage 0.2 --splits 50

# 配置驱动上线闸门（不达标 exit≠0）
python -m yuejian_tools.service_preflight --config scenarios.json --min-acc 0.90 --min-coverage 0.2

# 跨语言/跨条件诊断 → 自包含离线 HTML
python -m yuejian_tools.lang_report --a zh=zh.jsonl --b yue=yue.jsonl --html report.html

# 版本回归：两次预测对比（不同 id 集默认拒绝，rc=3；--allow-partial 才按交集比）
python -m yuejian_tools.version_regression --base base.jsonl --new new.jsonl --out reg.json
# 校验文档指标可从原始 preds 复现（任一不符 exit≠0）
python -m yuejian_tools.repro_audit --spec examples/repro_specs/canto_arms.json

# 臂×seed A/B 判定：改动是真提升还是 seed 噪声（3 seed/臂 → 配对 McNemar + MDE + 判定）
python -m yuejian_tools.ab_seeds --arm A=a17.jsonl,a23.jsonl,a31.jsonl \
    --arm B=b17.jsonl,b23.jsonl,b31.jsonl --json-out ab.json --md-out ab.md
```

> 一句话口径：**ECE 只说明概率准不准，AURC 才说明置信能否隔离错误**——温度校准常降 ECE 但不保证降 AURC；上线看 AURC/等覆盖，不只看裸 acc 或 ECE（见 `docs/CALIBRATION.md`）。

## Model routing guidance (from measured evidence, controlled synthetic)

- **Single primary model is enough for most cases**: the zh-canto mixed model (g10) beats q15 on both general relation (acc 1.0 vs .966) and near-miss 3-class (acc .986 vs .773). **Do not add scenario/lang routing for its own sake** — it gives no general gain.
- **Composition is capability-gap driven only**: use it when one language/metric is clearly weaker on a single model (e.g. q15 Cantonese hard-legal recall .59 → route Cantonese to g10/g11), or when inputs may be truncated/noisy (g11/g13 dominate partial/long evidence).
- **No class-level/score stacking** (V7 decision: decision bias + overfit).
- See `MODEL_CARD.md` §10–§11 for the checkpoint registry and composition usage.

## Scenario switching (binary vs tristate vs truncated evidence)

One model rarely wins in every regime; the workbench supports switching at inference time:

| Regime | Choice | How |
|---|---|---|
| Complete evidence, **binary** (supports/refutes) | tristate model + prior down-weight | `tools/prior_adjust.py --insuff-prior 0.1` (measured +1.1pp vs raw, +1.7pp vs v4 on official test, 3 seeds) |
| Complete evidence, **tristate** (need insufficient) | same model, raw | `--insuff-prior 1.0` |
| Evidence may be **truncated / noisy** | partial-augmented model, route by length | `tools/quality_route.py --pred short=.. --pred long=.. --threshold N` |
| **Multi-language** | per-language model | `tools/compose.py --pred zh=.. --pred yue=..` |

These are separate, composable tools; `tools/smoke_ci.py` gates all of them.

### CI gate examples · 门限示例
```bash
# fail the build if macro-F1 on the stress set drops below 0.80
python tools/stress_report.py pairs.jsonl --min-macro 0.80 --out stress.json

# fail if the new run regresses vs the base (acc drop beyond 0.5pp or more regressed than fixed)
python tools/version_regression.py --base base.jsonl --new new.jsonl --tol 0.005 --out verreg.json

# data health gate before upload
python tools/audit_data.py --data samples.jsonl --out audit.json
```
Real measured evidence for all of the above lives in [docs/CASE_STUDIES.md](docs/CASE_STUDIES.md).
| `gen_report_demo.py` | 用真实示例指标生成 `examples/report_demo/`。 |
| `stress_report.py` | 证据压力集 per-label P/R/F1 + macro + Wilson CI + 失衡标记。 |
| `error_decomp.py` | **误差质量分解 + 可修上限**：按 标签×证据重叠 等分桶，给每桶错误数/占全部错误比/占数据比/**完美修复上限(等覆盖)**，并给现实 30%/50% 修复情景；回答"该投哪个桶、最多能涨几个点"。`--bucket-by label|overlap|label_overlap`，`--pool` 可按 uid 关联原始 claim/证据（重叠定义与 `slot_features` 同口径）。 |
| `version_regression.py` | 两版预测对比：acc/macro、转移（fixed/regressed）、策略分层。 |
| `human_loop.py` | 人机协同曲线：按不确定性排序，人工复核 top-k% 的混合准确率 + 高置信自动归档统计；`--targets` 反解目标准确率所需人工量。 |
| `audit_plan.py` | 结果抽检计划：按错误率算 95% 检出所需样本量 + 零错误时的错误率上界（rule of three）。 |
| `service_pipeline.py` | 端到端：概率→自动归档/人工划分→抽检计划→各策略（采信/抽检/整批重审）期望准确率；**`--mode binary`** 先丢弃 insufficient 并归一化 sup/ref（二分类任务口径）；**`--sweep`** 输出 90/95/97/98% 覆盖率前沿；**`--config`** 按场景配置批量跑并出合并离线 HTML（`--out-dir` 每场景 JSON）；**`--temp`** 归档前温度缩放（<1 锐化系统性过度保守的模型，如粤语校验器最高置信仅 .93）。 |
| `slot_features.py` | 事实槽位一致性表面特征：claim 数字缺失数 + 字符 bigram 覆盖率 + 否定极性/方向/比较（可解释、免训练）。 |
| `pair_audit.py` | 成对训练数据审计：同 claim 的「正证据 vs 对照证据」配对合法性（负证据不得与正证据相同、label 合法、选项 `--allow-same-label`），不合法即退出码 1。 |
| `archive_sweep.py` | 自动归档阈值扫描：覆盖率–准确率前沿 + 达标准确率下的最大覆盖（binary/argmax 两种解码）。 |
| `stratified_eval.py` | 分层可靠性：按 `--by len|count|sent`（数值）**或任意类别字段**（domain/lang/source/scenario）分层，报每层准确率、自动归档覆盖与归档准确率（与 probs 按 id 关联，免训练），`--min_n` 过滤小层。 |
| `compare_models.py` | 多模型并排比较（acc/macro-F1/各类召回/自动归档覆盖与准确率），支持 binary、先验校正；用于 g22/g25 这类「场景选型」。 |
| `native_baseline.py` | **原生 vs 训练后基线对比 + 配对 McNemar 精确检验**：两路概率 dump 按 id 配对；原生侧可用 `--native-map src:dst,...` 把任意标签名（CONTRADICTION/NEUTRAL/ENTAILMENT）翻译到规范三态后聚合；输出两路 acc/macro-F1/per-class F1、Δpp（acc/macro）与不一致对 (b=native错trained对, c=native对trained错) 的双侧精确 McNemar p 值。把「超过原生基座」做成可审计可复现的工作台步骤（只出数、不下结论）。E2E：Erlangshen-330M 零样本 .6546 vs 同基座训练集成 .8671（+21.25pp，b=663 c=68 p≈1.8e-123）。 |
| `data_admission_audit.py` | **数据准入审计（训练前守门）**：扫 JSONL 数据集查准入阻断类——非法标签 / 重复 id / 跨组泄漏(same input_sha256 不同 group) / 无答案(answer 空且无证据≠正常) / 未知当负(char=0 但 quality≠verified_negative) / 来源未映射 / 历史排除穿透。逐类计数 + blocked，缺文件退出2、有阻断退出1。stdlib，脱敏。 |
| `holdout_gap_audit.py` | **in-domain vs held-out 泄漏检测**：逐模型比较同一指标的 dev(in-domain) 与 held-out(lock/OOD)，落差**同时**超绝对阈值(默认 .10)与相对阈值(默认 .15)即标 `leakage_suspect`；只出落差与旗标、不下真值结论。输入 JSON（裸列表或 `{"models":[...]}`），`--metric` 选键、`--abs-gap/--rel-gap` 调阈值；有疑似退出1、干净退出0、缺文件退出2。E2E：中文 .7776→.7132 ok；粤语 .9903→.1352 flagged。 |
| `acceptance.py` | **多 seed 验收表**：每个场景给多份概率 dump（每 seed 一份），输出准确率/归档覆盖/归档准确率的均值±std，并可渲染 markdown；一条命令产出可核对的验收页。 |
| `ab_seeds.py` | **臂×seed A/B 判定**：每臂给多份 dump（每 seed 一份，决策 `{id,gold,pred}` 或概率 `{id,gold,order,probs}`），输出每臂 acc 逐 seed/均值/样本 sd/**MDE(3×SE)**，每对按 seed 配对精确 McNemar + 合并 b/c，并给出 `significant / directional_only / inconclusive / inconsistent` 判定；所有 seed 与两臂按 id 等覆盖对齐。回答"这个改动是真提升，还是 seed 噪声"。 |
| `rule_select.py` | 带规则/标签化版本记录（修訂次數/其他地區·本區/仍然有效·失效）确定性选适用记录（`--filter`）。 |
| `regression_summary.py` | 汇总多组版本回归为表。 |
| `eval_report.py` | **单模型离线评测报告**：概率 dump（+可选 data 按 `--by domain` 分层、`--mode binary`）→ 自包含离线 HTML（总指标 + 每类召回 + 按域），总准确率带 **bootstrap 95% CI**（`--boot`）。 |
| `model_compare_report.py` | **双模型对比离线报告**：两模型同集 preds → 离线 HTML：并排 acc + 精确 McNemar + paired bootstrap CI + 标签迁移 + 按域差 + **MDE@80%（pi_d/最小可测效应/"可宣称"判定）**。 |
| `capability_card.py` | **能力看板（含来源/诚实闸门）离线 HTML**：清单式列出各能力(task/metric/value/baseline/verified/leakage)+provenance+caveat → 自包含 HTML；**若某能力标 verified 却无 provenance 则阻断（exit 1，`--allow-unverified` 可放行）**，杜绝「已验证无来源」的虚假宣称。 |
| `span_eval.py` | **字符级定位评测离线报告**：gold(char spans)+pred → 字符 micro P/R/F1 + unknown/failed/partial + clean 假报率 + per-source，出离线 HTML（`span_backend.char_span_prf` 口径；关系/定位分开）。 |
| `span_dump.py` | **跨度产物→行级概率 dump 桥接**（可选，需 torch/transformers）：单权重或多权重（逗号分隔=按字符概率平均集成）→ `{id,gold,order,probs}` 行级 jsonl，把科研跨度产物直接接进本工作台服务管道（`service_pipeline.py --config`）。行分数=答案内字符概率最大值，与行级误报/召回同口径。 |
| `span_calib.py` | **字符级校准**：在带标签的字符分数上拟合温度 `T*`（按字符 BCE NLL）+ **温度之后重选阈值**（默认「平台规则」：val F1 是平台时取最接近 0.5 的点，因为 argmax 不可复现；`--criterion fpr` 给硬误报预算用，但字符级上会退化到网格下界）。报 NLL/ECE/AP（AP 对温度不变，可当自检）+ 字符 P/R/F1/正常字符误报；`--pred-out` 直接产出可喂 `span_eval.py` 的 pred jsonl，`--out` 出离线 HTML。**只做字符级**：饱和的行级分数不要用它（行级温度不可辨识）。 |
| `slot_num.py` | **数字槽位一致性检测（确定性，无模型）**：抽答案/证据里的数字（阿拉伯、中文数字、年份数字串、百分比、单位后缀），返回答案里**证据不支持的数字字符跨度**（不是只给个 flag）。实测（粤语数字误归因 870 行：435 有换数、435 干净）：字符 **P .9905 / R 1.0 / F1 .9952**、行检出 **1.0**、干净行**误报 0.0%**。⚠️**必须由调用方设闸**：换成中文数字写法后 F1 掉到 .9473、误报升到 7.8%；在版本核对集上用**空证据**测会误报 82%（那是 harness 缺陷，已更正）：真实多版本上下文下规则**沉默**（召回 0、误报 0，因为每个数字都出现在别的版本记录里），先按题面「適用編號」选出适用记录后精度 **1.0 / 召回 .134**（只有数字型改动抓得到）——它是"同一句换了个数"的高精度探测器，用在版本核对上只是无害的补充，**不能当判定器**，且调用方必须给出适用记录而不是整段上下文。 |
| `span_route.py` | **规则优先 / 模型设闸 的跨度路由**：规则先答；规则沉默且模型自身行置信度 ≥ gate（默认 .95）才用模型，否则**弃权**（不是退回模型）。实测同一 870 行：路由 **F1 .9952 / 干净行误报 0.0%**；模型单独 **F1 .7091 且干净行误报 61.8%**；不加闸直接回退模型 **F1 .7574、误报仍 61.8%**——**回退比弃权更差**，这就是必须设闸的证据。`--pred-out` 出带 `source` 字段的 pred jsonl 可直接喂 `span_eval.py`。 |
| `span_service.py` | **按子任务配置的跨度服务**：一个 config 声明每个子任务的策略（`rule_only` / `model_only` / `rule_then_model` + gate/thr/scores），`--rows task=path` 喂数据，输出每任务指标 + 宏平均 + 带 `source` 的 pred jsonl + 离线 HTML。**同一份代码、两条策略、各自实测**：数字误归因 `rule_then_model` **F1 .9952 / 干净行误报 0.0%**（规则 435 行、模型 0 行、弃权 435 行）；版本核对 `model_only`（A-L0.10 字符模型）**F1 .9966 / 误报 0.0%**；宏平均 **F1 .9959 / 误报 0.0%**。反例也锁进测试：把 `model_only` 用到误归因上误报 61.8%，把 `rule_only` 用到版本核对上召回只有 .134——**策略不能跨子任务挪用**。 |
| `record_select.py` | **从题面选出适用记录**：多版本上下文里按题目指令挑出"适用"那一份，覆盖 5 种指令模板（`請用第N組` / `版本號大` / `編號N適用` / `最先發布` / `獲批版本`，含中文数字）。yue_test 800 行实测：**覆盖 1.000、与金标一致 1.000**（五种模板各自 100%），被选记录的文本 diff 对金标平均字符 F1 **.7929**，另一份只有 **.0013**——选择是决定性的，不是抛硬币。`span_service` 的 `preselect: true` 会先选记录再判定；指令看不懂时**返回 unknown 不猜**。0.5.22 加了**关键词层**吸收同义改写：自造 30 种改写的 dev 集覆盖率 **1.000**（in-sample）；**泛化前**在一组独立 60 题上只有 **.600**（24 题弃权、**0 题选错**），补通用词形后同一组 **1.000**、另写一组全新 60 题 **1.000**。**所有集合 agreement 恒为 1.000——错只以弃权形式出现，从不选错记录**；但自造集都被我「看过答案」，真正干净的自然语言泛化仍需第三方/真实用户指令（已登记缺口）。另附回归锁：空证据会让规则全线开火（FA .821），这正是被撤回的"82.1%"的来源。 |
| `pool_holdout_1k`（夹具） | **外部留出验收夹具**：取 `yue_fix_pool_eval`（8000 行池）里**与 yue_test(800)/yue_misattr(870) id 与 split_group 双重零重叠**的 1000 行（525 正），在这套服务链**建好之后**才第一次跑：A-L0.10 模型 **F1 .9950 / 干净行误报 0.0%**、规则 **精度 1.0 / 召回 .5665**、`rule_then_model` **.9801 < 模型 .9950**（所以版本核对配 `model_only`）、选择器 **1.000/1.000**。8000 行全量：模型 .9960/0%、规则 P1.0/R.5830、rule_then_model .9736。**边界**：同一生成器族，零重叠但不等于新领域、不是自然粤语——是分布偏移检查，不是泛化证明。 |
| `span_service --curve / --decisions-out` | **操作曲线与人工队列**：`--curve` 按阈值扫出**自动标记占比 / 自动归档占比 / 行检出 / 自动归档漏检(=1-检出) / 干净行误报 / 字符 F1**；`--decisions-out` 出 `decisions.csv`（每行 `flagged`=报可疑 或 `auto_clean`=归档，带 source 与片段）——这就是"正常自动归档、疑点送人工"的落地件。外部 8000 行实测：thr .5 检出 .9995 / 自动归档漏检 **0.05%** / 干净行误报 **0%**；thr .9 → .9942 / 0.58% / 0%；thr .99 → .9888 / 1.12% / 0%。**每个阈值上 4000 干净行都是 0 误报**，唯一代价就是自动归档漏检本身。 |
| `api_backend.py` | **接入任意 OpenAI 兼容模型/API**：配置文件只写 `base_url`/`model`/`api_key_env`（密钥只放环境变量，配置里不出现），`--dry-run` 先渲染请求不花钱；输出统一成 `{id,label,spans,raw,ok,error}`。**失败绝不当结果**：解析不出标签记 `unparsable_label`，HTTP/传输错误逐行记 `error`，`error_rate` 单列——接口坏掉不会伪装成模型分数低。仅在 429/5xx 重试。用本地 mock HTTP 服务器测（无需真网络/密钥）。 |
| `build_showcase.py` | **N 模型一览记分卡（离线 HTML）**：`--model NAME=probs.jsonl`（可重复，N 个模型）+ `--data --by domain --mode` → 自包含离线 HTML：绝对指标表（acc 带 bootstrap 95% CI / macro-F1 / 自动归档覆盖与准确率）+ accuracy 条形 + 按域分层；旧 `--results` legacy 模式保留。 |
| `gate_fit.py` | **自动归档闸门按工件拟合**（`conf>=` / `margin>=`）：`fit` 在「归档精度≥目标（默认 .95）」下最大化覆盖，每个 probs 文件拟合自己的闸门；`check` 用显式闸门打分、不达标 **exit 1**（可挂 CI）；`compare` 量化「换工件不重拟合」的坑——B 套用 A 的闸门 vs 各自拟合，出现「覆盖升高但归档精度下降」即判 `refit required`。无 gold 的行计入跳过、不当作错。实测：dev2 上 g25（1500 步）拟合 `conf≥.86 & margin≥.80`（覆盖 .543 / 归档精度 .950），g25s4500 拟合 `conf≥.95 & margin≥.00`（.521 / .955）；把新工件塞进旧闸门会归档 70.1% 但只有 .924。 |
| `contamination_audit.py` | **训练集与评测集重叠审计**（四个独立层级）：`exact_claim`（卫险）/
`exact_pair`/`exact_evidence`（去掉所有空白后逐字相同，中文语料只差空格也能抓）/`near_dup_*（≥阈值的 12 字符 n-gram
共享，只算提示）。支持评测 dump（claim/evidence）与样本文件（question/answer + 证据 list）两种 schema；
`--fail-on exact_claim` 命中即 **exit 1**，可以拒绝发布一个“答案在训练集里”的数字。实测 28,235 行训练集对
4 个评测集：无任何 claim 逐字重叠，dev2 重叠 37/2800（1.32%）、n03_v2b 4/600、**123 真实粤语 0/123**。 |
| `abstain_audit.py` | **弃权增益审计**：同一批行同时报 `three_class`（argmax，上线看到的）与
`two_way`（去掉弃权：只看 gold=supports/refutes 的行、在这两类上重新归一化取 argmax），防止“macro-F1 涨了
其实只是学会了弃权”。`--baseline` 对两个视图各做配对 McNemar；
`--fail-on-two-way-drop PP` 仅在两类能力下降超过 PP 且 p<0.05 时 ​exit 1。 |
| `error_anatomy.py` | **误差解剖**：按 gold 类给混淆对与误差的 margin 分布——擦边错（<`--close-margin`）说明该改阈值/先验/温度，**自信错**说明要改模型；可选 `--samples` 报证据长度与 claim–证据 Jaccard，`--fail-on-confident-share` 可在“这只是校准问题”站不住时让发布任务直接失败。 |
| `pr_metrics.py` | **行级 AP + 等误报 F1（AP 必须与固定误报率下的 F1 同报）**：从概率档 `{id,order,probs,gold}` 算每类 one-vs-rest 的**平均精度 AP**、**无约束 best-F1 及其代价的误报率 FPR**、以及**给定误报预算（默认 FPR≤0.05）下的最大 F1**（含阈值与达成 FPR）并给 macro；`--positive` 单类 / `--macro` 全类，`--fail-on-ap-below`/`--fail-on-eq-fpr-f1-below` 做发布闸门。补 README Scope 原「AP 待开发」缺口。 |
| `evidence_stress.py` | **多证据压力测试 + 免训练证据选择**：随证据条数增加，关系准确率下降的主因是**注意力稀释**（不是截断，maxlen 2048 并不更好）；按 claim–证据 bigram-Jaccard 选重叠最高的 1 条再判定，可把准确率拉回到单证据上限 ~0.5pp 内（`--multi-evidence`）。纯 Python、评分器注入，CI 用确定性 stub、也可接真实后端。 |
| `backend_preflight.py` | **本地模型后端预检（拒绝静默空跑）**：`assert_backend_available()` 在 torch 缺失、被 transformers 静默禁用（如 torch>=2.6 版本钉）、或模型类不可用时**带原因抛错**——避免“coverage 0.0 / 还写出报告”被误当成功。 |
| `branch_align.py` | **多分支同金标对齐 + 配对 McNemar 净修复/净伤害判定**：把关系/证据选择/跨度各分支放到同一张表。**交集 ID 只作配对诊断**，另报 `coverage`(覆盖/缺失/额外)与**全量分母 `metrics_full`（缺失预测=错，绝不用交集冒充系统指标）**、重复 ID 拒绝、`--strict`（覆盖不全即非零退出）；每对给 delta_pp、onlyA/onlyB、精确 McNemar p 与 `net_fix`/`net_harm`/`inconclusive`。 |
| `cfever_to_samples.py` | **句级 relation-only 开放数据集接入**（CFEVER / RAGTruth-NLI）：关系真值独立于 span 真值——`reference.spans`/`evidence_ids` 一律 **null=未知**（不再把 refutes 伪造成整句占位 span、不再把 insufficient 伪造成"无证据"），并保留真实输入证据与 `provided_evidence_ids`；关系指标照常计，span/引用指标分母为 0→NA，训练准入拒绝占位/伪标签。装好的 wheel 一键跑 CFEVER 自然 test 1266 行：coverage 1.0 / 独立 acc .8618 / match:true（仅关系诊断）。 |
| `quickstart_check.py` / `check_examples.py` | 上手自检、示例完整性检查。 |

示例：`examples/report_demo/`（评测+回归离线报告）、`examples/report_research/`（科研结果离线报告）、`examples/stress_balanced_real/`（真实 D40K 均衡 900）、`examples/regionsel/`（真实 region 规则回归）、`examples/service_configs_span_en.json`（英文跨度场景，L24 产物 + per-artefact T=1.45）、`examples/service_configs_span_yue.json`（**粤语跨度两个子任务场景**：版本核对 A-L0.10 / 数字误归因 L27，各自产物与标定状态分列）。

## Scope · 目标范围（真实模型适配、分区查重待开发）

| Area | Expected behavior |
| --- | --- |
| Audit · 数据审计 | Check split overlap, Unicode offsets and span boundaries. |
| Eval · 评测 | Compare predicted and reference spans. Report character precision, recall, F1, average precision (row-level via `pr_metrics.py`, plus the equal-FPR F1 that AP must be reported with; character-level AP via `span_calib.py`), false alarms and coverage. |
| Detect · 推理适配 | Connect a replaceable model backend and compare its output against native inference. |
| Review · 结果复核 | Keep evidence references and highlight potential conflicts in a local report. |

## Feedback · 反馈

See [Issues](https://github.com/YEHO-ha/yuejian-eval/issues) for proposed tasks. Please use fictional examples and include expected behavior. Do not post private conversations, credentials, restricted datasets or model weights.

欢迎用自建虚构样例说明期望行为。项目尚未发布经过独立验证的粤语模型，不应据此自动判定事实真伪或内容创作来源。
