# 真实用户流程 E2E｜真实模型前向 + Win/Linux 隔离安装（2026-12-27）

> 用户 P0：从用户输入一路到结果，**真实模型前向**（不得用缓存概率冒充实时 E2E），装好就能跑；≥20 条合规混合案例；验证 Windows 与 Linux 隔离安装；交付 wheel、sdist、SHA256、安装日志、测试记录。
> 本轮**只复用既有工具**（`local_backend.LocalRelationAdapter` + `service_pipeline`），**不新增 CLI 工具**（尊重 0.5.88 工具规模冻结）。

## 1. 构建产物 + SHA256
| 文件 | 字节 | SHA256 |
|---|---|---|
| yuejian_eval-0.5.88-py3-none-any.whl | 882953 | `8f89cfadb61beb841d5f1b76329eb33797432b6aa38b1409cf7afad9fe948c4e` |
| yuejian_eval-0.5.88.tar.gz (sdist) | 836286 | `cf64d34263997fbb6033f7e4d4e92ca0566a175edd6ae880fea33c68856c058d` |
- 构建：`pip wheel . --no-deps --no-build-isolation`（wheel）；`setuptools.build_meta.build_sdist`（sdist，因仓内 `build/` 目录遮蔽 `python -m build`）。
- `SHA256SUMS.txt` 随附。

## 2. Windows 隔离安装 + 测试记录
- `pip install --no-deps --target _instE2E <wheel>` → rc 0。
- `verify_install.py`（PYTHONPATH=_instE2E）→ **exit 0，12 步全 ok**：build/install/import_from_site/demo(self-contained HTML)/check_examples/external_cli(36)/backend_cli(36, coverage 1.0)/preflight/repro_audit/shortcut_auto/error_decomp/ab_seeds。日志见 `verify_install_windows.log`。

## 3. Linux 隔离安装 + 真实前向 E2E（服务器，cuda）
- 服务器 `pip install --no-deps --target soft_inst <wheel>` → INSTALL_EXIT=0（`install.log`）。
- 真实前向：`LocalRelationAdapter("/data/audio/yehaochuan/v84work/g25_joint_s17")`，加载**真实权重**，**device=cuda**：
  - **20 条混合案例**（`zh` CFEVER 自然测试 10 + `yue` D40K 10；gold supports 10 / refutes 10）。
  - 总耗时 17.32s，**均值 0.808 s/例**；每例 raw logits 各异（拼接 SHA256 `6bd917db…`）→ **实时前向，非缓存**。
  - 预测分布 supports 12 / insufficient 2 / refutes 6；argmax 准确 14/20（见下方边界）。
- 下游 `yuejian_tools.service_pipeline --probs probs.jsonl --html report.html --out report.json` → PIPE_EXIT=0，产出离线 `report.json` + `report.html`（工作台/复核路由）。
- 产物：`e2e_receipt.json`、`probs.jsonl`、`report.json`、`report.html`、`e2e.log`、`pipe.log`、`install.log`。

## 4. 覆盖的阶段 vs 未覆盖（诚实边界）
- **本轮覆盖**：真实模型前向 → 三态关系（supports/refutes/insufficient）→ **unknown 路由**（insufficient/低置信）→ 离线导出（report.html/json 含复核策略）。
- **未覆盖（下一增量）**：①claim 抽取（当前 claim/answer 直接输入）②证据检索（当前 evidence 直接随案例给出）③字符高亮（需 span 定位模型，`LocalRelationAdapter.capabilities().localization=False`）④多模型对比（当前单模型）。这些需要 span 后端与检索组件接线，另立。
- **不得作能力声明**：acc=0.7 仅为「管线跑通」示意——`zh` 为 CFEVER 二元真自然（sup/ref 映射三态），`yue` 为 D40K 构造记录（`natural_gold=False`），**非自然粤语金标、不构成粤语达标或超越原生模型的证据**。软件包**不含内置模型**，真实后端需 `ml = torch>=2.1 + transformers>=4.40`。

## 5. 复现命令
```
pip install --no-deps --target INST dist_e2e/yuejian_eval-0.5.88-py3-none-any.whl
PYTHONPATH=INST:<libs> python3 e2e_real_forward.py        # 产 SOFT_E2E/probs.jsonl + e2e_receipt.json
PYTHONPATH=INST python3 -m yuejian_tools.service_pipeline --probs probs.jsonl --html report.html --out report.json
```
