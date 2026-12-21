# YueJian Eval Mini v0.1

[Download JSONL](https://raw.githubusercontent.com/YEHO-ha/yuejian-eval/main/data/examples.jsonl) · [字段与指标](../docs/FORMAT.md) · [上游数据](SOURCES.md)

36 synthetic examples for testing evidence changes and Unicode offsets. **CC BY 4.0 applies to examples.jsonl and the two derived demo prediction files.**

本次为仓库新编的 AI 辅助合成样例。4 个虚构场景 × 3 种语言 × 3 种证据关系。中文、粤语、英文各 12 条。每个场景固定问题和回答，只更换证据。每种语言含支持、反驳、证据不足各 4 条。最后一组用 📚 检查 UTF-16 与码点坐标差异。

以 g01-yue 为例，回答说三点开始。公告写三点时支持，写五点时反驳，公告只提供地点时证据不足。反驳样本标出回答中需要替换的部分。

## 使用限制

这是公开的开发夹具，无独立测试分区，未经独立人工金标验收。样本 ID、固定顺序和词面差异会泄露类别。推理仅传 question、answer 和 evidence。不要用于训练后报告泛化成绩，也不能代替自然粤语测试。历史训练集、真实用户记录和模型权重均未收录。

## 署名

YueJian Eval Mini v0.1，YEHO-ha / YueJian Eval，https://github.com/YEHO-ha/yuejian-eval/tree/main/data ，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。再分发时保留署名、来源和许可链接，注明改动。详见 [LICENSE](LICENSE.md)。
demo-a.jsonl 和 demo-b.jsonl 是根据 examples.jsonl 生成的模拟预测，沿用相同署名和 CC BY 4.0 许可。
