# YueJian Eval 0.7 用户教程（中文）

本软件是**离线科研评测工具**，不训练模型，不调用付费 API。你可以用它评测其他研究者的模型、数据集和指标。

## 1. 安装

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install yuejian_eval-0.7.0rc1-py3-none-any.whl
yuejian-eval --help
```

安装后先运行 `verify_install`（如有），确认 wheel 与冻结评测引擎 hash 一致。

## 2. 第一次评测：文本分类

1. 打开 Studio 的「Datasets」页，确认数据是 JSONL；
2. 在「Wizard」页选择任务 `text_classification`，映射字段 `text` / `label`；
3. 选择指标 `accuracy` / `macro_f1`；
4. 如使用已有预测，选择 `precomputed` 预测文件；如使用本地模型适配器，填写显式授权的 Python adapter；
5. 在「Results」页查看混淆矩阵和错误样本，导出 Markdown 报告。

示例数据字段：

```json
{"id":"r1","text":"...","gold":"normal"}
{"id":"r2","text":"...","gold":"offensive"}
```

## 3. 第一次评测：NLI

选择 `nli` 任务，映射 `premise`、`hypothesis`、`label`，指标使用 `accuracy` / `macro_f1`。标签应统一为 `entailment`、`neutral`、`contradiction`。

## 4. 图像异常检测

1. 准备真实图像、异常分数 JSONL、参考 mask 和热力图；
2. 选择 `image_anomaly` 任务；
3. 指标选 `image_auroc`、`image_ap`、`pixel_auroc`、`pixel_ap`、`fpr_at_threshold`、`miss_rate_at_threshold`；
4. 报告会展示真实热力图与 mask 对照；软件不会生成占位热力图。

## 5. 点云配准

选择 `pointcloud_registration`，映射预测/真值变换或对应关系，指标为 `inlier_ratio`、`feature_matching_recall`、`registration_recall`、`rotation_error_deg`、`translation_error`。没有真实 3DMatch 数据时，状态会明确显示 `BLOCKED`，不会把合成数据当作真实泛化。

## 6. 常见错误

| 错误码 | 含义 | 处理 |
|---|---|---|
| `MISSING_LABEL` | 数据缺标签字段 | 在 Wizard 中重新映射 `gold` / `label` |
| `NO_MASK` | 图像任务缺参考 mask | 补充 `mask_path` 或只做 image-level 指标 |
| `MODEL_TASK_MISMATCH` | 模型任务与任务类型不一致 | 换模型或改任务 |
| `PATH_OUTSIDE_ALLOWED_ROOTS` | 文件在允许目录之外 | 移到项目允许根目录，或由管理员授权 |
| `BLOCKED_REAL_DATA` | 真实数据缺失 | 保留插件测试状态，不要改用合成数据冒充 |

## 7. 报告

报告包含：数据 SHA256、模型/预测来源、指标、混淆矩阵、错误样本和运行命令。请保留原始输出，便于复核。
