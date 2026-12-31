# P15 真实验收摘要

状态：`COMPLETED_PRIVATE_BETA_CANDIDATE`；公开发布 `PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`；人工试用 `BLOCKED_NO_REAL_PARTICIPANT`。

## 1. 评估正确性

- `agent/eval_alignment.py`：稳定行键，重复 ID 不覆盖；`trustworthy_pairing=false` 时抑制配对；跨全量分母/有效预测/coverage 同时报告。
- `agent/workbench_service.py`、`model_diagnostics.py`、`generic_eval.py`：遇到重复数据集 ID 或重复预测 ID 显式阻断，不再静默取一条。
- 单元测试：`test_p15_eval_alignment.py`、`test_p14_workbench.py`、`test_p14_data_governance.py` 通过。

## 2. Claim 语义

- `agent/claim_semantics.py`：数值缺失 => `insufficient` + `NUMBER_NOT_IN_EVIDENCE`；高词面重叠不直接支持；主体/事件/指标/时间/地点/单位/统计范围/限定词分开比较。
- `agent/claim_verify.py`：`score_type=HEURISTIC_UNCALIBRATED`；模型失败 `RULE_HEURISTIC_FALLBACK`；真实模型 `REAL_NLI_MODEL`。
- 单元测试：`test_p15_claim_semantics.py` 8 个通过；P14 `test_p14_reliability.py` 兼容字段保留。

## 3. 粤鉴专项插件

- `agent/yuejian_config.py`、`agent/yuejian_pipeline.py`；插件 `yuejian_claim_pipeline` / `yuejian_relation_hf`。
- 关系模型需 `label_order`；g25 顺序 `[supports, refutes, insufficient]`，已在实际推理中按 `pos` 顺序运行并核对 accuracy .8443。
- 单元测试：`test_p15_yuejian_plugin.py` 5 个通过。

## 4. 数据治理

- `agent/data_diagnostics.py`：quick / deep 双模式，完整问题统计和分页，原始行定位。
- `tools/audit_data.py`：冲突候选不再保留前 200 条截断，`n_items` 与 `items_truncated=false` 显式返回。
- 真实 40k quick：40000 行，5.15s，覆盖 33.34%，1077 个问题项；deep：140.48s，覆盖 100%，候选对 29,229，近似组 0。
- 真实关系池 quick：17,558 行，覆盖 15,115 可扫描行（86.08%），1,929 近似组。
- 原始文件 SHA 前后一致；未修改原始数据。
- 单元测试：`test_p15_data_governance.py` 3 个通过。

## 5. UI 整改

- 统一设计变量：`--surface-*` / `--text-*` / `--border-*` / `--accent-*` / `--success|warning|danger`，dark/light 全量覆盖。
- 去掉 P14 硬编码浅色值；删除旧/新重复卡片（每页只保留 P14 新卡片）。
- 导航重组为四个主入口（首页 / 模型诊断 / 数据治理 / 可靠性评测）+「高级功能」保留 14 页。
- 数据治理页：真实文件导入、quick/deep 选择、问题总数与分页、查看原文。
- 模型诊断页：两真实 run 的多模型对比、协议、配对、高置信错误。
- 可靠性页：claim 语义/方法/限定/疑点，明确规则回退。
- 真实 Chrome：`screenshots/acceptance.json` 8 步 COMPLETED，9 张截图；dark 最差主按钮 8.81:1，light 最差主按钮 5.93:1。
- 像素审计：dark 截图白底像素占比 ≤1.1%，light 首页高亮像素占比 66.6%，未出现深色主题大面积白面板。

## 6. Windows/Linux

- Windows `pip install --target` 安装 P15 wheel 后：bootstrap 版本 `1.0.0b3`，HTTP/API 11 步 COMPLETED。
- Linux `pip install --target` 同 wheel：同样 11 步 COMPLETED。
- 结果文件：`http_check_windows.json`、`http_check_linux.json`。

## 7. 测试

- 全量 `python -m unittest discover -q`：`Ran 1434 tests`，`OK (skipped=1)`。
- 未新增跳过；原有 P14 1409 项与新增 P15 25 项全部保留。
