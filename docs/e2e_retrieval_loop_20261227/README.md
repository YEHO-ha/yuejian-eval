# 检索→真实前向 闭环 E2E｜2026-12-27

> 软件 P0 续（r616）：补齐「**证据检索**」阶段，串起「用户 claim → BM25 检索 → 真实模型前向 → 三态」，并做检索影响 A/B。复用既有 `local_backend`（stdlib BM25 + 既有后端），**不新增 CLI**（工具冻结）。

## 做法
- 语料池：CFEVER 自然测试 1266 条 evidence（中文）。BM25（字符二元组，k1=1.5,b=0.75）对 claim 检索 top-3。
- 20 条查询（supports 10 + refutes 10）。每条跑**两次真实前向**（`g25_joint_s17`，device=cuda）：①检索到的 top-3 证据拼接 ②金标自身证据（oracle）。

## 结果（真实前向）
- **retrieval recall@3 = 0.45**；**acc(检索证据)=0.65** vs **acc(金标证据)=0.90** → **检索缺口 25.0pp**。
- 21.38s，约 0.535s/次前向；每次 logits 各异（拼接 sha `aa7bdfef…`，实时非缓存）。
- 产物：`retrieval_loop_receipt.json`（逐查询检索命中/双预测/置信）、`retrieval_loop.html`（自包含，20 案例×检索段+双预测），含 ok31/bad9。

## 解读 & 边界（诚实）
- **核心发现：检索是闭环瓶颈**——给对证据时 g25 达 0.90，但 BM25 只 45% 把金标证据捞进 top-3，下游掉到 0.65。与科研 RETRIEVAL_E2E（干扰稀释）方向一致，是**真实、可复现的引擎**，不是能力缺陷的掩饰。
- BM25 为 stdlib 字符二元、无重排、无 embedding；**未调优**，recall 偏低属已知方法限制。
- 数据：CFEVER 中文（真自然二类）；**非粤语、非能力声明**。仍缺：claim 抽取（当前直接输入）、多模型对比（下一增量）。

## 复现
```
PYTHONPATH=INST:<libs> python3 _sw_retrieval_loop.py   # local_backend 在 wheel 顶层模块
```
