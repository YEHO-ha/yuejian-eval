# 打包进 wheel 的示例数据（W02 / W03）

这些文件是 `examples/span_w02` 与 `examples/stress_w03` 的**原样副本**，目的是让 `studio_workbench`
在**已安装 wheel** 的环境里也能离线构建演示页（`python -m yuejian_tools.studio_workbench build out.html`）。

- 只复制这两组（约 24 KB）；仓库里 2.4 MB 的其它示例（含 HTML 报告）不进 wheel。
- `tools/smoke_ci.py` 仍然需要**源码树**（或 `YUEJIAN_EXAMPLES` 指向示例根目录），因为它要跑 26 道门，
  覆盖 v7/regionsel/compose/quality_route/prior/human_loop/service_config 等多组数据。
- 副本与仓库原件的哈希一致性由 `test_studio_workbench.DemoDataCopyTest` 守护，防止悄悄漂移。
