# Model Adapter 最终报告（MODEL_ADAPTER_FINAL_REPORT）

- 版本：0.6.0rc1（产品源码 `eeb9f9b`；R2.1 审计）
- 契约：`rc7.adapter.v1`
- 标签：`supports / refutes / insufficient`
- 任务：`classification / span`
- 行状态：`completed / failed / abstained / skipped`
- 批状态：`success / partial / failed / cancelled`

## 一、Adapter 清单

| Adapter | 类型 | 真实模型 | 状态 | 说明 |
|---|---|---|---|---|
| `baseline-heuristic` | 规则 | `is_model=false` | 可用 | 确定性基线，仅用于流程/对比，不当模型质量证据 |
| `local-hf` | 本地 HuggingFace 分类 | 是 | **BLOCKED** | 无可用三分类 checkpoint；不随机生成 |
| `local-hf-span` | 本地 HuggingFace Token 分类 | 是 | **PASS** | EuroBert 210M，真实 30/30 completed |
| `openai-compatible` | HTTP 兼容端点 | 是 | **BLOCKED** | 无 endpoint/key；dry-run 不产出预测，出网有守卫 |

## 二、真实本地 Span 端到端

- 模型：EuroBert 210M（本地权重）
- 权重 SHA256：`cdf71e61576b35fec035483173bf01a06106b9844e26136c7b38ea56de006d18`
- 输入：30 条 Span 样本
- 结果：**30/30 completed**，无失败行
- 耗时：约 5.53s（本机 CPU 验证）
- 预测文件：`wheel_span_preds2.jsonl`（安装后 wheel 执行）
- 质量（**如实披露，不是营销指标**）：
  - char precision 0.1500
  - char recall 0.3288
  - char F1 0.2060
- 说明：**“链路真实可用” ≠ “模型质量达标”**。弱 F1 已记录为已知问题，不用于宣称 Text 模型能力。

## 三、本地三分类（BLOCKED）

- `status --adapter local-hf` 返回 `is_model=true`，但模型目录无可用分类 checkpoint。
- 不生成随机权重/不返回 mock 预测。
- 需外部提供真实 checkpoint 后才能验证；本轮不伪造通过。
- 历史研究中的 `g25` 等结果属于研究资产，不等于本产品当前可交付模型。

## 四、OpenAI-compatible（BLOCKED）

- `status` 检查 endpoint/key；缺任一即 BLOCKED。
- `--dry-run` 仅验证请求构造与出口守卫，**不产出预测**。
- 未验证真实远端推理，不能宣称接口通过；待用户提供端点与本地环境变量后再做真实 E2E。

## 五、批处理与可靠性

| 能力 | 验证 |
|---|---|
| 保序 | 反序输入输出仍按输入 id 顺序 |
| 缺 id | `missing_sample_id` 明确错误 |
| 重复 id | `duplicate_sample_id` |
| 任务不匹配 | `task_mismatch` |
| 部分失败 | 成功行保留、失败行单列；批状态 `partial` |
| 取消 | 状态 `cancelled`，已生成结果可审计 |
| 权重 SHA | `weights_sha256` 对权重文件计算 |
| 产物 | `preds.jsonl` / `failed.jsonl` / `meta.json` |
| 自动评测 | Studio `inference_load` 直接递给工作台，覆盖=1.0 |

适配器单测：13 项全部通过（`test_model_adapter.py`）。Studio 推理作业测试：4 项通过（`test_studio_inference.py`）。

## 六、结论

- Adapter 协议与批处理闭环：**PASS**。
- 真实本地 Span：**PASS（链路）/ 质量弱（F1 0.2060，已知问题）**。
- 本地三分类、OpenAI 真实推理：**BLOCKED**，原因是外部资产/凭据缺失，不是代码 mock。
- 不允许将 `baseline-heuristic` 描述为模型能力或 G6 证据。
