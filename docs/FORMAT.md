# 输入与评测约定 · Draft v0.1

每行一个 UTF-8 JSON 对象。id 全文件唯一。group_id 标识同一情景的改写，语言和关系变体需一起划分。lang 取 zh、yue 或 en。question 是问题，answer 是原始回答，evidence 是带唯一 id 和 text 的证据列表。预测时先移除 reference，禁止将答案标签作为模型输入。

## 三类参考判断

| reference.relation | 含义 | evidence_ids | spans |
|---|---|---|---|
| supports | 材料支持回答 | 支持它的记录 | 空列表 |
| refutes | 材料明确反驳回答 | 反驳它的记录 | 回答中可定位的冲突片段 |
| insufficient | 现有材料无法判断 | 空列表 | 空列表 |

区间采用 Unicode 码点，起点包含、终点不含。必须满足 `answer[start:end] == text`，坐标相对原始回答。不要先繁简转换、删除空格或转换为 UTF-16 偏移。比如“下午五点开始”的“五点”是 [2,4)。

## 如何读结果

运行状态单列 completed、abstained 和 failed。证据不足属于完成判断，模型弃判和执行失败各自保留原因。缺少参考时只展示输出差异。

- 完成率按完成判断数除以所有输入数。单列失败数、弃判数和未返回的 ID。
- 三态 Macro-F1 对各类 F1 等权平均，同时列出各类数量与覆盖率。缺类时标明不可比。
- 字符 F1 在有定位参考的完成项上按样本 ID 和位置统计交集，重叠位置只计一次。正常误报率按完成的支持样本中被错误高亮的条数占比计算，同时报告未完成的支持样本。
- 版本对比按 ID 对齐，单列输入变动、修复、新增错误和缺失记录。仅当样本和配置可比时解释差异。

## v0.1 预测文件

每行用 id 关联同一个样本文件。completed 的 relation、evidence_ids、spans 与参考格式一致，允许关系与定位器预测不一致。failed 和 abstained 需要非空 reason。遗漏的 ID 自动记为 missing。重复或未知 ID 会终止读取。示例见 [模拟预测](../data/demo-b.jsonl)。

字符 F1 仅统计参考为 supports 或 refutes 的完成项。引用按 ID 集合比对，位置按码点集合比对。不可计算的指标为 null。比较结果的 changes 记录状态、类别与三类正确性变化，不检查两个独立数据文件是否一致。仅对同一输入运行的预测做比较。
