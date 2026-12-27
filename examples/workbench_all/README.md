# 一键工作台总览｜Workbench All (meta-runner)

> ⚠️ **口径**：本工作台**自动发现并逐个跑通 examples/ 下的示例**，产出离线总览报告；"PASS" 表示**该示例自带的独立校验通过**（示例可运行、断言成立），**不代表任何模型能力或真实数据结论**——各示例数据均为合成/受控。粤语为受控合成、非自然；粤语三态正式合格=0。

## 目的（对应 Issue#3 软件"统一工作台 / 版本回归 / 可视化"）
给参赛/展示/回归一个**一键入口**：扫描 `examples/*/`（含 `_run*.py` + `_check*.py` 的示例），逐个执行「run → check」，汇总成 `index.json` + `index.html`（每示例 PASS/FAIL、run_rc、check_rc、耗时、check 尾部输出）。**防示例腐烂**：任一示例失效则总览 FAIL、退出码非 0。

## 运行 / Run
```bash
python examples/workbench_all/run_all.py     # 跑全部示例 run→check，写 index.json + index.html，全 PASS 退出码 0
python examples/workbench_all/check_all.py   # 独立校验 index.json 全 PASS + index.html 干净
```
仅标准库 + 仓库源码。runner 会自动把 `REPO` 与一个临时 `yuejian_tools`（→`tools` 目录联接）注入子进程 `PYTHONPATH`，使依赖 `import yuejian_eval`/`import yuejian_tools` 的示例也能跑通。

## 本次实跑（`check_all.py` PASS：6/6）
| 示例 | 内容 | 状态 |
|---|---|---|
| backend_swap | S3 多后端（mock/command/openai-loopback） | PASS |
| claim_extract_demo | S4.1 单 claim 抽取 + 偏移 | PASS |
| data_audit_workbench | S2 数据审计（植入缺陷 7/7 检出） | PASS |
| eng_cases_30 | S4 英文案例集审计+报告 | PASS |
| multi_claim_retrieval_demo | S4.2 多 claim + 检索 | PASS |
| user_flow_mixed_20 | 端到端用户流（审计+分层+对比+报告） | PASS |

判定：`run_rc==0 and check_rc==0 and 无 Traceback/CHECK_FAIL`。总览：示例 6、PASS 6、FAIL 0、`all_pass=True`。

## 覆盖 / 未覆盖（诚实）
- **已覆盖**：示例自动发现、「run→check」编排、逐示例真实退出码、离线 HTML 总览、防腐烂回归入口。
- **未覆盖**：非"run+check"结构的纯数据/参考示例（如 num_slot、stress_*）不纳入（只含数据文件、无 `_check*.py`）；示例内部断言质量依赖各示例本身。

## 文件
`run_all.py`（发现+编排+报告）、`check_all.py`（总览校验）、`index.json`、`index.html`。

## 数值防漂移（golden_metrics）
check_metrics.py + golden_metrics.json：不重跑示例，直接读取各示例**产出工件**（audit.json / runs.json / claims.jsonl / results.json / report.json），重算关键数字并与快照**精确比对**（5 示例 / 27 项）。数字漂移即 CHECK_FAIL。负测试已验证（改一个数→立即报错），仅校验可复现数值、不含时间戳。运行：python examples/workbench_all/check_metrics.py。
