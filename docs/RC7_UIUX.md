# RC7 UI/UX 收尾（Issue #3）

## 1. 全页面一致性
统一使用同一套 CSS 变量（`--bg/--card/--fg/--mut/--line/--acc`）与组件：`.card`、`.taskgrid`、`.kpi`、`.badge`、`.table`、`.bar`。
页面：首页 `home`、工作台 `work`、数据集 `data`、运行历史 `hist`、模型推理 `infer`。
- 深浅双主题：右上角「🌓 主题」即时切换并写入 `localStorage`；也可 URL `?theme=light|dark` 强制。
- 统一按钮层级：主操作（实心）/次操作（ghost）/危险（红）；不再混用。
- 空状态、错误态、加载态均有明确文案，不用空白页。

## 2. 可访问性与视口
- `:focus-visible` 3px 高对比焦点环覆盖 button/input/select/textarea/a。
- 关键表单控件有 `label for` 或 `aria-label`（主题按钮、Diff 选择、历史勾选）。
- 实测无横向溢出（`document.documentElement.scrollWidth == window.innerWidth`）：

| 视口 | home | work | data | hist | infer |
|---|---|---|---|---|---|
| 1366×768（内容宽 1340） | 1340 | 1340 | 1340 | 1340 | 1340 |
| 1920×1080（内容宽 1894） | 1894 | 1894 | 1894 | 1894 | 1894 |

截图（真实 Edge 视口，浅/深 × 两尺寸 × 5 页，共 20 张）：`docs/screenshots/` 中 `ui1366_*` / `ui1920_*`。

## 3. 数据集 Diff
`POST /api/dataset_diff {a,b}` → 按稳定 `sample_id`（`id/sample_id/qid/uid`）对齐：
- `added` / `deleted` / `modified[].fields[{field,kind,old,new}]` / `unchanged`
- 字段缺失与空字符串区分（`kind: added|removed|changed|span_changed`）
- Span 字段（`gold_spans/spans/pred_spans`）规范化后比较起止位置集合，返回增删改
- 重复 id / 空 id / 无 id 字段 → 明确错误，不静默配对
- 返回两侧 `version` 与 `sha256`，浏览器有汇总卡 + 逐条字段变化表

## 4. 历史批量操作
- 列表每行复选框 + 全选；「删除选中」调用 `history_delete {ids:[…]}`，一次事务删多条。
- **只删运行记录，不删数据集、不删原始上传**；UI 有二次确认并显示选中数量。
- 单条仍保留详情/复制配置/重跑/删除。

## 5. 实验报告包（ZIP）
`POST /api/run_zip {id, include_preds?}` → base64 ZIP，内容：
`manifest.json`（run_id/软件版本/完整 run 记录）、`metrics.json`、`report.md`、`per_sample.csv`、`errors.csv`、`run.log`、`SHA256SUMS.txt`；`include_preds=true` 且数据集有预测时附 `preds.jsonl`。
- `SHA256SUMS.txt` 对包内每个文件逐一 SHA256，可离线校验。
- 详情基于数据集重算（不是缓存），数据集已删除时给出明确缺省并在 errors 记录。
- 测试解压后逐文件重算 SHA 全部一致。

## 6. 测试
- `test_studio_uiux.py`：Diff 正确/错误、ZIP 结构+逐文件 SHA+per_sample 行数、批量删除保留数据集、UI 标记。
- 全量回归：见 `docs/RC7_ROUND2_TEST_REPORT.md`。
