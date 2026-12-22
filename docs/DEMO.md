# YueJian Eval — Demo（10 分钟跑通，全离线、无 ML 依赖）

> 所有命令在仓库根目录执行；Python 3.9+ 标准库即可。`python` 指你的解释器。

## 0. 一键自检（20 道门）
```bash
python tools/smoke_ci.py        # -> ALL SMOKE CHECKS PASSED
python -m unittest discover -p "test_*.py"   # -> Ran 146 tests OK
```

## 1. 数据审计（上传前体检）
```bash
python tools/audit_data.py --data examples/samples.jsonl --out audit.json
```
> 命名区分：`audit_data.py` 查**数据本身**（缺字段/重复/标签分布/格式）；`audit_plan.py` 查**模型结果**（自动归档子集要抽检多少条、零错误时的错误率上界）。

## 2. 统一评测 / 压力报告（真实预测）
```bash
python tools/stress_report.py examples/stress_balanced_real/pairs.jsonl --min-macro 0.8
python tools/version_regression.py --base examples/version_regression/base.jsonl \
       --new examples/version_regression/new.jsonl --tol 0.005
```

## 3. 场景路由（证据长度 / 语言 / 二分类先验）
```bash
python tools/quality_route.py --samples examples/quality_route_demo/samples.jsonl \
       --pred short=examples/quality_route_demo/pred_short.jsonl \
       --pred long=examples/quality_route_demo/pred_long.jsonl --threshold 100
python tools/compose.py --samples examples/compose_demo/samples.jsonl \
       --pred zh=examples/compose_demo/pred_zh.jsonl --pred yue=examples/compose_demo/pred_yue.jsonl \
       --lang-map zh=zh,yue=yue --out examples/compose_demo/composed.jsonl
python tools/prior_adjust.py --probs examples/prior_demo/probs.jsonl --insuff-prior 0.1
```

## 4. 人机协同（不确定优先复核 + 高置信自动归档）
```bash
python tools/human_loop.py --probs examples/human_loop_demo/probs.jsonl --out hl.json
python tools/annotate_kit.py auto_archive --probs examples/human_loop_demo/probs.jsonl \
       --conf 0.9 --margin 0.5 --out split.json
python tools/audit_plan.py --auto-n 989 --err-rate 0.0819 --target 0.95 --audited 36
```

## 4b. 一条命令跑完整 SOP
```bash
python tools/service_pipeline.py --probs examples/human_loop_demo/probs.jsonl --out pipeline.json
# -> 自动归档/人工划分 + 抽检计划 + 直接采信/抽检/整批重审 的期望准确率
python tools/service_pipeline.py --probs examples/human_loop_demo/probs.jsonl \
       --plan --target 0.9 --budget 0.3 --out plan.json
# -> recommended: 满足 target 且在 budget 内的最省人力方案（不可达则 null）
```

## 4c. 多场景一键跑 + 离线报告（场景配置）
```bash
# service_configs.json: {"scenarios": {"A": {"probs": "a.jsonl", "mode": "argmax", "conf": 0.9, "margin": 0.5}}}
python tools/service_pipeline.py --config examples/service_configs_demo.json \
       --sweep --out run.json --html run.html --out-dir scenarios/
# -> 每个场景一份 JSON（scenarios/A.json）+ 合并 JSON（run.json）+ 单文件离线 HTML（run.html）
# -> --sweep 附带 90/95/97/98% 覆盖率前沿，用于给每个场景单独定阈值
python tools/compare_models.py --model g22=a.jsonl --model g25=b.jsonl --mode argmax
# -> 并排比较（acc / macro-F1 / 各类召回 / 自动归档），用于场景选型
```

用真实场景参数（中文三态原始概率、中文二分类、粤语 legal 校准）：
```bash
python tools/service_pipeline.py --config examples/service_configs_v9.json \
       --sweep --out v9.json --html v9.html
# 粤语 legal 场景带 "temp": 0.7 —— 该模型系统性过度保守（最高置信仅 .93），
# 锐化后 conf≥.95 的自动归档覆盖从 0% 升到 ~73%@99.5%（argmax 不变，纯校准）。
# 中文三态/T=1.0 已校准，不要加温度；中文三态用 conf≥.90 & margin≥.50。
```

## 4d. 一条命令跑「五 + 一」场景（可直接运行、含审计队列）
```bash
# 仓库自带可运行配置：A 三态 / B 二分类 / C 粤语温度校准 / E 审计队列（含 data 路径）
python tools/service_config.py examples/service_configs_v9_demo.json --check-paths
python tools/service_pipeline.py --config examples/service_configs_v9_demo.json \
       --out run.json --html run.html
# -> 合并 JSON 里 E 场景多出 conflict_queue：queue_n / queue_rate / queue_err_rate / err_recall_in_queue
# -> HTML 里 E 场景的表会多三行：审计队列量/占比、队列内错误率、队列错误召回
```
`E` 场景的定位必须说清楚：它是**人工优先复核队列（初筛）**，不是自动纠错。
正确口径（2026-12-22 修正分母 bug 后）：dev2 上该队列占 13.95% 样本、队列内错误率 .2775，但**真实错误召回只有 22.4%±0.9%**；
纯置信 < .90 队列召回 89.7%（体积 51.7%）。⇒ 规则队列是**省人力的取舍**（体积 ÷3.7，召回 ÷4），
若目标是「抓出大多数错误」应直接用置信门。官方 test 1266 上队列仅 1.68%、真实召回 3.6%。

## 5. 标注工具链（试点 → κ）
```bash
python tools/annotate_kit.py sample --data examples/samples.jsonl --n 20 --seed 17 --out pilot.jsonl
python tools/annotate_kit.py check --file pilot.jsonl
python tools/annotate_kit.py kappa --a A.jsonl --b B.jsonl
```

## 6. 离线报告（HTML，可视化）
```bash
python tools/report_html.py ...   # 生成单文件 HTML 报告
```

## 能力矩阵（哪些已验证、哪些是构造、哪些未达标）
| 能力 | 状态 | 依据 |
|---|---|---|
| 二分类证据核验（supports/refutes） | ✅ 真实自然数据 | 官方 test **.8881±.0039**（g17 3seed，二分类解码） |
| 中文三态（含 insufficient）| ⚠️ 仅构造/半自然 | dev2 **.8274±.0057**（g25 3seed），**非自然金标** |
| 部分证据/截断证据 | ✅ 构造集稳定 | .9746±.0131（g17 3seed） |
| 粤语 legal-insufficient | ⚠️ 受控子集（gold 全 insuff） | T=.7 + conf≥.95 → 归档 72.87%@**99.47%**，**非三态能力** |
| 自动归档 + 人工复核 | ✅ 真实+构造均验证 | 3seed 归档准确率 A .9632 / A2 .9354 / B .9196 / C .9947，全 ≥.90 |
| 审计队列（初筛） | ✅ 工具+实测（口径已修正） | dev2 13.95% 样本/错误率 .2775，**真实错误召回 22.4%±0.9%**（纯置信门 89.7%@51.7%）；官方 test 1.68%/3.6% → 只做初筛、按体积取舍 |
| 版本回归 / 压力报告 / 审计 / 报告 | ✅ 工具+单测 | smoke 20 门 + 239 单测 |
| 自然粤语三态 | ❌ 未达标 | 粤语三态正式合格 = 0 |

> 口径铁律：不称超越原生大模型、不称粤语达标、不把构造/半自然分数当自然金标。详见 `docs/CASE_STUDIES.md`。
