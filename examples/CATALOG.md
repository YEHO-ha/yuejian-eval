# 示例目录 / 能力矩阵（YUEJIAN Eval examples）

> **口径**：下表把软件每条能力对应到**可运行、有独立校验**的示例。"证据"列是**示例自校验通过**（可运行+断言成立），**不代表模型能力或真实数据结论**；示例数据多为合成/受控，粤语为受控合成、非自然（粤语三态正式合格=0）。
> **一键跑通全部**：`python examples/workbench_all/run_all.py` → `index.html`；`python examples/workbench_all/check_all.py`（golden 漂移守卫）。

## 一键工作台 / 版本回归 / 可视化
| 能力 | 示例 | 运行 | 证据（本次实跑） |
|---|---|---|---|
| 一键总览 + 防腐烂回归 + 离线可视化 | `workbench_all` | `python examples/workbench_all/run_all.py` | 自动发现并跑通 **6/6 示例 PASS**；离线 `index.html`；`check_all.py` + golden 集匹配 |

## 数据审计
| 能力 | 示例 | 运行 | 证据 |
|---|---|---|---|
| 重复id/近重/缺失/不均衡 + 冲突短名单 + 跨集泄漏 → HTML 审计报告 | `data_audit_workbench` | `python examples/data_audit_workbench/_run.py` 再 `_check_audit.py` | **植入 7 类缺陷全部 7/7 检出** |

## 模型适配（多后端 / 多模型 / API）
| 能力 | 示例 | 运行 | 证据 |
|---|---|---|---|
| mock / command / openai-loopback 三后端统一 schema | `backend_swap` | `python examples/backend_swap/_run.py` 再 `_check_s3.py` | 3 后端 `schema_uniform=true`，CHECK_PASS |
| OpenAI 兼容 API 后端 mock 端到端 | `api_backend_mock` | `python examples/api_backend_mock/_run_mock_e2e.py` | 端到端日志 |

## 统一评测 / 分层 / 对比 / 报告
| 能力 | 示例 | 运行 | 证据 |
|---|---|---|---|
| 审计+分层评测+双模型对比+HTML 端到端用户流 | `user_flow_mixed_20` | `python examples/user_flow_mixed_20/_run_flow.py` 再 `_check.py` | `summary ok`，报告无外链 |

## claim 抽取 / 多 claim / 检索
| 能力 | 示例 | 运行 | 证据 |
|---|---|---|---|
| 单 claim 抽取 + 精确字符偏移 | `claim_extract_demo` | `python examples/claim_extract_demo/_run.py` 再 `_check_claim.py` | 6/6 偏移精确 |
| 一段→多 claim（带偏移）+ 逐 claim trigram 检索 top-k | `multi_claim_retrieval_demo` | `python examples/multi_claim_retrieval_demo/_run.py` 再 `_check_multi.py` | 3段全多claim、9/9 偏移、9/9 检索命中 |

## 英文案例审计 / 证据压力（参考）
| 能力 | 示例 | 运行 | 证据 |
|---|---|---|---|
| 英文案例集审计+报告 | `eng_cases_30` | `python examples/eng_cases_30/_run.py` 再 `_check_s4.py` | CHECK_PASS |

## 研究插件接入（粤鉴AI 科研产物 → 软件）
| 能力 | 目录 | 说明 |
|---|---|---|
| R-Drop A/B 研究产物接入对比 | `research_rdrop_intake` | `_run_rdrop_intake.py` + 研究 probs |
| 受控粤语选择流水线 | `canto_selection_controlled` | `_run_canto_sel.py`（受控合成，非自然） |
| 校准/服务配置工件 | `calib_service_demo` | recipe/SERVICE_CARD/service_config |
| 纯数据/参考工件（无 run+check） | `num_slot` / `stress_tasks` / `span_*` / `v6_canto` / `v7_pairwise` 等 | 供工具读取的样例数据，不纳入一键总览 |

## 已知边界（诚实）
- 示例的 `_check*` 只保证**自身断言成立**（可运行/口径正确），**不证明模型精度或真实数据分布**。
- 部分目录仅含样例数据（无 `_run*`+`_check*`），不在 `workbench_all` 发现范围。
- 粤语相关示例均为**受控合成**，不得据此宣称自然粤语能力。
