# api_backend 真实 HTTP 往返 E2E（本地 OpenAI 兼容 mock）

证明 `tools/api_backend.py`——"把任意 OpenAI 兼容模型接进工作台"——能走**真实 HTTP 往返**（不只是 `--dry-run`）。所有请求只发往 **127.0.0.1** 的本地 mock，**无外部数据外发**；mock 的判定规则是平凡占位，**不是模型**，只用于验证传输/解析/失败处理。

## 覆盖
| 行 | 场景 | 期望 | 实测 |
|---|---|---|---|
| a | 证据支持 | supports | supports ✓ |
| b | 证据含 "not …" | refutes | refutes ✓ |
| c | 服务端持续 500 | 重试后 error（**失败不算结果**） | `http_500` ✓ |
| d | 模型输出无标签词 | `unparsable_label` error（不静默判 insufficient） | `unparsable_label` ✓ |
| e | 空证据 | insufficient | insufficient ✓ |

`SUMMARY {"n":5,"ok":3,"error":2,"error_rate":0.4,"labels":{"supports":1,"refutes":1,"insufficient":1},"errors":{"http_500":1,"unparsable_label":1}}`

## 关键设计被验证
1. **失败即失败**：500 重试耗尽 → `error`；无标签 → `error`；绝不把坏调用当预测（防指标虚高）。
2. **dry-run 免费**：先渲染请求、零网络（`dry_run rows=5 (no network touched)`）。
3. **密钥不入配置**：配置只写 `api_key_env`（此例 `MOCK_API_KEY=dummy-not-a-real-secret`）。
4. **egress 闸**：真实网络需 `G_REMOTE=1`；本例仅指向 localhost mock。

## 复现
```bash
# 需先装 yuejian-eval wheel；本目录内：
python _run_mock_e2e.py   # 起本地 mock + 真实 HTTP 调用，写 preds.jsonl 与 run_api_e2e.log
# 或纯 CLI：先另起 mock_server，再
#   python -m yuejian_tools.api_backend --config cfg.json --rows rows.jsonl --out preds.jsonl
```
`run_api_e2e.log` 为隔离安装（Py3.12, yuejian_eval 0.5.90）实测日志。

> 诚实边界：这是**传输/集成**演示（mock 服务），不涉及任何真实模型能力，也不代表证据核验质量。
