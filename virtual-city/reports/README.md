# 虛擬城市報告 · Virtual City reports

[重播入口 / Replays](../experiments/README.md) · [驗證步驟 / Verification](../docs/VALIDATION.md) · [城市首頁](../README.md) · [English](../README.en.md)

| 問題 / Question | 先讀 / Summary | 逐題或分組 / Trials and groups |
| --- | --- | --- |
| 雨水渠能找到整組堵塞嗎？ / Exact drainage localisation | [完整查證 / Full verification](economy-validation.md) | [Holdout CSV](economy-holdout.csv) · [Controls](economy-controls.json) |
| 預測與疏通後能否複查？ / End-to-end drainage checks | [Service JSON](economy-service.json) | [Service CSV](economy-service.csv) |
| 供水漏點與檢查次數 / Supply locations and visits | [Service summary](service.json) | [Service CSV](service.csv) · `task=supply` |
| 暴雨與局部降雨 / Floods and rain cells | [Flood](flood.json) · [Rain cells](rain-cell-results.json) | [Flood trials](flood-trials.csv) · [Rain cells](rain-cell-trials.csv) |
| 舊版精密量測 / Previous precision policy | [Precision validation](precision-validation.md) | [Blind CSV](precision-blind.csv) · [Stress tests](precision-stress.json) |

完整查證的 20,000 題定位和 256 題端到端服務重播分開計分。同一案例的不同策略屬配對比較。原始棋盤有[獨立結果](../app/docs/RESULTS.md)。

The 20,000 localisation cases and 256 end-to-end cases have separate denominators. Match strategies by case ID before comparing visits. The [original board study](../app/docs/RESULTS.md) is separate.
