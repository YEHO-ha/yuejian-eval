# YueJian Eval · 粤鉴 AI

**面向中文、粤语和英文知识库问答的证据评测工具。** YueJian Eval 帮助开发者在更换检索器、提示词或模型后，检查哪些回答开始出错、哪些正确内容被误报，以及哪些请求没有完成。

YueJian Eval is a project for testing evidence-grounded answers in Chinese, Cantonese and English. It aims to help developers trace a flagged phrase back to a source and compare two runs without losing failed or unanswered cases.

## 为什么做这个工具 · Motivation

假设知识库里有两场讲座，海棠场下午三点开始，松林场下午五点开始。系统回答“海棠場嗰場係下午五點開始”。时间确实出现在材料里，却属于另一场讲座。开发者需要知道模型引用了哪条记录，哪几个字和公告冲突，以及更新前后这个问题有没有解决。

我们希望让知识库开发者、模型评测人员和开源贡献者能在本地完成三件事。

| 使用场景 | 要回答的问题 | 计划提供的结果 |
|---|---|---|
| 核对单条回答 | 材料支持、反驳，还是没有提到？ | 并排查看回答、证据引用和疑点位置 |
| 评估一批回答 | 正常回答被误报了多少？失败样本是否漏计？ | 按语言列出覆盖率、误报、漏检、弃判和运行失败 |
| 对比两个版本 | 总分没变，具体哪些样本变好了或变差了？ | 按样本编号列出修复、新增错误和缺失结果 |

项目只评估回答与**给定证据**之间的关系。证据缺失不能直接判为虚假。没有参考标注时，版本比较只能描述预测变化。

**Project status · 预览阶段**  
This repository currently contains documentation, synthetic data and a fixture checker. There is no installable release yet. 当前尚无可安装版本。以下示例用于讨论接口，未运行模型。

## Start here · 从这里开始

**[下载中英粤示例集 · 36 条 JSONL](data/examples.jsonl)** · [数据卡与署名](data/README.md) · [外部数据来源](data/SOURCES.md)

The public fixture contains four fictional scenarios in three languages. Change the evidence while keeping the answer fixed. The fixture is available under CC BY 4.0. The software license is pending.

先看同一回答在三种证据下的变化，再用 Python 3 标准库验证样本。无需下载模型。

```bash
git clone https://github.com/YEHO-ha/yuejian-eval.git
cd yuejian-eval
python tools/check_examples.py
```

这条命令只检查示例结构和坐标，不执行模型推理。

[格式与指标](docs/FORMAT.md) · [开发计划与验收](docs/ROADMAP.md) · [参与贡献](CONTRIBUTING.md) · [安全反馈](SECURITY.md)

## Example · 接口示例

A fictional example with two competing records. The answer uses the time from the wrong record.

```json
{
  "id": "demo-001",
  "question": "海棠場嗰場講座幾點開始？",
  "evidence": [
    {"id": "E1", "text": "海棠場講座下午三點開始。"},
    {"id": "E2", "text": "松林場講座下午五點開始。"}
  ],
  "answer": "海棠場嗰場係下午五點開始。"
}
```

A reviewer should be able to inspect the conflicting phrase `下午五點`, its original character offsets, and the relevant record `E1`. Missing evidence should remain distinguishable from an execution error.

## Planned capabilities · 开发范围

| Area | Expected behavior |
| --- | --- |
| Audit · 数据审计 | Check split overlap, Unicode offsets and span boundaries. |
| Eval · 评测 | Compare predicted and reference spans. Report character precision, recall, F1, average precision where available, false alarms and coverage. |
| Detect · 推理适配 | Connect a replaceable model backend and compare its output against native inference. |
| Review · 结果复核 | Keep evidence references and highlight potential conflicts in a local report. |

## Feedback · 反馈

See [Issues](https://github.com/YEHO-ha/yuejian-eval/issues) for proposed tasks. Please use fictional examples and include expected behavior. Do not post private conversations, credentials, restricted datasets or model weights.

欢迎用自建虚构样例说明期望行为。项目尚未发布经过独立验证的粤语模型，不应据此自动判定事实真伪或内容创作来源。
