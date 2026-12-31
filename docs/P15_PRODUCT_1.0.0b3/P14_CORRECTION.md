# P14 → P15 更正说明

- P14 的历史目录 `docs/P14_PRODUCT_1.0.0b2/`、截图、运行结果、acceptance 与 wheel 全部保留，不修改、不重写。
- P14 的 claim 示例（例如「某市2023年地区生产总值同比增长6.8%」对证据「9.9%」）曾判定 `refutes`。按 P15-02，该示例的核心规则是：**数值在证据中缺失不等于反驳**；新规则返回 `insufficient` / `pending`，并附 `NUMBER_NOT_IN_EVIDENCE`。若证据明确给出同一主体、指标、时间、地点、单位下的不同数值，才是 `refutes`。
- P14 的 `EXPERIMENTAL_HEURISTIC` 兼容字段保留，但 P15 的 `actual_method` 记录实际执行方法：`RULE_HEURISTIC`、`RULE_HEURISTIC_FALLBACK` 或 `REAL_NLI_MODEL`；不再因为 `model_dir` 存在就标 `REAL_MODEL`。
- P14 的 40k 性能结果保留；P15 重新运行 quick/deep 并报告覆盖、候选对、完整问题总数，不拿 P14 的截断 200 条冒充完整统计。
- P14 的历史结论不因 P15 重跑而被声称推翻；P15 只补充新口径和更正。
