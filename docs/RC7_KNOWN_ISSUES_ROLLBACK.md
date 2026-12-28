# RC7 已知问题与回滚方案

## 已知问题 / 限制（均为可见、非阻断）
1. **Job 进度粒度**：大样本时按阶段+逐样本汇总真实递增；但引擎本体为单次调用，极小样本会瞬间 100%，不会伪造百分比。
2. **Span CSV 编码**：默认 UTF-8-SIG（Excel 友好）；可用 `bom:false` 关闭。Span 仅支持明细/汇总 CSV（此前“Span 不支持 CSV”已在 RC7 补齐）。
3. **历史/数据集上限**：历史保留最近 200 条；数据集无自动清理（删除需确认，原始上传 `originals/` 永不随数据集删除）。
4. **单用户本地**：Studio 仅 127.0.0.1；无并发多用户隔离（定位为本地科研工作台）。
5. **规划中模块**：声明抽取 / 证据检索 / RAG / 安全检测为 disabled“规划中”，未实现，不冒充完成。
6. **文档**：RC6 目录内 `REAL_DEVICE_ACCEPTANCE.md`/`ACCEPTANCE.md`/`PACKAGE_INDEX.md` 的 G2 旧状态未就地改写（RC6 冻结）；更正表在 `docs/RC7_ASSET_AUDIT.md §4`，待授权后同步。

## 回滚方案
- 分支式回滚：全部改动在 `work/rc7-product-ux`；`git revert <commit>` 或切回 `de4086e` 即恢复 RC6 行为。
- **RC6 发布工件未覆盖**：wheel `107fae2c…`、SHA 清单、bundle、source zip 均未改动；RC7 仅源码分支演进。
- 单个功能回滚点（按提交）：
  1. `feat(data): studio_rc7 …`（校验/质量/Span CSV）
  2. `feat(ui): studio_ui_v7 …`（新前端）
  3. `feat(studio): RC7 API wiring …`（服务端任务/历史/数据集接口 + 测试）
  4. `docs: RC7 …`
- 若新 UI 异常：`git revert` 第 3/2 个提交可只回退前端/接口，不影响引擎与 CLI。
- 数据安全网：所有删除均在 `datasets/<id>`；`originals/<sha>.txt` 永久保留，误删可重建。
