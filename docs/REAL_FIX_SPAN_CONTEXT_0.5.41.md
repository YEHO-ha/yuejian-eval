# 真实缺陷修复 · span_backend 静默空上下文（context 字段）（2026-12-25 r397 / 0.5.41）

## 缺陷（真实、静默错）
`HFCharSpanBackend.predict` 只从 `sample["evidence"]` 取段落；若用户数据把段落放在 `context`（RAGTruth 派生数据普遍如此），旧代码会**用空段落块**跑预测——**不报错、但结果是错的**（r394 定位评估首轮 200 行全废即此诱因之一）。

## 修复
新增 `context_texts(sample)`：
- 优先 `evidence`；缺失时回退 `context`（支持 str 或 list、dict/str 元素）；
- 两者都没有才返回 `[""]`（纯答案预测）。
`predict()` 改用 `context = context_texts(sample)`。**向后兼容**（有 evidence 的行为不变）。

## 验证
- 单测：`test_span_backend` 新增 `ContextTextsTest` 5 例（evidence 优先 / context 回退 / str 包裹 / 空 evidence 回退 context / 都无→[""]）；该文件 26→**31 OK**；全量 **815 tests OK**。
- **真实端到端**（发行 wheel 0.5.41 + 真实权重 l05_m1_span_reload，`long_span_lock` 前 8 行，GPU）：
  - 带 `context`（新行为）vs 剥掉 `context`（旧空上下文行为）：**8 行中 5 行输出不同**；例 `ragtruth-10621`：context 版 7 个 span（旧空上下文版仅 1 个乱标），`ragtruth-641/6505/5449`：context 版 0 span（旧版各 1 个误标）。
  - 这直接证明旧行为在 RAGTruth 风格数据上**静默误标**，修复后正确消费段落。

## 出货
- wheel `yuejian_eval-0.5.41-py3-none-any.whl` **788,266 B** `sha256=2fbfbd7887427798193e9ac09752f08ab0cb9086c535877ca0fd3eb0629e2ff1`；离线 `pip install --no-index --no-deps --target` → `yuejian-eval 0.5.41`。
- 全量 **815 tests OK**。

## 边界
- 仅修输入解析（不改变模型/指标口径）；不新增工具、不改默认服务臂；六数/EN1·粤0/R09 不变，粤三态=0。
