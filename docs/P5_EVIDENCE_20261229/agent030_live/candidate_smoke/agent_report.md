# Evaluation Agent Run

- run_id: `20261229-170312-6b2aa322`
- task: `relation_eval`
- status: `completed`
- exit_code: `0`
- model: `g25`
- dataset: `/tmp/yj_soft/evalgen/candidate_smoke12.jsonl`

## Metrics

- total: `12`
- coverage: `1.0`
- scored: `12`
- `supports`: precision=`1.0`, recall=`0.5833333333333334`, f1=`0.7368421052631579`
- `refutes`: precision=`0.0`, recall=`None`, f1=`0.0`
- `insufficient`: precision=`0.0`, recall=`None`, f1=`0.0`
- 注意：`macro_f1` 为空是因为存在 gold 样本为 0 的类别；不要把它当成 0 分，请按有样本类别分别看 P/R/F1。

## Raw artifacts

- report: `/tmp/yj_soft/agent030_cand/runs/candidate_smoke/eval/report.json`
- predictions: `/tmp/yj_soft/agent030_cand/runs/candidate_smoke/eval/predictions.jsonl`
- report_sha256: `bc77f52a7820c033f1fe54c901bf1d911b0546d7cddeb7f76d5304e69fcf7e38`
- predictions_sha256: `7fe1961b2ce772eeab0c27b488b3de4df68486d7c3427d3b765acd0443ad51c7`

## Error diagnosis

- n_items: `12`
- n_errors: `5`

- supports_errors: `5`

- dominant: `supports -> insufficient` (3, 0.6)

### Error examples

- `dev2_sub_0000`: gold=`supports`, pred=`refutes` — 天衛一的質量比天衛二的質量要小。
- `dev2_sub_0004`: gold=`supports`, pred=`insufficient` — 爲政清廉的韓國政治家高建曾被推舉爲韓國 “ 反腐敗國民聯合會 ” 會長，歷任韓國內政部部長、交通部部長、農林水產部部長、首爾特別市市長、明知大學校長，被監察貪污腐敗的國際非政府組織透明國際授予 “ 世界廉正獎章 ”。
- `dev2_sub_0005`: gold=`supports`, pred=`insufficient` — 豫劇，又稱河南謳，其唱腔生動活潑且具高度藝術性。
- `dev2_sub_0010`: gold=`supports`, pred=`refutes` — 赤足可以增進血液循環，放鬆身體增加壓力，和唱歌時可以使音域擴展等。
- `dev2_sub_0011`: gold=`supports`, pred=`insufficient` — 畢業於赫爾辛基大學天文學系的芬蘭物理宇宙學家發現了小行星5153。

## Provenance

- engine_sha_before: `{"yuejian_eval.py": "175c88a9d9526aa8e7544735692742bba2d6e3c378c639fa357fd49825780f09", "backends.py": "9608ff67a4e1f3c928e1a1779a40523e31382d4acdf56436e3d263b523988b6c", "span_backend.py": "70ddf7877b8a679b79001f05b432520d6af9eec68bcd3841b3929aa41285b28c"}`
- engine_sha_after: `{"yuejian_eval.py": "175c88a9d9526aa8e7544735692742bba2d6e3c378c639fa357fd49825780f09", "backends.py": "9608ff67a4e1f3c928e1a1779a40523e31382d4acdf56436e3d263b523988b6c", "span_backend.py": "70ddf7877b8a679b79001f05b432520d6af9eec68bcd3841b3929aa41285b28c"}`

> 本报告只从上述真实 run 产物生成；没有产生指标时不补造数字。
