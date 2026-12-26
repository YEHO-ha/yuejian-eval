# Real end-to-end run（安装 wheel + 真实权重 + 真实数据）

本文记录**从 PyPI 式安装的 wheel**（而不是源码树）跑真实模型、真实数据的一次端到端，命令、输出与口径都照抄。
目的：把"源码树里能跑"和"用户装完能跑"分开验证——0.5.25 正是被这一步抓出打包缺陷的（见 §1）。

## 0. 环境与版本
- wheel：`yuejian_eval-0.5.26-py3-none-any.whl`，**749270 B**，`sha256 66816bc9f748551d135146e03a1b9ca6daddd461db81f97b6951d4907c7ab53b`
  （注意：wheel 内含构建时间戳，**同一源码两次构建 sha 不同**；比对时以文件体积 + `RECORD`/模块清单为准，不要以 sha 相等当唯一判据。）
- 安装方式：`python3 -m pip install --no-index --no-deps --target <dir> <wheel>`（离线、不拉依赖；torch/transformers 由运行环境提供，属 `[ml]` 可选依赖）。
- 机器：Linux 服务器，A10 GPU（CUDA），`torch`/`transformers` 来自项目运行库；**Python 3.10**。
- 模型：`g05_canto_model_v4` 微调的三态关系模型 `g25_joint_s17`（DebertaV2，位置序 `[supports, refutes, insufficient]`）。
- 数据：
  - `examples/v6_canto/samples.jsonl` —— 123 条**真实粤语法律域**样本，带 `reference`（supports 47 / refutes 48 / insufficient 28）。
  - `nat_tristate_dev2` 2800 条半自然三态样本（supports 800 / refutes 600 / insufficient 1400）。

## 1. 这次跑出来的真问题（0.5.25 → 0.5.26）
装完 0.5.25 立刻跑 `--model-dir` 就崩：

```
ModuleNotFoundError: No module named 'labels'
  File ".../yuejian_tools/real_backend_check.py", line 147, in main
    from labels import resolve_order
```

原因：`labels.py` 是根级模块，但 `pyproject.toml` 的 `[tool.setuptools] py-modules` 里**漏了它**。
源码树里跑不出来——仓库根在 `sys.path` 上；只有**装成 wheel** 才暴露。这正是"真实端到端"不可替代的价值。

修法与防回归：
1. `py-modules` 补 `"labels"`；
2. 新增打包守卫测试 `test_root_modules_imported_by_tools_are_packaged`：扫描 `tools/*.py` 的顶层 import，
   凡是命中根级模块的文件，必须在 `py-modules` 里声明，否则测试直接失败（不再等用户装上才炸）。

## 2. 运行命令（原样）
```bash
PKG=/tmp/yj_soft/wheelpkg26
python3 -m pip install --no-index --no-deps --target $PKG yuejian_eval-0.5.26-py3-none-any.whl
export PYTHONPATH=$PKG:/data/audio/yehaochuan/v84libs51:/data/audio/yehaochuan/v84libs
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python TOKENIZERS_PARALLELISM=false
export CUDA_VISIBLE_DEVICES=3

python3 -c "import yuejian_eval as y; print(y.__version__)"          # -> 0.5.26

# A) 走完整工具链：真实权重 → infer → 统一评测 → 独立重算校验 → 离线 HTML 报告
python3 -m yuejian_tools.real_backend_check \
    --samples v6_samples.jsonl \
    --model-dir /data/audio/yehaochuan/v84work/g25_joint_s17 \
    --device cuda --max-length 384 --out-dir /tmp/yj_soft/e2e_v6
```

## 3. 结果 A：123 条真实粤语样本（工具链自带独立重算）
```json
{
  "samples": "v6_samples.jsonl",
  "n": 123,
  "completed": 123,
  "coverage": 1.0,
  "software_macro_f1": 0.7615504535147393,
  "independent_macro_f1": 0.76155,
  "independent_accuracy": 0.7642,
  "per_class_match": true,
  "match": true
}
```
读法：`software_macro_f1` 是工作台自己算的，`independent_macro_f1` 是脚本**另写一遍**从 predictions 重算的；
两者逐类一致（`per_class_match: true`）⇒ **软件指标本身被独立复现**，不是"脚本跑完就完事"。
产物：`preds.jsonl` / `report.json` / `report.html`（单文件离线可读）。

## 4. 结果 B：2800 条 dev2，跨口径一致性
工作台样例 schema 要求 `reference.spans` 在 `refutes` 时非空，而 dev2 **没有金标 span**（凭空造 span 就是造假），
所以这里刻意**不带 reference**：用工作台自己的 `infer` 出预测，再拿数据集 `gold` 列独立比对。

```bash
python3 mk_samples2.py     # dev2 -> 无 reference 的 samples（answer=claim, evidence 单条）
python3 dev2_e2e.py        # 安装后的 wheel + 真实权重，maxlen 384
# {"n": 2800, "completed": 2800, "accuracy": 0.8371, "macro_f1": 0.8079,
#  "gold": {"supports": 800, "refutes": 600, "insufficient": 1400},
#  "pred": {"supports": 578, "refutes": 649, "insufficient": 1573},
#  "hit":  {"supports": 515, "refutes": 480, "insufficient": 1349}}
```
与科研侧同一模型、同一编码（premise=证据、hypothesis=claim、maxlen 384）的 `eval_mil.py` 结果 **.8364** 相比，
差 **0.0007**（.8371 vs .8364），属分词/填充细节差异 ⇒ **科研评测脚本与出货轮子的口径一致**，两条线互证。

## 5. 边界（不要读成"全面达标"）
- 三态关系准确率 .76–.84 是**合成/半自然**数据上的数字，**不能**称为"超过原生大模型"或"粤语达标"；
  `examples/v6_canto` 只有 123 条，单条差 = 0.81pp，不做显著性检验不下结论。
- 位置序标签（`[supports, refutes, insufficient]`）是硬约束：`config.id2label` 在 g05v4 上是**陈旧的**，
  必须显式传 `--label-order supports,refutes,insufficient`（工具默认即是）。
- 包内**不含模型权重**，也不发起任何网络请求；本文的权重路径只是本机服务器上的实验产物。

## 6. 复现要点
1. 装 wheel（离线即可，核心零依赖；跑模型需 `pip install "yuejian-eval[ml]"` 或自备 torch/transformers）；
2. 有真实三态模型 → 用 §2 的命令；没模型 → `--stub` 可验证管道（数字无意义，只验流程）；
3. 报告的 `match: true` 才是"软件指标可信"的信号；只看到 `report.html` 生成**不算**通过。

## 7. 0.5.27 复跑（BOM 修复后，逐位不变）
`yuejian_eval-0.5.27-py3-none-any.whl`（750311 B）离线装到同一台服务器后重跑 §2 的命令 A：
`total 123 / completed 123 / coverage 1.0 / macro_f1 0.7615504535147393 / normal_fpr 0.0 / match true`
——与 0.5.26 **逐位相同**，符合预期：0.5.27 只改文件读取编码（`utf-8-sig`），不动任何指标口径。
若这类纯健壮性版本导致指标变化，反而是 bug 信号。

本轮触发点值得记一笔：把真实概率 dump 喂给 `tools/paired_test.py` 时，中文 Windows 导出的 JSONL 带 BOM，
`encoding="utf-8"` 直接抛 `Unexpected UTF-8 BOM`，而文件在编辑器里完全正常。修法与守卫见 `test_bom_inputs.py`。

## 8. 0.5.28：`task_stress run` 配本地三态模型（第一次真正跑通）
0.5.27 及以前，`python -m yuejian_tools.task_stress run PAIRS --backend cfg --out preds`
在 `kind: local_tristate` 下直接 `TypeError: predict() missing 1 required positional argument: 'hypothesis'`
——文档写了这条路，装完轮子却跑不起来（源码树里若用 `local_backend` 的同名类会侥幸通过，所以单测没抓到）。
0.5.28 改成统一入口（有 `verdict` 用 `verdict`，否则 `predict`），并加回归测试。

实测（服务器，真实权重，GPU，max_length 384，600 对真实文本三形态）：

| 模型 | 总体 acc | macro-F1 | qa_short | summary_para | table_kv |
|---|---|---|---|---|---|
| g25（1500 步） | .8050 | .8016 | .805 | .790 | .820 |
| g25s4500 | .8167 | .8142 | .810 | .805 | .835 |

配对复算：+1.17pp，McNemar p=.427，CI [-3.67,+1.33]pp；`power.py --n 600 --pi-d .095` 给的 MDE 是 3.75pp
⇒ **本集不足以判定**，只能算方向一致。这是本轮最重要的一句诚实结论。

## 9. 0.5.29：`gate_fit` 把「闸门」变成可拟合、可复现的工件属性
起因是一次真实更新：把更训练充分的工件（g25s4500）直接捷到「现行闸门」`conf≥.90 & margin≥.50`
下，dev2 自动归档从 48.3% 涨到 67.0%，但**归档里的精度从 .9632 掉到 .9284**——没任何报错，运行点被偷挪了。
所以 0.5.29 把这一步变成工具（stdlib-only）：

```
python tools/gate_fit.py fit probs_s1500.jsonl probs_s4500.jsonl --target-acc .95 --out gate.json
python tools/gate_fit.py check probs.jsonl --conf .95 --margin 0     # 不达标 exit 1
python tools/gate_fit.py compare --a old.jsonl --b new.jsonl --names "g25-1500,g25s4500"
```

真实数据（研究侧同一批 probs，dev2 3 seed 合并 n=8400）：

| 工件 | 拟合闸门 | dev2 覆盖 / 归档精度 | n03_v2b 留出 | 123 真粤留出 |
|---|---|---|---|---|
| g25（1500 步） | `conf≥.86 & margin≥.80` | .543 / .950 | .5544 / .9218 | .5772 / .9014 |
| **g25s4500** | **`conf≥.95 & margin≥.00`** | .521 / **.955** | .5400 / **.9249** | .5610 / **.9275** |

`compare` 在 dev2 上的原始输出：把 g25s4500 直接套 g25-1500 的闸闸门，覆盖 .7008、归档精度 .9237
⇒ `refit required`（warnings: coverage +15.8pp / archived accuracy −2.7pp）。这正是人工审核队列会被偷偷压它的那种失败，
且任何单看「acc」的汇报都发现不了。

注意留出精度都低于 .95（拟合集上才达标）——这是真实的迁移损耗，`check` 会以 `passes_target: false`
如实报出，不会因为「工具跑完了」就显示成功。同时也提醒：闸门只能在标注可观测的地方拟合，
无 gold 的行会被计数并跳过，不会被当成错误。

## 10. 0.5.30：`contamination_audit` — 先自查“答案有没有在训练集里”
这一年里最容易自欺的事，是发布一个“涨了”的数字，而那条评测样本早就在训练文件里。而真实的泄漏几乎
不是逐字拷贝：往往是一页近似重复的文本、一句被复用的证据、或者只是空格不同。所以工具分四层上报，
不把它们揉成一个“干净/脏”结论：

```
python -m yuejian_tools.contamination_audit --train g25_train.jsonl \
    --eval dev2.jsonl --eval real123.jsonl --fail-on exact_claim --out audit.json
```

真实运行（训练集 28,235 行）：

| 集合 | n | 精确 claim | 精确 pair | 精确证据 | 近似重复 | 命中行 |
|---|---:|---:|---:|---:|---|---:|
| dev2 | 2800 | 0 | 0 | 8 | 1 / 28 | **37** (1.32%) |
| n03_v2 | 230 | 0 | 0 | 0 | 0 / 0 | 0 |
| n03_v1 | 180 | 0 | 0 | 0 | 0 / 0 | 0 |
| n03_v2b | 600 | 0 | 0 | 4 | 0 / 0 | 4 (0.67%) |
| **123 真实粤语** | 123 | 0 | 0 | 0 | 0 / 0 | **0** |

删掉命中行重算（3 seed 合并）：所有指标变动 ≤ 0.14pp，1500→4500 仍 +1.50pp p<1e-4、4500→6000 仍 +0.23pp p=.238。
工具同时把“只能做文本级、不能捕‘同页不同句’”写在输出里，不让人误以为它保证了无泄漏。

## 11. 0.5.31：`abstain_audit` — 三类判准的涨幅是不是“学会了弃权”？
三态里多一个 `insufficient` 动作，就多一个坑：macro-F1 可以只因为模型开始弃权而上升，而原来的
supports/refutes 判别力可能在悄悄退化。所以同一批行同时给两个视图：`three_class`
（部署看到的）和 `two_way`（去掉弃权，只在 gold=supports/refutes 的行上把两类概率重新归一化）。

```
python -m yuejian_tools.abstain_audit --probs new.jsonl --baseline old.jsonl \
    --fail-on-two-way-drop 2.0 --out audit.json
```

真实运行（123 条真实粤语，base vs g25s4500，即 L49 的 probs dump）：

| 视图 | base | g25s4500 | 配对 McNemar |
|---|---|---|---|
| three_class macro-F1 | .6437 | **.8107** | b=12 / c=23，**p=.0895** |
| two_way acc（去弃权） | **.8842** | .8316 | b=8 / c=3，**p=.2266** |

结论：增益不是“用两类判别力换三类”（两类下降 -5.26pp 但 p=.2266，不显著），且小集上的
+16.7pp 也不显著（p=.0895）——工具宁愿两边都不显著，也不把小集差异当结论。

## 12. error_anatomy：这次的错，是阈值问题还是模型问题（0.5.32）

### 为什么有这一步
科研侧 L50 抓到的事实：dev2 上 g25s4500 的 `insufficient` **召回 100%（0 漏判）**、precision .865，
而 800 条 gold=`supports` 里有 **148 条被自信地判成 insufficient**（insuff 比次高类的中位概率差 **.632**，
只有 **8%** 落在 0.10 以内）。这类错**调阈值/先验/温度都碰不到**（那些只挪擦边样本），要么改表征、要么白花预算。
所以把这条判断做成工具，别靠人记。

### 真实运行（服务端，装好的 wheel，dev2 2800 条的 L49 probs dump）
```
python -m yuejian_tools.error_anatomy --probs /tmp/yj_soft/l49p_g4500_dev2.jsonl \
    --samples /tmp/yj_soft/dev2_samples.jsonl --out /tmp/yj_soft/anatomy_dev2.json
```
输出（与科研侧独立计算逐位一致；`err` 是该类**全部**错判数，其中被判成 insufficient 的是子集）：

| gold | n | acc | 错判 | 其中判成 insuff | 擦边错(<0.10) | 误差 margin 中位 | 判定 |
|---|---:|---:|---:|---:|---:|---:|---|
| supports | 800 | .6687 | 265 | **148** | 19（7%） | .689 | representation |
| refutes | 600 | .8050 | 117 | 60 | 7（6%） | .612 | representation |
| insufficient | 1400 | .9614 | 54 | —（本就 insuff） | 5（9%） | .577 | representation |
| 合计 | 2800 | — | **436** | — | 31 | — | **自信错 92.9%** |

协变量（`--samples`）：supports 的**判对**证据平均 60.2 字 / Jaccard .2336，**判错** 52.3 字 / .1836
⇒ 错例偏“短且词面更不重叠”，但只有 1% 落到 insuff 的中位重叠（0.000），**不是纯词面捷径**。
反方向有个反差现象值得记：insuff 的 54 条错判里证据平均 **90.7 字**（判对只有 39.2 字）⇒ **长证据更容易被误判成 supports/refutes**。

总判定 `VERDICT: representation`（自信错 92.9%），`--fail-on-confident-share 50` 实测 **exit 1**（闸门有效）。
同一工具跑 123 条真实粤语：supports acc .9149（4 错）、refutes acc .6458（17 错，其中 8 条判成 insuff）、
insufficient acc .9286（2 错），合计 23 错 / 91.3% 自信错 ⇒ 判定同为 `representation`。

### 与 `abstain_audit` 的分工
- `abstain_audit` 回答「涨幅是不是弃权换来的」（同一批行两个视图）。
- `error_anatomy` 回答「这批错该用哪种预算修」（阈值 vs 训练）。两者都不产出 headline 数字。

## 0.5.71 Linux + 真实权重端到端（2026-12-26，r506）

满足"每个版本离线装 wheel + 真实权重跑一条端到端"铁律（Linux 侧）：

- 环境：服务器 Linux，`pip install --target` 装 `yuejian_eval-0.5.71` wheel；torch/transformers 用 v84libs。
- 模型：真实权重 `g05_canto_model_v4`（DebertaV2 三态，positional POS）。
- 样本：`examples/v6_canto/samples.jsonl`（真实粤语，--limit 120）。
- 命令：`python -m yuejian_tools.real_backend_check --samples samples.jsonl --model-dir <g05> --out-dir out --device cuda --max-length 256 --limit 120`
- 结果：n=120 / completed 120 / coverage 1.0；**software_macro_f1=0.6351817 与 independent_macro_f1=0.635182 完全一致（match=true, per_class_match=true）**，independent_accuracy=0.725。exit 0。
- 结论：打包（含 `labels.py` 顶层模块）在 Linux 真实权重下可导入运行，软件自算指标 = 独立重算，端到端通过。

## 0.5.72 Linux + 真实权重端到端（2026-12-26，r516）
- 新增工具 `split_provenance_audit`（第 100 个；评测集来源/域 provenance 审计，补 contamination_audit 明确声明的"同源不同句"盲区）。
- 单元测试 **956 passed**（含 `test_split_provenance_audit.py` 11 项）。
- wheel `yuejian_eval-0.5.72-py3-none-any.whl`（851071 B，sha256 `f05590c1a82bac4f9ca6b756a92ab15134e9a2d00bce41fae8596410878fa51f`）；本地 `pip install --target` 与服务器离线装均通过，`yuejian_eval.__version__ == 0.5.72`。
- **真实数据 E2E**：`python -m yuejian_tools.split_provenance_audit --train n03_tristate_dev.jsonl --eval n05_v2_canto_tristate_dev.jsonl` → 正确判 **in-domain risk**（eval 与 train 的 source_family 同为 CFEVER，`source_in_train=["CFEVER"]`，natural_gold_true_frac .6738，language yue），`--fail-on-source-match` exit 1。
- **真实权重 E2E**（服务器 Linux，inst072 装 wheel）：`real_backend_check --model-dir g05_canto_model_v4 --device cpu` on balanced n=30（每类 10）→ coverage 1.0，`software_macro_f1 1.0 == independent_macro_f1 1.0`，`match=true`（软件自算与独立重算一致，仅验证打包/链路，非能力结论）。
