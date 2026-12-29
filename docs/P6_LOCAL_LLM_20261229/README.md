# P6 本地 LLM 部署包（2026-12-29）

这是 Evaluation Agent 本地规划模型的独立部署与实测证据目录，不包含模型权重。

- 主报告：[REPORT.md](REPORT.md)
- 资源清单：[resource_inventory.json](resource_inventory.json)
- 模型 SHA256：[MODEL_SHA256.txt](MODEL_SHA256.txt)
- 常驻 OpenAI-compatible 服务：[local_llm_server.py](local_llm_server.py)
- command transport 兼容桥：[local_llm_command.py](local_llm_command.py)
- 启动/停止：[scripts/start_local_llm.sh](scripts/start_local_llm.sh)、[scripts/stop_local_llm.sh](scripts/stop_local_llm.sh)
- 配置样例：[configs/qwen35_4b_openai.json](configs/qwen35_4b_openai.json)、[configs/qwen3_8b_openai.json](configs/qwen3_8b_openai.json)
- 实测证据：[evidence/](evidence/)
- Studio UI 截图：[studio_planner_ui.png](studio_planner_ui.png)

快速启动（模型路径以服务器实际为准）：

```bash
bash scripts/start_local_llm.sh /data/audio/yehaochuan/TTS-TraceBench/pretrained/Qwen3.5-4B 18080 qwen35-4b 4bit
```

结论边界：Qwen3.5-4B 4-bit 为主候选；Qwen3-8B 4-bit 是旧代备选，不是 Qwen3.5-9B；9B/27B/35B-A3B 本地缺失，下载/多卡资源需求见报告。未训练、未改冻结引擎、未上传数据。
