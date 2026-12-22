# 配对显著性检验（paired_test）：两个准确率并排，可能只是噪声

## 为什么需要
"中文 .8050、粤语 .6806"这种**两列数字**最容易骗人：两组样本不同、难度不同，差多少都说不清。
W27 就是这么报的，于是"跨语言差 12.4pp"被抬高了——实际同一批 360 条、同一模型、同一证据、只换声称语言时，
差距只有 **3.9pp**。配对设计把"题目难度"从比较中剔掉，这是统一评测该有的仪器。

## 输出
- `acc`：两侧准确率与配对差；
- `mcnemar`：**不一致对**（b = A对B错，c = B对A错）的精确二项检验（双侧），适用于配对二分类结果；
- `bootstrap`：按**同一批题目**重采样两侧，得到准确率差的 95% CI；
- `prediction_shifts`：某一侧把预测从哪个标签改到哪个标签，用于**定位**差距（而不是只数差距）；
- `both_right` / `both_wrong`：共同对/共同错，看难度重叠。

## 用法
```bash
python tools/paired_test.py --a examples/canto_legal/canto_test360_zh_probs.jsonl \
  --b examples/canto_legal/canto_test360_probs.jsonl --name-a zh --name-b yue --boot 5000
```

## 实测（360 条同题，g18 三态）
| 项 | 值 |
|---|---|
| 中文声称 | **.7194** |
| 粤语声称 | **.6806** |
| 配对差 | **+3.89pp**，bootstrap 95% CI [0.83, 7.22]pp |
| McNemar | b=25 / c=11，**p=.0288** |
| 共同对 / 共同错 | 234 / 90（不一致 36） |
| 预测位移 | refutes→insuff **11**、refutes→supports **9**、supports→refutes 8、insuff→refutes 7 |

**读法**：译写税约 4pp，且伤害集中在 **refutes 判定**（被削弱成 insufficient 或翻成 supports）。

## 纪律
- 配对必须真的同题（按 `id` 对齐），共享 id 为空时直接报错，不给"两条不相干的准确率"编故事。
- McNemar 用精确二项，不用近似卡方（不一致对少时近似会失真）。
- 结论只能用于**同一模型同一批题**；换模型/换题必须重跑，不得把 CI 搬来搬去。
