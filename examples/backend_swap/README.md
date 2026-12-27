# S3 验收 · 同一 schema 多后端可插拔｜Pluggable Backends over One Schema (project + generic)

> ⚠️ **口径**：本示例**全部为演示，非真实模型**——`mock`（确定性）、`command`（`_demo_model.py` 关键词启发式脚本）、`openai`（回环罐装 mock）**都不是真实模型**，输出**不代表任何模型能力**。仅证明**适配器接口可插拔 + 统一 schema + 核心流程不改**。粤语部分为受控合成，**非自然粤语**，粤语三态正式合格=0。

## 目的（对应 Issue#3 S3 验收）
用 `backends.build_backend(cfg)` 这一套**配置驱动**入口，让**同一份 rows schema** 经三类后端（**项目模式** `command` 本地程序 / **通用模式** `openai` 兼容 API / `mock`）跑通，再喂给**同一** normalize + `report_html` 流程。**只改 `cfg['kind']`，核心数据与报告代码完全不变**。

## 运行 / Run
```bash
python examples/backend_swap/_run.py        # 生成 rows.jsonl / results.json / report.html
python examples/backend_swap/_check_s3.py   # 独立校验，PASS 退出码 0
```
仅标准库 + 仓库源码（回环 mock 绑 127.0.0.1，无外网；无真实模型权重）。

## 本次实跑（`_check_s3.py` PASS）
- **3 后端 × 8 行 = 24 结果，全部 `completed`**。
- **`schema_uniform=true`**：24 条结果键集**完全相同** `{id,backend,lang,status,relation,evidence_ids,spans,reason}`——**换后端不改统一 schema**（=S3"适配器可替换不改核心"的机器可证形态）。
- `mock` 的 r7 带 `spans` 且 `answer[start:end]==text` 校验通过（1 个有效 span 回原文）。

## 后端可追溯（S3"能力/许可/版本可追溯"）
| kind | 角色 | 实现（演示） | 许可 | capabilities(示例) |
|---|---|---|---|---|
| `command` | **项目模式**：本地模型/任意程序走 command 契约 | `_demo_model.py`（关键词启发式，非真模型） | self-authored-demo | relation=True, localization=False, source=command |
| `openai` | **通用模式**：任意 OpenAI 兼容 API（此处回环罐装） | loopback mock（非真模型） | n/a-demo | relation=True, localization=True, source=openai-compatible |
| `mock` | 测试/演示 | MockAdapter（确定性） | n/a-demo | relation=True, localization=True, source=mock |

报告 `report.html` 同时展示 rows、claim、各后端 relation/evidence_ids/span、失败 reason、workbench 版本与后端能力/版本/许可，**无 `<script>`、无外链网络资源**。

## 覆盖 / 未覆盖（诚实）
- **已覆盖**：同一 schema 经**项目模式+通用模式**跑通；**适配器可换、核心 schema/报告流程不变**（schema_uniform 机器可证）；能力/许可/版本可追溯；不新增重复 CLI/依赖（复用 `backends.build_backend`，仅标准库）。
- **未覆盖**：**真实模型权重**与**授权的第二个真实模型**——按 S3.5「没有授权第二真实模型就不为泛化演示伪造外部模型结果」，此处不造假；`local_tristate` 真实本地 HF 推理需权重/GPU（离线不具备）。真实 HTTP 深度 E2E 另见 `examples/api_backend_mock/`。

## 文件
`_run.py`（三后端跑流程+报告）、`_check_s3.py`（独立校验）、`_demo_model.py`（command 契约演示程序）、`rows.jsonl`、`results.json`、`report.html`。
