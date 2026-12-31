# Linux 安装与一键启动（P17 / 1.0.0b5）

## 前置

- Python 3.10+。
- 真实关系模型推理需要 `torch`、`transformers`；本项目的远端验证环境使用：

```bash
export PYTHONPATH=/data/audio/yehaochuan/v84libs:/data/audio/yehaochuan/v84libs51
export CUDA_VISIBLE_DEVICES=4
```

## 离线安装

```bash
cd /path/to/yuejian-eval
python3 -m pip install --no-deps --target /tmp/p17_pkg \
  dist_p17/yuejian_eval-1.0.0b5-py3-none-any.whl
PYTHONPATH=/tmp/p17_pkg python3 -c 'import agent;print(agent.__version__)'
```

预期 `1.0.0b5`。

## 一键启动

```bash
chmod +x start_studio.sh
PYTHONPATH=/tmp/p17_pkg:/data/audio/yehaochuan/v84libs:/data/audio/yehaochuan/v84libs51 \
YJ_WORKSPACE=/tmp/p17_remote_ws \
./start_studio.sh
```

默认 `http://127.0.0.1:8877/`；远端验收使用 8879 端口并用 SSH 本地转发：

```bash
ssh -N -L 8879:127.0.0.1:8879 user@server
```

## 真实模型循环（已验证）

- 版本 `1.0.0b5`，模型 `g25s4500_s17`，目录 `/data/audio/yehaochuan/v84work/g25s4500_s17`。
- UI 选择标签顺序 `supports,refutes,insufficient`，点击「用真实模型核验」。
- 验收结果：`actual_method=REAL_NLI_MODEL`、`model_status=REAL_MODEL`、`score_type=RAW_MODEL_SCORE_UNCALIBRATED`；真实原始分见 `ACCEPTANCE.md`。
- 证据：`screenshots/acceptance.json` 的 `real_model_gui`（`real=true`）与 `screenshots/06c_yuejian_real_model_dark.png`。

## 注意

- `torch` 与 `transformers` 版本要匹配；P17 验证环境为 Python 3.10 + `transformers 4.48.3`，系统 Python 的 `transformers 5.20` 会因 `torch 2.4` 不满足 `>=2.6` 而无法加载模型。
- 模型失败时应显示规则回退；不要用规则分冒充真实模型分。
