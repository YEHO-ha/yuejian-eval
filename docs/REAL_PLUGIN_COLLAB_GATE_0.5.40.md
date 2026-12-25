# 真实插件接入 · collab_gate（跨模型条件协作门控）· 0.5.40（2026-12-25）

把已验证的 §3「条件协作」机制（r391/r392）接入发行 wheel，做成**模型无关**可配置门控（支持任意两后端/API 输出）。

## 工具
`yuejian_tools.collab_gate`（源码 `tools/collab_gate.py`）
- **输入**：两模型逐条关系概率（`--probs-a` 主模型 A、`--probs-b` 次模型 B）。行可为 `{id,gold?,order?,probs[3]}` 或关系预测 `{id,scores[3]}`（POSITIONAL supports/refutes/insufficient）。
- **决策**：两模型 argmax 一致→**自动采纳**；不一致→**送人工复核**；可选 `--conf-accept W`：不一致时若主模型 A 置信≥W 则采纳 A（高置信覆盖）。
- **输出**：逐条 trace（a_label/b_label/conf_a/decision/reason）+ summary（auto_cov、handoff_rate、a_acc、b_acc、auto_acc、handoff_acc_ifA/ifB）+ 可选离线 HTML（`--html`）。

## 为何（r391/r392 依据）
朴素概率融合在中文涨、**粤语崩**（g25 .8105→融合 .30–.53，继承 L55 粤语损伤）；「一致→自动、冲突→复核」的条件协作把粤语**自动子集准确率稳在 .79–.84**（代价：复核率↑）。本工具即该机制的通用化。

## 跨实现等价（真实 dev2 概率）
在真实 dev2（n=2800）上，A=g25s4500_s17、B=L55 s17，工具输出与 r392 研究**逐数一致**：
| 指标 | 值 |
|---|---:|
| auto_cov | **.8882** |
| auto_acc | **.9043** |
| handoff_rate / n | **.1118 / 313** |
| a_acc / b_acc | **.8443 / .8654** |

## 出货验证（离线装 wheel + 真实端到端）
- wheel `yuejian_eval-0.5.40-py3-none-any.whl` **788,122 B** `sha256=e4f20edcb352d6093847da25d3a56669512ad32433405453528a57284e035c5a`；含 `yuejian_tools/collab_gate.py`。
- 离线 `pip install --no-index --no-deps --no-build-isolation --target` → `yuejian-eval 0.5.40`。
- `python -m yuejian_tools.collab_gate --probs-a ... --probs-b ...` 于真实 dev2 概率复现上表。
- 单测：新增 `test_collab_gate.py` 9 例；全量 **810 tests OK**。
- 示例：`docs/examples/collab_gate_dev2_0.5.40.html`。

## 边界
- 门控**只聚合给定概率，不调用模型**（概率由后端/API 提供=多模型接入点）；「一致→自动」是**保守**策略：自动子集准确率高但覆盖率随两模型差异下降（粤语 55–65% 送审）。
- dev2 为项目内部 dev split（非外部独立）；非自动真值裁决；**不晋级默认/不改服务臂**；粤语仍须人工复核；六数/EN1·粤0/R09 不变，粤三态=0。
