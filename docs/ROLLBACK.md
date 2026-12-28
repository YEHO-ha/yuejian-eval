# 回滚方案（ROLLBACK）

- 当前产品源码构建：`eeb9f9b`（R2.1 审计；最终 wheel `bf54350f...`）
- 上一候选：`5cb5e07`（tag `rc7-candidate`）
- RC6 稳定基线：`de4086e15d293110aa6e3c2801c0a1f23bb73194`（tag `rc6-canonical`）
- RC6 工件目录：`_mvp_rc6/`（只读，不得覆盖）

## 一、回滚原则

1. RC6 永远只读；禁止覆盖已验收稳定工件。
2. 每次整改单独提交；每阶段记录修改前后 SHA。
3. 回归失败立即停止集成，不修改指标口径过关。
4. 新构建放独立目录，不覆盖旧轮次。
5. 回滚以 **commit + 工件目录 + 数据目录** 三者一起回退，避免代码与产物版本错配。

## 二、代码回滚

### 回到上一候选 `5cb5e07`

```powershell
cd C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\yuejian-eval
git status --short                     # 先确认工作区，必要时另存
git switch work/rc7-product-ux          # 若在 detached 状态
git checkout 5cb5e07 -- .
# 或整体：
git reset --hard 5cb5e07
```

> 回滚前先 `git tag` 记录当前 `28ef78d`，避免丢失审计版。

### 回到 RC6 稳定基线

```powershell
git checkout de4086e15d293110aa6e3c2801c0a1f23bb73194
```

RC6 的工件在 `_mvp_rc6/`，**不要**用 rc7 构建覆盖它。

## 三、工件回滚

| 工件 | 目录 | 处理 |
|---|---|---|
| RC6 稳定包 | `_mvp_rc6/` | 只读；永不覆盖 |
| 上一候选 RC7 | `_mvp_outside/rc7_release/` | 保留；不要删除 |
| 本轮质量审计 | `_mvp_outside/rc7_release_final/` | 新目录；可单独删除 |

Windows 安装回退：

```powershell
Remove-Item -Recurse -Force <旧venv>
python -m venv <新venv>
<新venv>\Scripts\pip install <上一版whl> --no-deps --no-index
```

Linux 回退同理，使用新 venv + 上一版 whl；不要原地覆盖正在运行的 site-packages。

## 四、数据回滚

Studio 数据目录由 `YJ_STUDIO_HOME` 指定，默认在用户目录下的 `.yuejian_studio`（以实际 `/api/settings` 为准）。

- 回滚前复制整个数据目录为快照：
  ```powershell
  Copy-Item -Recurse -Force <data_root> "<data_root>_backup_20261228"
  ```
- 回滚时恢复快照，再启动旧代码。
- 数据集原始文件受 SHA256 保护；Diff/导出不会改写原文件。
- 运行历史索引为本地 JSON；回滚时可整体替换，不要手改单条记录。

## 五、数据库/模型文件

- 本产品不含数据库；无 DB migration 回滚问题。
- 模型权重不进包；模型目录独立。回滚 Adapter 时同时记录模型路径与权重 SHA。
- 禁止把临时模型/随机初始化权重放进正式目录。

## 六、发布回滚检查单

- [ ] 记录当前 commit SHA、tag、wheel SHA
- [ ] 备份数据目录
- [ ] 在独立目录安装上一版 wheel 验证 CLI/SDK/Studio
- [ ] 确认 RC6 `_mvp_rc6/` 未被修改
- [ ] 确认旧 tag 未移动
- [ ] 更新 HANDOFF/RECEIPTS 记录回滚原因与目标版本

## 七、本次回滚点

| 阶段 | 提交 | 说明 |
|---|---|---|
| RC7 候选 | `5cb5e07` | 功能候选，tag `rc7-candidate` |
| 质量审计修复 | `28ef78d` | 数据完整性/设置页/分页/CLI，1165 tests OK |
| 最终文档 | 文档提交 | 仅 docs，不改变 wheel 内容 |

如果质量审计版出现问题，回到 `5cb5e07` 的候选包；RC6 永远作为最稳妥的最后回退。
