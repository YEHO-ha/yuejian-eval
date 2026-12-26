# 一键全链路工作台 E2E｜2026-12-27

> 软件 P0 收尾（r620）：把前几轮分散的阶段**串成一条命令一次跑完**，产出**单一自包含仪表盘**：
> `claim + 证据` → **真实关系前向(g25)** → **未知路由** → **字符高亮(span 模型)** → **模型对比(g22)** → **单页 HTML + JSON**。
> 复用既有 `local_backend` + `span_backend`（**不新增 CLI，工具冻结**）。三次真实前向在同一 GPU 上顺序加载（先关系后 span，显存安全）。

## 结果（真实前向，device=cuda、span_device=cuda）
- 20 条中粤混合案例（zh CFEVER 10 自然 + yue D40K 10 构造）。
- **acc g25=0.70 / g22=0.65；一致率 0.80**；**未知路由（conf<0.90）=15 条**；**有 span 12/20，共 25 个字符 span**。
- 31.25s（三模型各轮前向）；loglas 哈希 `71009ff1…`（与 r618 一致=确定性、非缓存）。
- 产物：`pipeline_dashboard.html`（自包含：逐案例面板含 claim 高亮 `<mark>`、证据、gold、g25/g22、置信、路由标记、span；+汇总表）、`pipeline_receipt.json`。

## 管线结构
| 阶段 | 组件 | 说明 |
|---|---|---|
| 关系判断 | g25_joint_s17 | 三态 + 置信；conf<0.90 → 未知→人工队列 |
| 模型对比 | g22_joint_s17 | 与 g25 是否一致（分歧指向高错误，见 r618） |
| 字符高亮 | l05_m1_span_reload(span_backend) | claim 上被证据不支持处标黄 |
| 导出 | 内置 | 单页 HTML + JSON（离线可开） |

## 诚实边界（不变）
- **ILLUSTRATIVE 管线**，非能力/粤语能力声明；yue D40K 为**构造**（natural_gold=False）；acc 只证明管线跑通、不当准确率吹。
- g22 为研究候选（有数据风险）仅作对比臂；span 模型为 zh/en 训练，**非粤语 span 能力**。
- 唯一未接入环节=**从原始长文本自动抽 claim**（当前 claim 直入，需 LLM/抽取器，另计）。

## 复现
```
PYTHONPATH=INST:<libs> python3 _sw_pipeline_e2e.py   # local_backend/span_backend 在 wheel 顶层模块
```
