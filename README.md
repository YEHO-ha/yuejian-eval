# YueJian Eval · 粤鉴 AI

Evaluate evidence-grounded answers in English, Chinese and Cantonese. The project aims to show **which words may contradict the evidence**, how often correct answers are flagged, and which examples could not be evaluated.

粤鉴 AI 面向知识库问答开发者。我们希望让开发者能从一条可疑回答追溯到原始证据，检查模型标出的字符，并看清误报、漏报和未完成的样本。

**Project status · 预览阶段**  
This repository currently contains the project brief and proposed interfaces. There is no installable release yet. 当前尚无可安装版本。以下示例用于讨论接口，未运行模型。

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
