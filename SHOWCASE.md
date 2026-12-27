# YUEJIAN Eval — 证据核验与 AI 可靠性测试工作台（Showcase）

> 一个可**离线独立安装运行**、面向多语言/多场景的**证据核验 + AI 可靠性测试**工作台。
> 核心命题：真实检索会给出「1 条正确证据 + 若干干扰证据」；把干扰一起喂模型会**灾难性崩塌**，**先选证据再做判断/定位**可拉回 oracle；本工作台把"选证据、测压力、评模型、看报告、定服务闸门"全做成可复现工具。

## 能做什么（能力分类）
| 类别 | 代表工具（部分） |
|---|---|
| 证据压力测试 | `rel_evid_stress`（关系 K-干扰）、`span_evid_stress`（字符定位 K-干扰） |
| 重排/选择器接入 | `rerank_select`、`service_select_judge`（多选择器 3 臂对比 + 小结） |
| AI 可靠性 / 选择性弃权 | `select_riskcov`（覆盖率-精度 + 信任闸门"自动 vs 人工"） |
| 统一评测 / 版本回归 | `stratified_eval`、`compare_models`、`version_regression`、`regression_summary` |
| 数据审计 | `audit_data`、`pair_audit`、`contamination_audit`、`abstain_audit` |
| 校准 / 路由 / 服务 | `span_calib`、`quality_route`、`rule_select`、`service_pipeline`、`service_config` |
| 离线报告 / 可视化 | `report_html`、`compose`、`service_select_judge`（内联 SVG HTML） |
| 生成式模型/多模型评测 | `gen_judge_eval`（关系 macroF1 / 证据选择 selector_acc / 字符定位 char-PRF 三任务；内置 difflib 离线基线 + 随包真实粤语样例；内联 SVG HTML） |
| 鲁棒性/误报筛查 | `robust_screen`（构造同页异句候选 + 误判率 + 噪声分桶，把模型误差与候选标签噪声分开；`_NOT_gold`） |
| 多模型鲁棒性/标签噪声 | `cross_model_agree`（多模型逐项误判率 + 跨模型一致性 + `--target` 误差分解：误判拆「标签噪声 vs 真误差」；`_NOT_gold`） |
| 错误归因（标签瑕疵 vs 真弱） | `error_attrib`（目标类逐项 P/R/F1 + 按「证据充分性」拆错误：证据稀疏→疑标签瑕疵、高重合→细粒度冲突漏判；表面特征启发式） |
| 自动校准（无标签场景开关） | `calib_auto`（仅看模型 p(supports) 判"欠支持"→护栏式抬 supports 权重；mean_p_supports<0.28 才启用；有 gold 则报前后 macroF1） |
| 模型适配（真实 checkpoint） | `local_checkpoint_backend`（离线可安装；`--selftest`/`--demo` 内置启发式、`--ckpt` 接真实 HF 权重；产出工作台统一 preds；真权重 20 行 demo macro_f1 .8611） |
| 论文取数 / 诊断 | `paper_tables`（结果 JSON→MD/LaTeX 表 + `--check` 防漂移）、`per_class_diag`（逐类 P/R/F1 诊断） |
| 三分类评测 / 污染门 | `g1_eval`（probs dump→macro-F1/per-class/混淆/bootstrap 95%CI + 置信闸门 + claim 污染重叠门；`--selftest` 确定性；通往 G1 自然三分类评测协议） |

共计 **112 个可执行工具模块**（tools 共 114 模块）、**1086 项单元测试**、**37 篇 docs**。全部纯离线、无外部依赖（核心路径），HTML 报告单文件内联 SVG、只含聚合数值不含原文。随包真实样例的**一键命令→实测数值→研究出处**见 `docs/REPRODUCIBLE_RESULTS.md`。

## 安装
- 本地 wheel（私有包，不发布公有 PyPI）：
  ```
  pip install yuejian_eval-0.5.95-py3-none-any.whl
  ```
- 或源码树直接用 `PYTHONPATH` 指向仓库根（`python -m yuejian_tools.<tool>`）。

## 一键 Demo（离线、确定性、无需权重）
见 [`examples/README.md`](examples/README.md)，或直接跑：
```
python examples/run_demos.py     # 或 examples/run_demos.ps1 / .sh
```
产出到 `examples/_out/`：8 个 demo（两份压力曲线 + 服务选择-判断/风险-覆盖弃权/生成式判官关系-选择-定位 的内联 SVG HTML + JSON）。

## 与粤鉴AI科研的衔接（已接入的有效插件）
- 选择器风险-覆盖弃权（`select_riskcov`）= 研究 RISKCOVERAGE_20261226 的工程化。
- 多选择器 3 臂对比（`service_select_judge --rel_scores`）= 研究 v2/listwise 重排器的对比可视化。
- 生成式判官评测（`gen_judge_eval`）= QMAX-02 研究（Qwen3-8B vs 域内小专模：关系/选择/长证据/字符定位）的工程化；字符定位的 char-PRF 与内置 difflib 基线、随包真实粤语样例即该研究的可复现成品。

## 边界与口径（诚实声明）
- 软件为**私有本地**版本（不 push 公有仓库）。
- 不宣称"超越原生大模型"或"粤语达标"；粤语三态正式合格=0。
- 六数 40000/40000/14154/5600/3750、EN1·粤0、R09 BLOCKED 口径不变。
- Demo 用合成数据演示机制；真实指标须用真实模型与数据复算（见各 tool 的 `--help`）。
