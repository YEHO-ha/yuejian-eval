# Evaluation Agent Run

- run_id: `20261229-172405-c304d101`
- task: `relation_eval`
- status: `completed`
- exit_code: `0`
- model: `g25`
- dataset: `/tmp/yj_soft/evalgen/devN03v2b_agent.jsonl`

## Metrics

- total: `600`
- coverage: `1.0`
- scored: `600`
- macro_f1: `0.8046092478874719`
- `supports`: precision=`0.8424242424242424`, recall=`0.695`, f1=`0.7616438356164383`
- `refutes`: precision=`0.82`, recall=`0.82`, f1=`0.82`
- `insufficient`: precision=`0.7702127659574468`, recall=`0.905`, f1=`0.832183908045977`

## Raw artifacts

- report: `/tmp/yj_soft/agent030_cand/runs/real600/eval/report.json`
- predictions: `/tmp/yj_soft/agent030_cand/runs/real600/eval/predictions.jsonl`
- report_sha256: `32cb415be01c8fbd81ef99b30e7f633c50bcd7d6ca9969b6c488b1a81df4537b`
- predictions_sha256: `2c1a2ef165c8e8890fe02da454393cc91bb95232118d09605505ebe4d93c55f6`

## Error diagnosis

- n_items: `600`
- n_errors: `116`

- supports_errors: `61`

- dominant: `supports -> insufficient` (36, 0.3103)

### Error examples

- `DV2::19769::sup`: gold=`supports`, pred=`insufficient` — 位於美國南部的布盧姆菲爾德，當地人口數未知。
- `DV2::4914::sup`: gold=`supports`, pred=`refutes` — 行政院爲了保護達悟族的鮪魚節文化，規定每年3到6月蘭嶼外海6海里內的海域禁止10噸以上漁船捕魚。
- `DV2::5976::ref`: gold=`refutes`, pred=`supports` — 子房所發育而成的果實，目的爲傳播胚乳。
- `DV2::15573::sup`: gold=`supports`, pred=`insufficient` — 《異寶》的作者是倪匡，是與來自秦始皇陵合金的祕密有關的科幻故事。
- `DV2::7348::sup`: gold=`supports`, pred=`refutes` — 元朝作品《西廂記》的作者是王實甫。
- `DV2::14167::sup`: gold=`supports`, pred=`refutes` — 位於奈及利亞的天主教奧基奎教區創設於1981年，屬奧韋裏總教區。
- `DV2::25331::sup`: gold=`supports`, pred=`refutes` — 浙菜來自中國浙江 ，算是中國知名的天菜其中一種。
- `DV2::10629::insuf`: gold=`insufficient`, pred=`supports` — 一家美國網絡公司稱作美國在線，是美國電信公司旗下的子公司。

## Provenance

- engine_sha_before: `{"yuejian_eval.py": "175c88a9d9526aa8e7544735692742bba2d6e3c378c639fa357fd49825780f09", "backends.py": "9608ff67a4e1f3c928e1a1779a40523e31382d4acdf56436e3d263b523988b6c", "span_backend.py": "70ddf7877b8a679b79001f05b432520d6af9eec68bcd3841b3929aa41285b28c"}`
- engine_sha_after: `{"yuejian_eval.py": "175c88a9d9526aa8e7544735692742bba2d6e3c378c639fa357fd49825780f09", "backends.py": "9608ff67a4e1f3c928e1a1779a40523e31382d4acdf56436e3d263b523988b6c", "span_backend.py": "70ddf7877b8a679b79001f05b432520d6af9eec68bcd3841b3929aa41285b28c"}`

> 本报告只从上述真实 run 产物生成；没有产生指标时不补造数字。
