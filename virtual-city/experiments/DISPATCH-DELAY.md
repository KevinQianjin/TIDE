# Repair timing in simulated storms / 模擬暴雨下的派工時間

[Open the source preview](../docs/RENDERER-STARTUP.md#drain-strategies), then
choose **Storms → Explore repair timing**. Try **75 s**, then **80 s**.
Seven storms still had a lower peak at the first setting. At the second,
the work finished at or after the end of the rain. All clogs cleared, but
peak depth and spill volume matched the no-repair runs in this sample.

在[原始碼預覽版](../docs/RENDERER-STARTUP.md#drain-strategies)選「**逐場比較 →
試算延遲派工的影響**」。把額外等候由 **75 秒** 增至 **80 秒**。前者仍有
7 場的峰值較不疏通低，後者在雨停時或之後才完成。雖然堵塞全部疏通，
這批模擬的積水峰值與溢流量已跟不疏通相同。

## What changes / 比較方式

The [published service study](../reports/economy-service.csv) has 256 paired
synthetic storms with mild clogs. The limited policy waited in 15. This
separate experiment uses **all 15**, including two with zero peak depth.
The original study ends at verification. Here the clock starts earlier,
at the limited policy's decision to wait.

- **No repair** keeps the original restrictions throughout the comparison.
- **Jet flushing** follows the full policy's recorded inspection sequence.
  Its first three visits match the limited policy. Completing the sequence
  takes 9 or 10 more visits per storm, 142 in total. We use the full
  policy's recorded targets. The simulator never chooses targets from the
  known clogs.
- **Extra delay** adds 0–120 seconds in five-second steps before dispatch.
  Inspection, travel and setup time remain in every repair run. With no
  extra delay the work finishes 190–200 seconds after the early stop.
  Rain ends at 270 seconds. A repair completed at second *t* affects pipe
  flow starting in the following second. It cannot remove earlier spill.

[公開疏通研究](../reports/economy-service.csv)涵蓋 256 場輕微堵塞的配對模擬。
這項獨立實驗採用限額檢查選擇等待的全部 15 場，包括峰值為零的兩場。
原研究止於複查。本實驗從限額檢查決定等待時開始計時。

- **不疏通**保留所有原有堵塞。
- **高壓沖洗**沿用完整查證的檢查次序及目標。兩種策略的首 3 次檢查相同。
  完整查證每場再檢查 9 或 10 次，合共 142 次。疏通目標來自已記錄的決定。
- **額外等候**在派工前增加 0–120 秒，每步 5 秒。即使額外等候為零，仍須計入
  檢查、行程和準備時間，於開始計時後 190–200 秒完成。降雨於第 270 秒結束。
  疏通在完成後的下一秒開始影響流量，先前的溢流仍保留。

## Results / 結果

Each replay starts with the same pipe volumes and street water as its
paired control. The table averages the maximum street depth and the total
volume spilling from the pipes over the next 30 minutes. The final column
counts all remaining clogged inlets across the cases.

每場模擬和對照組從相同的管內蓄水及路面積水開始。表中峰值及溢流量分別為
其後 30 分鐘內各場最高積水深度及管道溢流總量的平均值。末欄為全部案例的
殘留堵塞井口總數。

| Extra delay / 額外等候 | Mean peak / 平均峰值 (cm) | Mean spill / 平均溢流量 (m³) | Lower peaks / 峰值降低場數 | Clogs left / 殘留堵塞 |
| --- | ---: | ---: | ---: | ---: |
| No repair / 不疏通 | 8.064 | 64.51 | — | 161 |
| 0 s | 7.388 | 57.81 | 13 | 0 |
| 60 s | 7.920 | 63.11 | 13 | 0 |
| 70 s | 8.014 | 64.01 | 8 | 0 |
| 75 s | 8.043 | 64.29 | 7 | 0 |
| 80 s | 8.064 | 64.51 | 0 | 0 |
| 120 s | 8.064 | 64.51 | 0 | 0 |

A storm counts as lower when its peak falls by more than 0.0000001 cm
relative to its no-repair control. This tolerance filters numerical noise.
The observed timing depends on this synthetic rain pulse, grid and service
assumptions. It gives no operational deadline for a real district.

每場相對不疏通的峰值下降超過 0.0000001 cm 才計入，以排除數值誤差。
結果取決於模擬降雨、網格及派工假設，不能用作實際地區的派工時限。

## Reproduce / 重現

From `virtual-city`, run the following in PowerShell. Both commands are read-only.
在 `virtual-city` 以 PowerShell 執行以下指令。兩者均不會改寫已發佈的檔案。

```powershell
.\runtime\python\python.exe -I -B -X utf8 experiments\dispatch_delay.py
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests/test_dispatch_delay.py
```

The [replay](dispatch_delay.py) verifies matching inputs, inspection order,
both published controls, the unchanged pre-clearance trajectory, water
balance and every value in the [preview aggregate](dispatch-delay.json).
Use `--json` to print a fresh aggregate. Only summary values and the input
file digest are saved with the source. No recorded scores are modified.

[重播程式](dispatch_delay.py)核對配對輸入、檢查次序、已發佈的對照結果、
疏通前的水流、水量收支及[預覽統計](dispatch-delay.json)的每個值。
加上 `--json` 可印出重新計算的統計。原始碼只保存統計及輸入檔摘要，
已發佈的分數維持不變。
