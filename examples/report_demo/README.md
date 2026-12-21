# report_demo — 离线 HTML 报告示例

`report.json` 是由真实数据生成的报告 spec：
- 均衡证据压力测试（`examples/stress_balanced_real/report_balanced.json`，真实 g05 v4 D40K dev，900 条）
- 版本回归（`examples/regionsel/regression_rule_vs_first.json`，rule vs first）

由 `tools/report_html.py` 渲染为**单文件、无外链、无 JS** 的 `report.html`（内联 SVG 柱状图），可直接离线归档/附论文。

## 复现

```bash
python tools/gen_report_demo.py            # 读示例指标 -> report_demo/report.json
python tools/report_html.py examples/report_demo/report.json --out examples/report_demo/report.html
```

## Spec 结构

```json
{"title":"...","subtitle":"...","blocks":[
  {"type":"text","title":"...","text":"..."},
  {"type":"table","title":"...","columns":["a","b"],"rows":[[1,2]]},
  {"type":"bars","title":"...","data":{"label":0.97},"max":1.0}
]}
```

特点：stdlib only、无 `http(s)://`、无 `<script>`、无 `src=`，可离线打开；HTML 文本经转义，避免注入。
