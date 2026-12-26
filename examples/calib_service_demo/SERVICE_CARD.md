# 校准服务配方卡 · calib_service demo (2-seed ensemble, synthetic)

- mode `binary` · n=400 · 拟合温度 **T=2.700**（5 折 CV，逐行 argmax 不变→精度不变）
- ECE10 **0.1646 → 0.0561**（CV，诚实）；AURC 0.1931 → 0.2106
- 精度 acc=0.8150（温度不改 argmax）；目标 acc≥0.800 @ coverage≥0.20
- **闸门（拟合于校准后置信度，calib 半）** conf≥0.72 & margin≥0.00
  - calib 内（拟合集）：coverage=1.000，auto_acc=0.8050（n_auto=200）
  - **holdout 样本外（诚实主指标）**：coverage=1.000，auto_acc=0.8250，acc_all=0.8250，ECE 0.1429→0.0389（n=200）
- 部署契约：`calib.policy=refit_required`，同域校准集必须重拟合 T（不可借用他域 T）；闸门须在校准后置信度上应用。

> 说明：温度修 ECE 不改排序；服务覆盖/排序增益靠集成（多 dump 平均）。两个正交旋钮分别报告。
>
> 诚实界线：ECE 为**折外(CV)**估计；闸门覆盖/精度默认给出 **holdout 样本外**数值（拟合在 calib 半），避免 in-sample 乐观。仍仅**同域**验证，跨域须各自域校准集重拟合。
