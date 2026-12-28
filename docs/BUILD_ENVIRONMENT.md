# 构建环境说明（BUILD_ENVIRONMENT）

- 产品：`yuejian-eval 0.6.0rc1`
- 产品源码提交：`eeb9f9b644c6f803a7a7a7e54852f14cafbe60be`（R2/R2.1）
- R2.1 审计：仅测试与文档补强，不重建 wheel
- 构建日期：2026-12-28（Etc/GMT-8）

## Windows 构建机

- OS：Windows 10/11
- Python：DSH bundled CPython 3.12（`C:\Users\YEHO\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`）
- 构建命令：

```powershell
python -m pip wheel . --no-deps --no-build-isolation -w <out>
```

- 三次独立输出：`_r2_build/b1`、`b2`、`b3`
- 结果：每次 949,020 bytes，173 个成员，逐成员 SHA 相同。

## 安装验收机

### Windows

- 全新 `python -m venv _r2_win`
- `pip install yuejian_eval-0.6.0rc1-py3-none-any.whl --no-deps --no-index`
- DSH Python 无 torch；产品主流程不需要 torch。
- 真实本地模型需另配 `YJ_MODEL_PYTHON` 指向有 torch/transformers 的 Python。

### Linux

- 服务器：`yehaochuan@120.77.235.23:6000`
- Python：3.10.12
- 无 DNS：严格隔离 venv 使用 `--without-pip`，从宿主本地复制 pip 24.0 到 venv site-packages 后离线安装 wheel。
- 命令要点：

```bash
python3 -m venv --without-pip venv4
SITE=$(./venv4/bin/python -c "import sysconfig;print(sysconfig.get_paths()['purelib'])")
cp -a /usr/local/lib/python3.10/dist-packages/pip "$SITE/"
cp -a /usr/local/lib/python3.10/dist-packages/pip-24.0.dist-info "$SITE/"
./venv4/bin/python -m pip install --no-index --no-deps ./yuejian_eval-0.6.0rc1-py3-none-any.whl
```

## 可复现性说明

- **内容可复现**：三次构建解包后 173 个成员的 SHA256 完全相同。
- **文件级 SHA 不同**：ZIP 成员内嵌本地时间戳，导致 wheel 文件 SHA 每次不同；因此不宣称 bit-for-bit reproducible。
- 具体三次文件 SHA 见 `FULL_REGRESSION_REPORT.md`。
