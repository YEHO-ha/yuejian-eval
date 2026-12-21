# report_research — 科研结果离线报告示例

`report.json` 汇总真实 GPU 受控实验（v4 / q15 / g09 粤单语 / g10 中粤混合）的主结果与边界，`report.html` 由 `tools/report_html.py` 渲染为单文件离线可视化（内联 SVG + 表格）。

数字来源（研究仓 `EVID_SENS_20261220/service_integration/`，均受控非自然、机器弱标）：
- `V7_ZH_TRANSFER_20261222`（粤单语→中文坍缩 .2391）
- `V7_ZHCANTO_MIXED_TRAIN_20261222` / `V7_ZHCANTO_MULTISEED_20261222`（中粤混合 g10 多 seed）
- v4 / q15 对照见 `V7_HARD_LEGAL_INSUFF`、`PAPER_RESULTS`

## 复现

```bash
python tools/report_html.py examples/report_research/report.json --out examples/report_research/report.html
```

> 仅用于方法与工程对比，不得据此自动判定真实事实真伪或内容来源；不称超越原生大模型/粤语达标。
