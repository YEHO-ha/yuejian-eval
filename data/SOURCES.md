# 数据来源与复用边界

项目涉及的主要外部资源按原发布方入口索引。仓库不镜像这些数据，也不替上游授予许可。请核对上游版本、用途、署名和再分发条款。

| 资源 | 可用于研究的问题 | 注意事项 |
|---|---|---|
| [CCPC](https://huggingface.co/datasets/raptorkwok/cantonese-chinese-parallel-corpus) | 中粤等义表达 | 句对本身不提供事实标签 |
| [CFEVER](https://ikmlab.github.io/CFEVER/) | 中文声明与证据关系 | 关系标签不等于字符定位标签 |
| [FAVA](https://fine-grained-hallucination.github.io/) | 长文细粒度错误 | 翻译后必须重建字符位置 |
| [RAGTruth](https://github.com/ParticleMedia/RAGTruth) | 检索增强回答的错误片段 | 分别核对代码和数据条款 |
| [HC3 中文](https://huggingface.co/datasets/Hello-SimpleAI/HC3-Chinese) | 人工和模型文本来源研究 | 来源不能用作真假标签 |
| [OurAirports](https://ourairports.com/data/) | 结构化场所信息 | 记录下载日期，避免用今天的数据核对历史版本 |

## 本地整理建议

从原发布方下载获准使用的版本，记录版本、原始分区、来源 ID 与校验值。按原事件或文档归组，翻译和改写沿用同一组。先保留原文再映射证据引用，缺失的字符区间保留未知。不要把关系数据中未提供区间的样本直接标成正常。将合规样本转换为[约定格式](../docs/FORMAT.md)，在本地检查分区重叠和切片。

本页是来源索引，不能精确复建历史混合训练集。未核实再分发权的混合语料和派生版本不随示例发布。
