# 0.5.90 — service_config autocalib 语种来源守卫（Lang-provenance guard）

## 功能
`tools/service_config.py`：`autocalib` 支持可选 `lang`（偏置/先验拟合所用语种），scenario 支持可选 `lang`（场景语种）。**二者均给出且不一致 → `load()` 报错**，防止把某语种拟合的逐类偏置套到另一语种。

## 依据（科研→软件插件接入）
- r630：温度不跨语言；r639：**决策偏置语种专属、方向相反、错用跨语言约 −2pp 伤害**（中文推 supports、粤语推 refutes）。
- 故把"偏置须按语种分别拟合"固化为 fail-closed 守卫，扩展既有 `calib.policy='refit_required'`（非英域须重拟合）的同类纪律。

## 向后兼容
`lang` 均可选；场景不声明 `lang` 时不校验（旧配置 `service_configs_v9*.json` 不受影响）。

## 验证
- 全量单测 **1067 OK**（原 1064，+3 项：lang 匹配通过 / 失配拒绝 / 无 scenario.lang 兼容）。
- `verify_install.py` **ok:true**（build/install/import_from_site/demo self-contained/examples 36/backend_cli 36/preflight/repro_audit/error_decomp/ab_seeds 全过）。
- E2E（隔离安装 wheel）：`import 0.5.90`；`{lang:yue, autocalib.lang:yue}` 通过；`{lang:yue, autocalib.lang:zh}` 正确抛 `ValueError`；`service_pipeline --config` 正常。

## 产物
- `yuejian_eval-0.5.90-py3-none-any.whl` 884539B sha256 `d66a1efe25cbb343fecfa724cf81aa612277d9c7050fbad87c1adf9a53727593`
- `yuejian_eval-0.5.90.tar.gz` 837942B sha256 `b8bb48599798b15c2f3ea15ae660b00dceda947e410186c7cd4a1fa86e07cb28`
- 详见 `summary.json`。
