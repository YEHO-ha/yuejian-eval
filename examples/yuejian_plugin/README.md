# 粤鉴 AI 专项插件（可选）

这是一个独立插件示例/交付包，**默认不启用**。通用 `yuejian-eval` 不依赖它，也不会读取粤鉴 AI 内部路径、服务器或私有权重。

## 安装

```powershell
.\install.ps1
```

Linux/macOS：

```bash
./install.sh
```

安装只是把本目录复制到用户插件目录，不修改通用软件。

## 配置

必须由用户显式设置：

- `YJ_YUEJIAN_MODEL_PATH`：本地模型目录（不写入仓库）。
- `YJ_YUEJIAN_DATA_CONTRACT`：数据契约文件。
- `YJ_YUEJIAN_LABEL_MAP`：可选标签映射。

没有配置时，插件返回 `NOT_CONFIGURED`，不会猜测路径或伪造预测。

## 来源标记

插件输出统一带 `provenance`：

- `real_model_prediction`：真实模型推理；
- `human_gold`：人工金标；
- `weak_label`：弱标注；
- `unverified`：未核验/缺失。

只有显式配置和真实推理才允许标记 `real_model_prediction`。
