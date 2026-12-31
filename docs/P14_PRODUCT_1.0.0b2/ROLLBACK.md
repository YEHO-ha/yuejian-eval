# P14 回滚

## 保留基线

- P13 b1 wheel：`dist_p13/yuejian_eval-1.0.0b1-py3-none-any.whl`
  - 大小 `1,233,739` B
  - SHA256 `8f56e40c32191405f2ebe09ac92e8ca47920b4c9355459b911f9a33ae75ea930`
- P13 私有提交：`238fbb6e`（P14 位于其后）；P13 文档 `docs/P13_PRODUCT_1.0.0b1/` 保留。
- 冻结引擎 `0.6.0rc1` 字节未改。

## 回滚步骤

```powershell
# 1) 新建干净 venv（不要覆盖现有环境）
python -m venv _rollback_b1
_rollback_b1\Scripts\python.exe -m pip install --no-index --no-deps dist_p13\yuejian_eval-1.0.0b1-py3-none-any.whl

# 2) 验证版本
_rollback_b1\Scripts\python.exe -c "import agent; print(agent.__version__)"

# 3) 启动回滚 Studio
_rollback_b1\Scripts\python.exe -m agent.studio_server --port 8898 --no-open
```

Linux：

```bash
python3 -m pip install --no-index --no-deps --target /tmp/yj_b1 dist_p13/yuejian_eval-1.0.0b1-py3-none-any.whl
PYTHONPATH=/tmp/yj_b1 python3 -c "import agent; print(agent.__version__)"
```

## 注意

- `1.0.0b1` 的 `claim_level` 实际是答案级分类；P14 的 `answer_level` / `claim_level` 分层是新语义。回滚后不要把旧 `claim_level` 当作真实声明级核验。
- 回滚不删除 `dist_p14` 和 P14 文档，保留审计链。
- 公有发布前仍须用户明确确认。
