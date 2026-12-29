# P5 冻结引擎恢复前审计与恢复记录（2026-12-29）

## 1. 备份与回滚点

- 工作树备份分支：`backup/agent-0.3.0-postfreeze-engine-1b8bc30`
  （指向恢复前 `feature/evaluation-agent-0.3.0` 的 `1b8bc30`）。
- P5 初始候选：`AGENT_CANDIDATE_0.2.0rc1.zip`
  SHA256 `7092c08ec43bcb87c88d7c3bc0c60596b7c4a4a18c330254a87dcccdd875e086`。
- 正式冻结记录：`FREEZE_RECORD_0.6.0rc1.json`
  - tag `rc7-quality-audit-r2.1.1`
  - commit `2e0bc08827903f5be99518102d1e760217a7127a`
  - wheel `yuejian_eval-0.6.0rc1-py3-none-any.whl`
  - wheel SHA256 `bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee`
  - source zip SHA256 `41b7c307f758849f77e2191668d8bfef5022041edb3fc0e1941b12aa101f174c`

## 2. 三文件逐项审计

### 正式 RC7-R2.1.1 wheel（权威基线）

| 文件 | 大小 | CRLF | SHA256 |
|---|---:|---:|---|
| `yuejian_eval.py` | 48010 | 0 | `175c88a9d9526aa8e7544735692742bba2d6e3c378c639fa357fd49825780f09` |
| `backends.py` | 12619 | 0 | `9608ff67a4e1f3c928e1a1779a40523e31382d4acdf56436e3d263b523988b6c` |
| `span_backend.py` | 19348 | 0 | `70ddf7877b8a679b79001f05b432520d6af9eec68bcd3841b3929aa41285b28c` |

正式 source zip 解包后三文件为 CRLF；按 LF 规范化后，SHA256 与上表**逐字节一致**。
恢复前工作树（`backup/...-1b8bc30`）三文件 SHA 也与上表完全一致，即工作树引擎本身已是官方
RC7-R2.1.1 wheel 内容。

### 0.2 候选 zip 内的旧引擎（不用于恢复）

| 文件 | 大小 | CRLF | 版本/逻辑 | SHA256 |
|---|---:|---:|---|---|
| `yuejian_eval.py` | 48750 | 891 | `0.5.98`；`list_tools` 为 direct import | `61d46b9d1979f371c9ea3ff12163a7b3480c98f9d2105d83c8697887d4c61671` |
| `backends.py` | 12867 | 248 | 逻辑行相同 | `ca270e3ec592efb579366bfc074027bf904efa054073ea1a3bbfb6c4d9d75796` |
| `span_backend.py` | 19743 | 397 | `0.5.98` | `24371897ff9634e634e782d6ed35950f19980b64a54f4930587ee780d7b024e5` |

与正式 wheel 的差异：

- `yuejian_eval.py`：版本 `0.6.0rc1` → `0.5.98`；`list_tools` 的 try/except fallback
  被改成直接 `import yuejian_tools`；其余逻辑无差异。
- `backends.py`：无逻辑差异，仅 CRLF/字节大小差异。
- `span_backend.py`：版本 `0.6.0rc1` → `0.5.98`；其余逻辑无差异。

结论：0.2 候选 zip 内三个文件是 **0.5.98 旧引擎**，不是正式 RC7-R2.1.1 wheel；
不能作为本次冻结恢复源。若曾用该候选做 smoke，只能说明候选自身可运行，不能说明与正式
wheel 逐字节一致。

## 3. `agent/frozen.py` 的基线勘误

恢复前 `agent/frozen.py` 的 `FROZEN_ENGINE_SHA` 恰好等于上面 0.2 候选旧引擎的 61d/ca27/2437
值，与正式 wheel 的 175c/9608/70dd 不一致。这是**预期 SHA 映射本身滞后**，不是引擎文件
需要回退。为避免“改预期 SHA 绕过检查”的误解，记录：
- 本次没有把任何当前工作树哈希临时填入期望值来绕过检查；
- 三个期望值直接取自正式 wheel 内文件并已与 source zip 规范化结果交叉验证；
- 只修正了 `agent/frozen.py` 的基线映射，没有修改任何评测指标、样本分母、标签映射、
  字符坐标定义或引擎逻辑。

## 4. 恢复结果

最终工作树三文件为正式 wheel 的 175c/9608/70dd（与恢复前相同），`agent/frozen.py`
更新为同三项官方 wheel SHA；`agent.executor.assert_frozen_engine()` 实测通过。
`AGENT_CANDIDATE_0.2.0rc1.zip` 仍原样保留，但其旧引擎记录为 P0 候选包限制。

## 5. 回滚命令

```powershell
# 回到 P5 恢复前工作树（保留所有 0.3 代码）
git checkout backup/agent-0.3.0-postfreeze-engine-1b8bc30

# 只回退本次 frozen.py 基线勘误（若需）
git checkout 1b8bc30 -- agent/frozen.py

# 正式 RC7-R2.1.1 wheel（权威基线）
# yuejian_eval-0.6.0rc1-py3-none-any.whl
# SHA256 bf54350f13a98451e906dbb2c4b9201afdf08ebf14659c6e27a07cfe96685dee
```
