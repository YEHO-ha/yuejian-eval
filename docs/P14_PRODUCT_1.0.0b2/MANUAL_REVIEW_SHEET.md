# P14 人工复核工作表

状态：`BLOCKED_NO_REAL_PARTICIPANT`。本表只列机器发现，全部保持 `open`；没有真人复核，不把任何一行当作已确认。

| review_id | 问题 | row_ids | 建议动作 | 状态 |
|---|---|---|---|---|
| `bfe8ff10072cff9cbd94` | `DUPLICATE_ID` | 1, 1 | 合并或重新分配 id 后人工复核 | open |
| `d894a7db0bc8d06950e2` | `DUPLICATE_CONTENT` | 1, 1 | 确认是否保留重复内容并人工复核 | open |
| `30bcf944326465a665d3` | `NEAR_DUPLICATE` | 1, 1 | 人工查看近似文本，确认是否重复或同源 | open |
| `f3d801bf65796ca68c1f` | `NEAR_DUPLICATE` | 5, 6 | 人工查看近似文本，确认是否重复或同源 | open |
| `b87d26e5dbcdbb6ba9c7` | `MISSING_FIELD` | 2 | 补齐字段或从评测集排除 | open |
| `c5567315ff67165a7b7d` | `LABEL_CONFLICT` | 3, 4 | 人工确认 gold 标签，保留原始记录 | open |
| `c867ba693015adff61c5` | `CONFLICT_SIGNAL` | 2 | 抽查 claim/evidence 是否自相矛盾 | open |
| `2054bb1f1c08c74092a5` | `CONFLICT_SIGNAL` | 3 | 抽查 claim/evidence 是否自相矛盾 | open |
| `eb3c94d8ce4c6a6ae730` | `CONFLICT_SIGNAL` | 4 | 抽查 claim/evidence 是否自相矛盾 | open |
| `7c16634e6074978a7f5d` | `CONFLICT_SIGNAL` | 6 | 抽查 claim/evidence 是否自相矛盾 | open |
| `11d45e20ea51bcb83e8b` | `CONFLICT_SIGNAL` | 11 | 抽查 claim/evidence 是否自相矛盾 | open |

## 结论

- 复核决定数：0；真人参与：0。
- 公开或对外验收前必须由真实人员逐条确认。
