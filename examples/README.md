# 示例（Examples）— 一键离线 Demo

所有 demo **离线、确定性、无需模型权重**，用合成数据演示机制。产物写到 `examples/_out/`。

## 安装后（推荐）
```
pip install yuejian_eval-0.5.48-py3-none-any.whl
python examples/run_demos.py
```

## 或源码树
```
set PYTHONPATH=<repo-root>
python examples/run_demos.py
```

## 五个核心 Demo
| # | 命令 | 演示什么 | 产物 |
|---|---|---|---|
| 1 | `python -m yuejian_tools.rel_evid_stress --demo` | 关系 K-干扰压力：all_mean 崩塌 vs 覆盖度选择≈oracle | JSON（stdout） |
| 2 | `python -m yuejian_tools.span_evid_stress --demo` | 字符定位 K-干扰压力：char-AP 崩塌 vs 选择≈oracle | JSON |
| 3 | `python -m yuejian_tools.rerank_select --demo` | 注入外部重排器后的选择曲线（多臂） | JSON |
| 4 | `python -m yuejian_tools.service_select_judge --demo --html _out/service_select.html` | 服务选择-判断（关系+定位）可视化 | 内联 SVG HTML |
| 5 | `python -m yuejian_tools.select_riskcov --demo --html _out/riskcov.html` | 风险-覆盖弃权：自动 vs 人工闸门曲线 | 内联 SVG HTML |

## 真实数据（可选，需真实分数/模型）
- 证据压力（真实 dump）：`rel_evid_stress --rel_dump dump.jsonl`
- 多选择器对比：`service_select_judge --rel_dump dump.jsonl --rel_scores "a=a.jsonl" --rel_scores "b=b.jsonl" --html out.html`
- 风险-覆盖：`select_riskcov --dump dump.jsonl --scores "listwise=list.jsonl" --out r.json --html r.html`
详见各工具 `--help` 与 `docs/`。
