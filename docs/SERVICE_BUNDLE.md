# 评审包一条命令（service_pipeline --bundle）

以前出一次"可交给评审的目录"要跑三步再手写索引。现在一条命令：

```bash
python tools/service_pipeline.py --probs examples/stress_tasks/probs600.jsonl \
  --meta examples/stress_tasks/task_pairs_600.jsonl \
  --pilot pilot/ --audit audit.json --xling "yue360=examples/canto_legal/canto_test360_probs.jsonl" \
  --conf 0.90 --margin 0.50 --bundle review_out/
```

产出（全部离线、无外链、无脚本）：

| 文件 | 内容 |
|---|---|
| `index.html` | 关键数字 + 三页链接 + 复现命令（**两套口径并列**，不许只挑好看的） |
| `review_pack.html/.json` | 已测数字 + 不得宣称清单 + 已证伪机制（`tools/review_pack.py`） |
| `scenario_sheet.html/.json` | 各场景准确率 / 可靠度曲线 / 混淆 / 人工队列（`tools/scenario_sheet.py`） |
| `pipeline.json` | 服务流水线原始报告（coverage-accuracy 明细） |

## 为什么要"两套口径并列"
同一个概率文件有两种正确说法：

| 口径 | 覆盖 | 准确率 | 含义 |
|---|---|---|---|
| `service_pipeline`（置信充分即归档，含弃权行） | 35.00% | .9333 | 系统报告口径 |
| `scenario_sheet`（**弃权不进归档**） | 27.33% | .9451 | 更保守的交接口径 |

索引页把两行都印出来，并注明"不可混用"。**只报 35% 会显得比实际更自动；只报 27.33% 又瞒掉了系统口径。**

## 实测（600 对，g25/s17）
`n=600、模型 .8050、自动归档 210 条 35.00% @ .9333（人工 390）｜排除弃权 164 条 27.33% @ .9451｜ECE .0259｜未达成清单 6 项｜已证伪 9 条`

## 纪律
- 索引页必须同时出现两套覆盖率，smoke 第 51 门锁死这一点。
- `--bundle` 只接受 `--probs`；无概率文件直接报错，不生成空包。
- 包内不得出现外部链接或脚本（现场断网演示）。
