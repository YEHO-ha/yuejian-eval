# RC7 详细设计：Release Candidate 发布门禁

> 状态：发布设计，不构成正式发布授权。  
> RC6 为冻结基线；RC7 candidate 与 RC6 工件必须分开保存。

## 1. 发布目标

形成一个可安装、可追溯、可复现、可审计、可回滚的 RC7 候选版本。发布验收只证明当前候选工件达到门禁，不自动授权上传 PyPI 或创建公开 Release。

## 2. 版本策略

1. 先盘点当前源码版本、CLI 版本、SDK 版本、Studio 显示版本和 wheel 元数据。
2. 确定唯一版本来源，推荐从 package metadata 读取，避免多个文件硬编码。
3. 预发布版本遵循 PEP 440，例如 `X.Y.Zrc1`；具体版本号需在实施前检查当前历史并统一。
4. README、Quickstart、MODEL_CARD、CLI `--version`、SDK、Studio 关于页、Release Notes 必须显示同一版本。
5. 所有文档明确区分 RC6 stable baseline 与 RC7 candidate。
6. G3 真人试用、真实远端 API、真实模型等未通过项必须标记 BLOCKED / NOT VERIFIED，不得以“版本已构建”覆盖功能验收缺口。

## 3. 构建环境冻结

每次构建记录：
- 源码仓库和 commit SHA；
- branch/tag；
- Python 版本；
- OS/架构；
- pip/build/setuptools/wheel 版本；
- 依赖锁定文件及 SHA；
- 构建命令；
- 环境变量（仅变量名，禁止记录秘密值）；
- 构建开始/结束时间。

必须从干净工作目录构建，不得依赖开发机残留文件、未提交文件或全局 site-packages。

## 4. 三次独立构建

同一冻结 commit，在三个独立目录/干净环境中执行相同构建命令。

每次产物：
- wheel；
- source archive；
- 构建日志；
- 文件清单；
- 每个文件 SHA256；
- 总体 SHA256。

比较维度：
1. wheel 内文件路径集合；
2. 每个解压文件内容 SHA256；
3. 归一化源码内容；
4. 元数据、依赖和入口点；
5. 包内是否混入缓存、临时文件、测试私有数据、凭据、绝对路径。

若整体 wheel SHA 不同，进一步比较文件内容；若只是 ZIP 时间戳/压缩顺序等容器元数据差异，必须明确报告，不得直接写“完全 bit-for-bit reproducible”。若内容文件有差异，定位原因、修复并重新执行三次。

## 5. 干净环境安装矩阵

最低矩阵：

| OS | Python | 安装来源 | 必测 |
|---|---|---|---|
| Windows 10/11 | 项目支持版本 | RC7 wheel | CLI、import、Studio |
| Linux | 项目支持版本 | RC7 wheel | CLI、import、Studio |
| Windows | 核心依赖最小集 | RC7 wheel | 离线评测不依赖 ML extras |
| Linux | 核心依赖最小集 | RC7 wheel | 离线评测不依赖 ML extras |

每个环境：
1. 创建全新 venv；
2. 只安装构建产物；
3. 不从源码目录运行；
4. 执行 CLI help/version；
5. Python import；
6. 执行 SDK 最小示例；
7. 启动 Studio；
8. 完成数据导入→评测→错误诊断→历史→导出；
9. 验证数据持久化；
10. 记录日志、退出码、截图。

额外检查：
- 端口被占用；
- 目录无写权限；
- 缺少可选 ML 依赖；
- 模型文件不存在；
- 外部 API 未配置；
- 浏览器启动失败；
- 用户取消任务。

## 6. 全量回归门禁

| 门禁 | 内容 | 通过条件 |
|---|---|---|
| G0 源码 | commit/tag、源码可取回 | 源码可追溯 |
| G1 构建 | 三次构建比较 | 内容一致或差异完整解释 |
| G2 安装 | Windows/Linux 干净安装 | 核心流程通过 |
| G3 CLI/SDK | 入口和 API | 无回归 |
| G4 分类 | 指标、混淆矩阵、逐样本 | 与冻结基线一致 |
| G5 Span | TP/FP/FN、P/R/F1、坐标 | 与冻结基线一致 |
| G6 数据 | 导入、质量、映射、版本 Diff | 无损、错误可定位 |
| G7 历史/报告 | 持久化、删除保护、ZIP | SHA/内容校验通过 |
| G8 Adapter | 本地模型/远端 API | 真实端到端；缺条件标 BLOCKED |
| G9 UI | 页面、主题、键盘、尺寸 | 截图和测试齐全 |
| G10 安全 | 密钥扫描、外发确认、日志脱敏 | 无秘密泄露 |
| G11 真人试用 | 两名非开发者 | 关联产品跟踪 Issue 的真实证据 |

报告必须给出每项 PASS / FAIL / BLOCKED 和证据链接。禁止只写“全部测试通过”。

## 7. 评测基线保护

- 分类指标定义、macro/micro/weighted 口径、分母必须保持；
- Span 字符级 TP/FP/FN、Unicode codepoint 半开区间 `[start,end)` 必须保持；
- unknown/null 与明确空数组 [] 必须分开；
- clean false alarm 口径必须保持；
- baseline 四态定义必须保持；
- 如新增指标，必须标注新增字段，不能悄悄替换旧口径；
- 任何指标差异都必须先解释并定位，不得通过修改 fixture 或阈值“修绿”。

## 8. 安全与隐私

- 构建产物和日志扫描 API key、token、密码、私有路径；
- 不打包用户真实数据，除非用户明确选择；
- 依赖清单和可选依赖边界明确；
- 默认离线评测不发网络请求；
- 外部模型请求必须用户显式配置和确认；
- 可选依赖缺失不能破坏核心离线安装；
- 发布说明列出网络访问行为、数据存储位置和已知限制。

## 9. 工件清单

候选交付目录建议包含：

```text
RC7_CANDIDATE/
  dist/
    yuejian_eval-<version>-py3-none-any.whl
    yuejian_eval-<version>.tar.gz
  SHA256SUMS.txt
  BUILD_ENVIRONMENT.md
  BUILD_COMPARE_3X.md
  WINDOWS_INSTALL_REPORT.md
  LINUX_INSTALL_REPORT.md
  FULL_REGRESSION_REPORT.md
  SECURITY_SCAN_REPORT.md
  RELEASE_NOTES.md
  KNOWN_ISSUES.md
  ROLLBACK.md
  SOURCE_COMMIT.txt
```

所有文件必须来自真实构建和测试；路径和文件名以项目实际打包配置为准。

## 10. 回滚策略

- RC6 wheel、SHA、bundle、source zip、tag、canonical commit 不得覆盖或移动。
- RC7 candidate 使用独立版本号和 tag。
- 发现核心指标、安装或数据安全回归时，停止候选发布；保留失败工件与日志。
- 源码回滚到最近 PASS 的 RC7 commit；必要时切回 RC6 canonical commit。
- 版本文档和下载入口不得继续指向失败候选。
- 提供可复制执行的回滚命令，并在干净环境验证回滚后版本和 SHA。

## 11. 发布授权边界

本 Issue 只完成 candidate 构建和验收：
- 未经用户明确授权，不上传 PyPI；
- 不创建正式公开 GitHub Release；
- 不覆盖 RC6 下载链接；
- 不删除失败候选的审计记录；
- 未通过的门禁保持 BLOCKED / FAIL。

## 12. 完成定义

同一 commit 的三次构建内容可解释；Windows/Linux 干净安装完成；CLI、SDK、Studio 和核心评测回归通过；安全扫描、SHA256、Release Notes、Known Issues、Rollback 完整；每个门禁均有真实证据。只有满足上述条件，才可称为 RC7 Release Candidate PASS。
