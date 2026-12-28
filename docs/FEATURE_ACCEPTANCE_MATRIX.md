# RC7 功能验收矩阵（FEATURE_ACCEPTANCE_MATRIX）

- 版本：0.6.0rc1
- R2.1 审计基线源码：`eeb9f9b`（wheel `bf54350f...`）
- R2.1 文档审计：20 份最终文档、21 张截图
- 验收原则：PASS = 真实实现且本机实测通过；PARTIAL = 功能存在但不完整；BLOCKED = 缺外部条件；FAIL = 实跑失败；NOT IMPLEMENTED = 未实现。
- 测试基线：**1165/1165 通过**；安装后独立验证 **全部记录步骤通过**。

## A. 核心评测功能

| 编号 | 功能 | 验收操作 | 通过判据 | 结果 |
|---|---|---|---|---|
| F-01 | JSONL 导入 | 上传 `data/examples.jsonl`，`/api/inspect` | 行数=36，字段识别成功 | PASS |
| F-02 | JSON 数组导入 | 传入 JSON 数组文本 | 解析为行且无格式错误 | PASS |
| F-03 | CSV 导入 | 传入表头 CSV | 行数正确；嵌套字段需 JSON 列（文档说明） | PASS |
| F-04 | 字段映射 | 自动推荐 id/text/gold；手动修改后校验 | mapping 生效，缺字段报错定位 | PASS |
| F-05 | 分类评测 | CLI/SDK/Studio 三路径 | total=36，coverage=.9444，macro-F1=.971014 | PASS |
| F-06 | 三分类完整性 | 安装副本 3 类全有 | accuracy=.666667，macro-F1=.555556 | PASS |
| F-07 | Span 评测 | `[start,end)` gold/pred | 字符指标、未知/空 span 统计正确 | PASS |
| F-08 | 错误样本分析 | 运行结果 + `error_decomp` | 错误条数、最高桶、逐样本可查看 | PASS |
| F-09 | 模型对比 | `--baseline` 与 `compare_models` | 生成对比指标/回归结果，rc=0 | PASS |
| F-10 | 校准/选择性策略 | SDK `calibration`/`selective_policy` | 有 scores 时返回 ECE/阈值表；无 scores 明确返回 None（接口行为已文档化） | PASS |

## B. 数据与实验管理

| 编号 | 功能 | 验收操作 | 通过判据 | 结果 |
|---|---|---|---|---|
| F-11 | 数据集保存 | `/api/dataset_save` | 元数据含版本、SHA256、样本数、来源 | PASS |
| F-12 | 数据集版本比较 | `/api/dataset_diff` | 增/删/改/未变计数正确；行序无关 | PASS |
| F-13 | 多稳定 ID | qid/uid/sample_id/id | 可跨字段名对齐；重复/缺失明确报错 | PASS |
| F-14 | Null 与空串 | note=null vs "" | 判定 modified，保留 old=null/new="" | PASS |
| F-15 | 数组与 null | spans=[] vs null | 判定 span_changed，保留 []/null 区别 | PASS |
| F-16 | Span 坐标修改 | [0,2]→[0,3] | kind=span_changed，坐标原样返回 | PASS |
| F-17 | 原始数据保护 | Diff 前后原文件 SHA256 | SHA 不变 | PASS |
| F-18 | 历史记录 | 搜索/筛选/详情/重跑/复制/删除/批量删除 | 18 条真实历史可用；分页正常 | PASS |
| F-19 | 实验 ZIP | `/api/run_zip` | 样本数=3；SHA256SUMS 全部匹配；可独立解压读取 | PASS |
| F-20 | ZIP 脱敏 | 数据集名及 predictions 附加字段含 `sk-SECRET...` | **逐成员解压后**检查全部成员文本（不是扫描压缩字节）；原值不出现 | PASS |
| F-21 | ZIP 不含密钥 | 检查 manifest/report/run.log | 敏感键/值替换为 `***REDACTED***` | PASS |

## C. 推理与 Adapter

| 编号 | 功能 | 验收操作 | 通过判据 | 结果 |
|---|---|---|---|---|
| F-22 | Adapter schema | `catalog()` / `metadata()` | `rc7.adapter.v1`，任务/模型标记完整 | PASS |
| F-23 | baseline-heuristic | 批量推理 | 确定性输出；`is_model=false`，不冒充模型 | PASS |
| F-24 | local-hf-span 真实推理 | 安装后 wheel + EuroBert | 30/30 completed；产物 SHA 可核验 | PASS |
| F-25 | local-hf 三分类 | `status` | 无 checkpoint → 明确 BLOCKED，不生成随机预测 | BLOCKED |
| F-26 | OpenAI-compatible | status/dry-run | 无 endpoint/key → BLOCKED；dry-run 不产出预测；出网有拦截 | BLOCKED |
| F-27 | 批量部分失败 | Flaky adapter 单测 | 成功保留、失败单列，不伪造空预测 | PASS |
| F-28 | 取消 | 适配器取消单测 + Studio job cancel | 状态 `cancelled`，已落盘结果可审计 | PASS |
| F-29 | 预测产物 | `preds.jsonl/failed.jsonl/meta.json` | 数据集版本/SHA、权重 SHA、耗时、覆盖齐全 | PASS |
| F-30 | 自动进入评测 | `inference_load` → 工作台 | 可直接加载并评测，覆盖=1.0 | PASS |

## D. 交付与安装

| 编号 | 功能 | 验收操作 | 通过判据 | 结果 |
|---|---|---|---|---|
| F-31 | CLI | 安装后 `yuejian --version/--list-tools/评测` | 版本正确；工具 120 个；total=36 | PASS |
| F-32 | SDK | 安装后导入并 `evaluate/render` | total=36；HTML 10776 字符；无源码路径依赖 | PASS |
| F-33 | Studio 启动 | 安装后 `python -m yuejian_tools.studio_server` | `/api/health` ok，bind 127.0.0.1 | PASS |
| F-34 | Studio 完整流程 | 导入→校验→评测→历史→ZIP→Diff→推理 | 全链路 ok，zip 8 文件、coverage 1.0 | PASS |
| F-35 | Windows 安装 | 全新 venv + wheel | 安装 rc=0，CLI/SDK/Studio 通过 | PASS |
| F-36 | Linux 安装 | 全新 venv + wheel | 安装 rc=0，CLI/SDK/Studio 通过 | PASS |
| F-37 | 三次构建 | 同 commit 三次 clean build | 173 成员逐文件 SHA 相同；文件 SHA 只差时间戳 | PASS |
| F-38 | 离线 | 无网络运行 | 演示/Studio 自包含，无外部 URL | PASS |
| F-39 | 设置与帮助 | `/api/settings` + UI | 版本/目录/监听/离线/快捷键齐全 | PASS |
| F-40 | 键盘与可访问性 | focus-visible、Alt+1..6、Ctrl/Cmd+K、Esc | 页面实际可聚焦/切换 | PASS |

## 汇总（40 项验收检查）

- PASS：**38**
- PARTIAL：**0**
- BLOCKED：**2**（F-25 本地三分类、F-26 OpenAI 真实端点）
- FAIL：**0**
- NOT IMPLEMENTED：**0**
- 总计：**40 项**（F-01 至 F-40，逐行一致）

### 40 项检查与 15 类产品功能的关系

- **40 项**是细粒度验收检查，用于把每个功能拆成可观察的通过判据；**15 类**是 PRODUCT_AUDIT 的产品功能分类。
- 多项检查归属同一产品功能。例如 Model Adapter 类对应 F-22～F-30；其中 F-25/F-26 外部条件未满足（BLOCKED），因此**产品功能层面 Model Adapter 记为 1 项 PARTIAL**。
- 其余 14 类产品功能全部含 PASS 检查，故产品层面为 **14 PASS / 1 PARTIAL / 0 FAIL / 0 NOT IMPLEMENTED**。
- F-03（CSV 嵌套字段）仍为 PASS，但在证据列注明“嵌套字段需 JSON 字符串列”，这是使用限制，不是功能失败。

## 未完成/不可宣称

1. 本地三分类真实精度：无 checkpoint，保持 BLOCKED，不得用随机模型或 mock。
2. OpenAI 真实端点：无 endpoint/key，保持 BLOCKED。
3. 真人试用（G3）：未执行，不能用自动测试替代。
4. 粤语三态正式合格：仍为 0，独立研究任务，不在本产品版本内伪造达标。
5. 公开发布：门禁为 **CONDITIONAL PASS**；内部试用可。
