# 全量回归与构建复核报告（FULL_REGRESSION_REPORT）

- 版本：0.6.0rc1
- 构建源码提交：`28ef78dfaa2645b8835163f69ce0a26c5ed3bf28`
- 审计基线上一提交：`5cb5e07`（tag `rc7-candidate`）
- 全量测试命令：`python -m unittest discover -p "test_*.py"`
- 结果：**Ran 1157 tests in 51.490s — OK**

## 一、测试范围

涵盖：
- 数据导入/字段映射/校验/Diff/版本/ZIP
- 分类评测、Span 评测、校准、选择性策略、模型对比
- CLI、SDK、Studio API、Studio DOM/浏览器自检
- 模型 Adapter 契约、真实 Span、dry-run、缺失依赖、部分失败、取消
- 安装/打包/版本一致性/BOM/文档一致性
- 错误分析、压力测试、审计工具、证据选择、协作门禁等 100+ 工具模块

新增/加强：
- `test_product_audit.py`：7 项（ID 变体、重复/缺失、null/空串、[]/null、Span 坐标、原始保护、ZIP 脱敏/计数/独立读取、设置接口、SDK 面）
- `test_model_adapter.py`：+3 项（Span 转换、Span 缺文件、分类转换）
- `test_studio_uiux.py`：增加设置/分页/诊断标记校验

## 二、三次干净构建

同一提交 `28ef78d`，三个独立输出目录 `_pq_build/b1..b3`：

| 构建 | wheel 大小 | wheel 文件 SHA256 |
|---|---:|---|
| b1 | 948,465 | `79c08c834d616b102f61e2fa180d42ba42f633e242cccdfef37b668ca46895f6` |
| b2 | 948,465 | `d8231b48c3440ddd8e5cb20a026c0516514a3475721785e5602c01fd4797f8f9` |
| b3 | 948,465 | `3b3faa940b3464da667e5f1df3b658378f2c23be2e23fcb9c0609d98395bbbfe` |

逐成员内容比对：

- 成员数：3 × **173**
- 成员名集合：完全相等
- 成员内容 SHA 差异：`[]`（无）
- 结论：**内容可复现（content-reproducible），文件级 SHA 不同仅因为 ZIP 内嵌时间戳。**

> 不宣称 bit-for-bit reproducible：ZIP 的本地时间字段和压缩实现会导致文件级 SHA 不同；这是已解释、已实测的差异，不是构建不确定性。

## 三、安装后独立验证

`python -X utf8 verify_install.py`：

```json
{"ok": true, "steps_ok": 17}
```

包括：build、install、import_from_site、demo、studio_e2e、check_examples、external_cli、backend_cli、preflight_cli、repro_audit_cli、shortcut_auto_cli、error_decomp_cli、ab_seeds_cli、per_class_diag_cli、g1_eval_cli、api_backend_dryrun 全通过。

`verify_install` 自身也会构建一次 wheel，文件 SHA 为 `8e95c3...` / `30a347...`（与三次构建不同的时间戳），同样 948,465 bytes；这进一步佐证“文件 SHA 差异来自时间戳”。

## 四、关键功能回归

| 回归项 | 结果 |
|---|---|
| 分类 CLI 外部文件 | total=36，coverage=.9444，macro-F1=.971014 |
| SDK evaluate | total=36，macro-F1=.971014 |
| Studio 安装副本三分类 | macro-F1=.555556，accuracy=.666667（故意 1 错） |
| Studio 批量推理 baseline | coverage=1.0，status done |
| 真实 Span（安装后 wheel） | 30/30 completed |
| Diff 原始保护 | SHA 不变 |
| ZIP SHA | 64 位 SHA256，8 文件全部校验 |
| 设置接口 | version=0.6.0rc1，offline=true，bind=127.0.0.1 |

## 五、回归失败时的处理规则

- 回归失败立即停止集成，不回滚测试用例来“通过”。
- 不修改原有指标口径来迎合结果。
- 已验收工件不覆盖；新构建放独立目录。
- 本次无回归失败；发现的 `spans: []` vs `null` 漏报已作为真实缺陷修复并纳入回归。

## 六、结论

**全量 1157 测试通过，安装后独立验证 17/17 通过，三次构建内容 173/173 一致。** 质量审计版可交付内部试用；公开发布保持 CONDITIONAL PASS。
