# 文档一致性检查报告（DOCUMENT_CONSISTENCY_REPORT）

- 版本：0.6.0rc1
- 产品源码提交：`eeb9f9b644c6f803a7a7a7e54852f14cafbe60be`
- R2.1 文档集合：20 份最终文档
- 检查脚本：`test_release_consistency_r2.py`（12 项）
- 结果：**5 / 5 PASS**；全量回归 **1165 tests OK**

## 一、数量与状态一致性

| 检查 | 结果 |
|---|---|
| 文档数量 | 20 份全部存在，每份 >100 字节 |
| F-01 至 F-40 | 40 / 40，无缺号 |
| 矩阵逐行状态 | PASS 38、BLOCKED 2、PARTIAL 0、FAIL 0、NOT IMPLEMENTED 0 |
| 汇总状态 | `PASS：**38**`、`BLOCKED：**2**`，与逐行一致 |
| 15 类产品功能 | 14 PASS / 1 PARTIAL；Model Adapter 因 F-25/F-26 BLOCKED |
| 测试数量 | PRODUCT、FEATURE、FULL_REGRESSION、GATE、DATA 均为 1165；全部文档不再出现旧计数 |
| 截图 | 恰好 21 张 `final_*.png`，名称与索引一致 |

## 二、版本与源码提交一致性

- 所有核心文档版本为 `0.6.0rc1`。
- 产品源码提交统一为 `eeb9f9b644c6f803a7a7a7e54852f14cafbe60be`。
- `rc7-quality-audit-r2` 是**源码仓库**的既有 Tag，R2.1 **不移动、不覆盖**；R2.1 另建 `rc7-quality-audit-r2.1`。
- `yuejian-rc7-r21-delivery` 是 R2.1 私有交付仓库，和源码仓库分开记录。

## 三、Linux 安装方式一致性

- `INSTALL_RECHECK_R2.md` 明确 R2.1 使用 `--without-pip` 严格隔离 venv，并从宿主本地 pip 离线 bootstrap。
- `PRODUCT_AUDIT.md` 不再把 `--system-site-packages` 作为 R2.1 结论。
- `LINUX_INSTALL_REPORT.md` 顶部明确区分：历史轮次 `--system-site-packages` 只是旧 workaround，不是 R2.1 结论。

## 四、SHA 清单与交付目录

- 交付目录 `rc7_release_final_r21`：实际 **45** 个文件。
- `RELEASE_SHA256.txt`：**44** 条清单条目，不包含自身。
- 分类：wheel 1、source zip 1、`docs/*.md` 20、`screenshots/*.png` 21、`.gitattributes` 1。
- 每个条目重新计算 SHA256，0 缺失、0 不匹配。
- `SHA256_INTEGRITY_REPORT.md` 与 `FINAL_DELIVERY_CHECKLIST.md` 的数量/分类一致。

## 五、控制字符与冲突检查

- 20 份文档均无 BEL、TAB 或其他非换行控制字符。
- 已修复 `DATA_INTEGRITY_TEST_REPORT.md` 的 `\x07` 损坏文本、`api_key` 与 `test_zip_security_r2.py` 断裂。
- 当前测试/截图数量以本报告第 18、19 行为准；历史报告中的旧数量/旧截图表述不再作为当前结论。
- Release Gate 仍为 **CONDITIONAL PASS**，未出现 `结论：**PASS`。

## 六、结论

文档一致性检查通过；20 份文档、21 张截图、44 条 SHA 清单和 45 个实际文件对齐。该结论只覆盖文档/交付一致性，不改变模型质量和发布门禁结论。
