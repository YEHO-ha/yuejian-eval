# P17 已知限制与边界

- 自然粤语三态：`UNVERIFIED_NO_HUMAN_GOLD`。没有独立人工 gold，不把 dev2/锁定集/白话结果外推为自然粤语三态能力。
- 人工试用：`BLOCKED_NO_REAL_PARTICIPANT`。没有真人参与者，不把自动截图、规则、夹具或模型自检写成真人使用。
- 公开 release：`PUBLIC_RELEASE_PENDING_USER_CONFIRMATION`。P17 只产出私有候选 wheel，不公开推送。
- 视觉：本模型没有图像输入能力，`read_image` 不可用；`VISUAL_DEFECTS_FIXED_PENDING_USER_CONFIRMATION`，需用户逐张开图确认。
- 真实模型：`g25s4500_s17` 的分数是 `RAW_MODEL_SCORE_UNCALIBRATED`；不把它当概率或校准置信。
- 模型依赖：系统 Python 的 `transformers 5.20` 需要 `torch >= 2.6`；本项目验证环境使用 `transformers 4.48.3`，运行模型时必须使用匹配解释器/PYTHONPATH。
- 数据治理：问题统计是规则/启发式复核候选，不是标签错误；源文件只读，不自动改标签。
- 外部 RAGTruth 案例是 P16 保留的英文独立案例；P17 没有重新训练或扩大研究。
