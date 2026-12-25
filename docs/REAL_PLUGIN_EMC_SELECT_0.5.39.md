# 真实插件接入 · emc_select（MAX vs EMC 多证据聚合/选择）· 0.5.39（2026-12-25）

把已验证的 **Rank-EMC 科研插件**（`service_emc.py`，I09/I10 .6185→.8570）作为「有效科研插件」接入发行 wheel，做成**模型无关**的可复用工具（多模型/多 API 均可喂概率）。

## 工具
`yuejian_tools.emc_select`（源码 `tools/emc_select.py`）
- **输入**：JSONL 行 `{id, gold?, evidences:[{entail,contradict,neutral, own?, text?}]}`（概率可来自任意后端/API；亦接受 `probs:[s,r,i]`）。
- **输出**：逐条 trace（`max`/`emc` 的 label + cited 证据索引）+ summary（`acc_max/acc_emc/fixed/broke/decided`）+ 可选离线 HTML（`--html`）。
- **算法**：MAX = 逐类跨句取最大再 argmax；EMC = 跨句 max-entail vs max-contradict 决策，neutral/insufficient 仅当两者都 < 阈值（`--thr`，默认 .5）。高 neutral 的无关干扰句不再否决真实句。

## 跨实现等价（真实概率）
在**真实 R1 逐证据概率**（n03_v2 sub48，K=1 跨页干扰，`TrainedNliBackend g05_q15_r1_s17_big`）上，工具输出与 r388 研究服务**逐条一致**：
| 指标 | 值 |
|---|---:|
| acc MAX | **.7917** |
| acc EMC | **.8958** |
| EMC 修正 / 弄坏 | 6 / 1 |

## 出货验证（离线装 wheel + 真实端到端）
- wheel：`yuejian_eval-0.5.39-py3-none-any.whl`，**784,488 B**，`sha256=73f81b7767db470439c51d4e35f1e32a6cff47102066fd399ed5981a010098aa`；含 `yuejian_tools/emc_select.py`（yuejian_tools 119 模块）。
- 离线安装：`pip install --no-index --no-deps --no-build-isolation --target <t> <whl>` → `yuejian-eval 0.5.39`。
- 端到端：`python -m yuejian_tools.emc_select --probs <真实概率> ...` → `acc_max .7917 / acc_emc .8958`（与源码/研究一致）。
- 单测：新增 `test_emc_select.py` 9 例；全量 **801 tests OK**。
- 示例：`docs/examples/emc_select_n03_sub48_0.5.39.html`。

## 边界
- EMC 收益**仅在有干扰证据时**出现；无干扰时 MAX==EMC（全量 n03 K=0 均 .8217）。不夸大为普适增益。
- 工具**只做聚合/选择**，不调用模型；概率需由后端/API 提供（这正是「支持多模型/多 API」的接入点）。
- 控制性评估、非自动真值裁决；非粤语；不改默认服务臂；六数/EN1·粤0/R09 BLOCKED 不变，粤三态=0。
