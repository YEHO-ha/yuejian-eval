# 粤鉴 AI 评测工作台 用户操作手册（USER_GUIDE_CN）

- 产品：`yuejian-eval` / 粤鉴 AI Studio
- 版本：0.6.0rc1（产品源码 `eeb9f9b`；R2.1 审计）
- 适用：Windows / Linux，本机离线使用
- 状态：内部试用可用；公开发布仍为 CONDITIONAL PASS

---

## 1. 安装

### 1.1 Windows

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install yuejian_eval-0.6.0rc1-py3-none-any.whl --no-deps
```

### 1.2 Linux

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install yuejian_eval-0.6.0rc1-py3-none-any.whl --no-deps
```

> 无网络环境使用 `--no-index --no-deps`，wheel 本身没有第三方依赖。真实本地模型需要另装 torch/transformers。

### 1.3 验证

```bash
yuejian --version
yuejian --list-tools
```

---

## 2. 启动 Studio

```bash
python -m yuejian_tools.studio_server --port 8820
```

浏览器打开 `http://127.0.0.1:8820`。默认只监听本机，不联网。

数据目录可用环境变量指定：

```powershell
$env:YJ_STUDIO_HOME = "D:\yuejian_data"
```

真实本地模型需要：

```powershell
$env:YJ_MODEL_PYTHON = "C:\Python312\python.exe"   # 有 torch 的解释器
$env:YJ_LOCAL_MODEL_DIR = "D:\models\your-model"  # 可选默认模型目录
```

---

## 3. 六分钟跑通一条评测

1. 打开 **工作台**。
2. 在“样本”区粘贴/导入 `samples.jsonl`；在“预测”区粘贴/选择 `preds.jsonl`。
3. 点 **预览与字段识别**，核对自动映射（id / claim / gold / pred）。
4. 点 **校验**，有错误会逐行提示。
5. 点 **运行**，查看 coverage、macro-F1、per-class、错误表。
6. 在 **历史** 中点“导出 ZIP”得到完整实验包。

### 样本格式（分类）

```json
{"id":"s1","question":"问题","answer":"答案","group_id":"g1","lang":"zh","evidence":[{"id":"E1","text":"证据"}],"gold":"supports"}
```

### 预测格式（分类）

```json
{"id":"s1","status":"completed","relation":"supports","evidence_ids":["E1"],"spans":[]}
```

`gold` / `relation` 取值：`supports`、`refutes`、`insufficient`。

### Span 格式

```json
{"id":"s1","question":"问题","answer":"答案","gold_spans":[[0,2],[5,7]]}
{"id":"s1","status":"completed","spans":[{"start":0,"end":2}]}
```

Span 使用 **Unicode 码点半开区间** `[start,end)`。

---

## 4. 页面说明

### 首页
产品定位、快速入口、离线说明。

### 工作台
导入 → 映射 → 校验 → 评测 → 错误分析 → 对比 → 导出。

### 数据集
- 保存的数据集列表，支持搜索、任务筛选、分页。
- “预览”查看样本；“复制版本”创建新版本。
- 版本 Diff：按稳定 id 对齐，显示 added/deleted/modified/unchanged 和字段级变化。
- 支持 `id`、`sample_id`、`qid`、`uid` 等稳定 ID 字段。

### 历史
- 搜索 id/数据集/任务；按任务、数据集、状态、日期筛选。
- 查看详情、复制配置、重跑、导出 ZIP、删除、批量删除。
- 每页 15 条。

### 推理
- 选择 Adapter（baseline / 本地 HF / OpenAI-compatible）。
- 配置真实模型目录或端点；缺依赖/缺权重会显示 BLOCKED，不会假跑。
- 运行显示进度、可取消；完成后“进入评测”。

### 设置与帮助
- 查看版本、schema、数据目录、监听地址、离线状态、ML Python、模型目录。
- 复制诊断信息给支持人员。
- 快捷键：`Alt+1…6` 切页、`Ctrl/Cmd+K` 搜索、`Ctrl/Cmd+Enter` 运行、`Esc` 关闭弹窗。

---

## 5. Adapter 状态说明

| Adapter | 用途 | 需要什么 |
|---|---|---|
| `baseline-heuristic` | 流程演示/对比基线 | 无需模型；`is_model=false` |
| `local-hf-span` | 真实本地 Span 推理 | torch/transformers + 本地模型目录 |
| `local-hf` | 本地三分类 | 真实三分类 checkpoint（当前 BLOCKED） |
| `openai-compatible` | 远端兼容 API | endpoint + key（当前 BLOCKED） |

**重要：** `baseline-heuristic` 不是模型，不能当模型精度证据；缺模型/缺凭据时系统会明确标记 BLOCKED，不允许随机模型或 mock 冒充。

---

## 6. CLI 常用命令

```bash
# 评测外部文件
yuejian samples.jsonl --predictions preds.jsonl --report report.json --report-format json

# 与 baseline 对比
yuejian samples.jsonl --predictions preds.jsonl --baseline baseline.jsonl --report cmp.json --report-format json

# 生成 HTML 报告
yuejian samples.jsonl --predictions preds.jsonl --html report.html

# 工具清单
yuejian --list-tools
```

---

## 7. Python SDK

```python
import yuejian_eval as yj

samples = yj.load("samples.jsonl")
preds = yj.load("preds.jsonl", samples)
result = yj.evaluate(samples, preds)
print(result["total"], result["coverage"], result["macro_f1"])

html = yj.render(result, samples, preds, include_text=True)
open("report.html", "w", encoding="utf-8").write(html)
```

- `calibration(predictions, samples)` 需要预测里带 `scores`；没有 scores 时返回 `None`（设计行为）。
- `compare(old, new)` 原地补 changes/outcome，返回 None。

---

## 8. 实验 ZIP 内容

- `manifest.json`：实验 id、任务、数据集、版本/时间等
- `metrics.json`：指标
- `report.md`：Markdown 报告
- `per_sample.csv`：逐样本结果
- `errors.csv`：错误样本
- `run.log`：结构化摘要（已脱敏）
- `SHA256SUMS.txt`：逐文件 SHA256
- 可选 `preds.jsonl`

校验：

```bash
sha256sum -c SHA256SUMS.txt
```

---

## 9. 常见问题

| 现象 | 处理 |
|---|---|
| `local-hf` 显示 BLOCKED | 没有可用 checkpoint；配置真实模型目录，不使用随机模型 |
| `local-hf-span` 报依赖缺失 | 设置 `YJ_MODEL_PYTHON` 指向有 torch/transformers 的 Python |
| OpenAI 显示 BLOCKED | 配置 endpoint 与 key 环境变量；dry-run 不出预测是正常的 |
| macro-F1 为 null | 类别缺失导致未定义；看 accuracy/micro-F1，或补齐三类样本 |
| Diff 报 missing id | 样本缺稳定 id；加 `id/sample_id/qid/uid` |
| CSV 嵌套字段异常 | evidence 等字段用 JSON 字符串列，或改用 JSONL |
| 导出的 ZIP 没有 preds | 导出时勾选 `include_preds` |
| 端口占用 | 换 `--port 8821` |

---

## 10. 数据安全与边界

- Studio 默认绑定 `127.0.0.1`，无公网监听。
- ZIP 打包前脱敏敏感键/值。
- 原始数据集受 SHA256 保护，Diff/导出不修改原文件。
- RC6 稳定工件只读；不要覆盖已验收工件。
- 当前版本不宣称模型/粤语达标，也不宣称正式 PASS；公开发布需解除外部阻塞。

---

## 11. 版本与支持

```bash
yuejian --version
python -m yuejian_eval --list-tools
```

设置页可复制诊断信息。提交问题时请附：
- 版本号；
- 操作系统；
- 复现步骤；
- `ZIP` 的 `SHA256SUMS.txt`；
- 脱敏后的错误信息。

---

## 12. 交付清单

- `yuejian_eval-0.6.0rc1-py3-none-any.whl`
- `USER_GUIDE_CN.md`（本手册）
- 12 份审计/验收/安装/回归/问题/回滚文档
- `RELEASE_SHA256.txt`
- 真实运行截图 `docs/screenshots/final_*.png`
