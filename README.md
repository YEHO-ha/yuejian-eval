# YueJian Eval · 粤鉴评测

[![Tests](https://github.com/YEHO-ha/yuejian-eval/actions/workflows/test.yml/badge.svg)](https://github.com/YEHO-ha/yuejian-eval/actions/workflows/test.yml)
[下载 v0.1.0](https://github.com/YEHO-ha/yuejian-eval/releases/tag/v0.1.0) · [输入格式](docs/FORMAT.md) · [开发计划](docs/ROADMAP.md) · [贡献指南](CONTRIBUTING.md)

**换了检索器，分数没变，原来答对的题还对吗？** YueJian Eval 在本地对齐两次预测，逐条列出修复、退化和未完成的样本。支持中文、粤语和英文示例，按语言分别报告三分类和字符定位指标。

Compare two sets of evidence-grounded predictions on one labeled dataset. Find regressions hidden by an unchanged score. Python 3.10+, standard library only at runtime. No API key, model download or network access needed to score files.

## 试一次 · Quick start

在仓库根目录运行。也可以下载 [Release](https://github.com/YEHO-ha/yuejian-eval/releases/latest) 中的源码压缩包并解压。已有 Python 环境时可直接使用 `python -m yuejian_eval`，安装后也可使用 `yuejian`。

```sh
git clone https://github.com/YEHO-ha/yuejian-eval.git
cd yuejian-eval
python -m pip install .
python tools/demo.py runs
yuejian compare data/examples.jsonl runs/before.jsonl runs/after.jsonl --html runs/report.html
```

Open **runs/report.html** locally. The demo builds two artificial runs from the [36 public fixtures](data/README.md). It deliberately swaps one mistake. These scores measure the fixture behavior only.

| 演示结果 | Before | After |
|---|---|---|
| 答对 / 已完成 | 32 / 33 | 32 / 33 |
| g01-yue-2 · 粤语讲座时间 | supports ✗ | refutes ✓ |
| g01-en-2 · 英语讲座时间 | refutes ✓ | supports ✗ |
| 缺失 / 失败 / 弃判 | 1 / 1 / 1 | 1 / 1 / 1 |

两版各有 31 条共同答对，1 条修复，1 条退化。3 条未完成单独列出。重复演示请换一个新目录，已有报告不会被覆盖。

## 使用自己的预测 · Bring your own predictions

准备一份带参考标注的 JSONL 和按 ID 对应的预测文件。每行一个对象。下面两行分别来自样本文件和预测文件。

```json
{"id":"q1","lang":"zh","question":"几点开始？","answer":"三点","evidence":[{"id":"E1","text":"五点开始"}],"reference":{"relation":"refutes","evidence_ids":["E1"],"spans":[{"start":0,"end":2,"text":"三点"}]}}
```
```json
{"id":"q1","status":"completed","relation":"refutes","spans":[{"start":0,"end":2,"text":"三点"}]}
```

```sh
yuejian audit samples.jsonl
yuejian evaluate samples.jsonl predictions.jsonl
yuejian compare samples.jsonl old.jsonl new.jsonl --html comparison.html
```

```python
from yuejian_eval import evaluate

scores = evaluate("samples.jsonl", "predictions.jsonl")
print(scores["overall"]["coverage"], scores["overall"]["character_f1"])
```

Commands write JSON to stdout. Invalid input exits with status 2. Reports include IDs and language tags. Use pseudonymous IDs before sharing. See [field definitions and denominators](docs/FORMAT.md).

## 使用边界

- v0.1.0 评测已有预测。需要用户提供参考和预测，不调用模型，不自动判断现实世界的真伪。
- 两版必须基于相同输入，工具无法从预测 ID 判断证据是否被替换。完整数据在内存中处理。
- [MIT](LICENSE) 适用于软件。[CC BY 4.0](data/LICENSE.md) 单独适用于示例数据。演示脚本复用示例标签，仅供验证接口。
- 代码与文档使用 AI 辅助开发。欢迎用虚构样例提交 [Issue](https://github.com/YEHO-ha/yuejian-eval/issues) 或查看[安全反馈](SECURITY.md)。

## 验证 · Tests

```sh
python tools/check_examples.py
python -m unittest discover -s tests -v
```
