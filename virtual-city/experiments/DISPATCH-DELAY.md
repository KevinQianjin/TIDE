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

The chart uses a fixed sample regardless of the selected filter and live
inspection. Eight storms have 10 clogged inlets, three have 11 and four
have 12. With the original rain and an extra 75 seconds, seven peaks fall
but none falls by a full millimetre. The mean reduction across all 15
storms is 0.214 mm. A 1 mm change is an illustrative comparison. We count
it using unrounded pairs and retain the 0.0000001 cm numerical tolerance
for the original lower-peak count.

The earliest plan finishes 190 seconds after the decision to wait. With
the original pulse, an extra 80 seconds brings it to rain end at 270
seconds. The chart uses precomputed 5-second steps. The same timing
relationship can shift or disappear when rain duration changes. No
operational deadline follows from this experiment.

圖表的固定樣本不受篩選和即時檢查影響。8 場有 10 處堵塞，3 場有 11 處，
4 場有 12 處。在原降雨下額外等候 75 秒，7 場峰值下降，全部少於 1 mm。
15 場的平均降幅為 0.214 mm。1 mm 僅供比較，場數按未四捨五入的配對結果計算。
原有峰值下降場數沿用 0.0000001 cm 的數值容差。

由決定等候起，最早在 190 秒完成疏通。再多等 80 秒，剛好在原降雨於 270 秒
結束時完成。每 5 秒預先模擬一次。改變降雨時間後，兩者未必重合，不能由此
推算實際派工時限。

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

## Change the remaining rain / 改變餘下的降雨

Keep the delay at **80 s** and change **Rain left** from **4:30** to
**5:30**. At full intensity, 13 storms now have lower peaks. Reduce
**Rain intensity** to **50%** and switch the chart to **Spill volume**.
No peak falls, yet the mean spill falls by 0.64 m³. **Original rain**
restores the published rainfall while keeping your metric and delay.

將額外等候維持在 **80 秒**，把「**餘下降雨時間**」從 **4:30** 調至 **5:30**。
維持原來雨強時，有 13 場的峰值下降。把雨強降至 **50%**，切換至「**溢流量**」。
此時沒有一場的峰值下降，平均溢流量卻減少了 0.64 m³。按「**原降雨**」可還原
原來的降雨，並保留所選指標和等候時間。

The [additional runs](dispatch-rain.json) change only the rain **after**
the decision to wait. Each storm keeps its first 210 seconds of rain,
its spatial pattern, its initial water, and the recorded repair plan.
The remaining rain lasts 210, 270 or 330 seconds at 50%, 75% or 100%
of that storm's rate. Every setting has its own no-repair control.
The original 270 s at 100% uses the unchanged reference aggregate.
The simulator never asks the policy to make a new decision under the
altered rain. These runs measure the sensitivity of a fixed plan.

[額外模擬](dispatch-rain.json)只改變決定等待**之後**的降雨。每場保留首 210 秒
的降雨、雨區分布、起始水量及原定疏通計劃。其後降雨持續 210、270 或 330 秒，
雨強為該場原雨強的 50%、75% 或 100%。每個設定都有相同降雨下的不疏通對照組。
270 秒及 100% 的組合沿用原始統計。模擬只測試固定計劃在不同降雨下的結果，
不會要求策略根據新降雨重新決策。

| Rain left / 餘下時間 | Intensity / 雨強 | Lower peaks at 80 s / 等候 80 秒後峰值下降場數 | Mean peak reduction / 平均峰值減幅 (cm) | Mean spill reduction / 平均溢流減幅 (m³) |
| --- | ---: | ---: | ---: | ---: |
| 3:30 | 100% | 0 | 0.000 | 0.00 |
| 4:30 | 100% | 0 | 0.000 | 0.00 |
| 5:30 | 100% | 13 | 0.460 | 4.90 |
| 5:30 | 75% | 12 | 0.261 | 3.36 |
| 5:30 | 50% | 0 | 0.000 | 0.64 |

**Check the counts as well as the mean.** With 5:30 of full rain left
and no extra delay, the mean peak fell by 1.027 cm. Twelve storms had
a lower peak, one had a higher peak and two were unchanged. With 30 s
of extra delay, 13 peaks fell and the mean benefit was smaller. We
count increases using the same tolerance as decreases. The aggregate
omits `higherPeaks` when the count is zero.

**比較平均值時也要看場數。** 餘下 5:30 按原雨強降雨且沒有額外等候時，平均峰值
降低了 1.027 cm。當中 12 場峰值下降，1 場升高，2 場不變。額外等候 30 秒時，
13 場峰值下降，但平均減幅較小。升幅和降幅採用相同的數值容差。峰值升高場數
為零時，統計會省略 `higherPeaks` 欄位。

## Spill at individual inlets / 各井口的溢流量

Open **Inlet map** from the timing chart or use `?lang=en&study=spill`
in the source preview. The direct link starts with the original rain
and zero extra delay. At **D05**, the mean spill falls from 5.363 to
5.186 m³, yet five storms have more spill there. Five have less and
five are similar. Switch to **Less spill** to compare the counts, then
move the extra delay to 80 s. Both counts reach zero at every inlet.

在派工時間圖選擇「**井口溢流圖**」，或在預覽版使用 `?study=spill`。
直接開啟時採用原降雨和零額外等候。**D05** 的平均溢流量從 5.363 降至
5.186 m³，但有 5 場溢流量增加，另有 5 場減少、5 場相若。切換至「**溢流減少**」
比較各井口的場數，再將額外等候調至 80 秒。此時每個井口的增加和減少場數都為零。

The [map replay](spill_map.py) sums each inlet's spill after the shared
checkpoint. It compares jet flushing with no repair **within each storm**
before averaging. An increase or decrease of at least 0.01 m³ counts
in the corresponding direction. Smaller changes count as similar.
The means include all 15 storms and use unthresholded volumes.

The headline counts storms with both a reduction in total spill
greater than 0.00000001 m³ and an increase of at least 0.01 m³ at
one or more inlets. It counts each storm once. Several inlets can
increase together, so adding their counts can overstate the number of
affected storms. Arrows show the drainage network's pipe directions.
The [aggregate](spill-map.json) describes where water left the pipes.
It cannot track individual water parcels or infer street depth from spill.

[井口重播](spill_map.py)按井口累計共同起點後的溢流量，**逐場**比較高壓沖洗
和不疏通的結果，再取平均。增加或減少至少 0.01 m³ 才計入相應場數，較小的差異
列為相若。平均值使用全部 15 場的原始溢流量。

頁首統計總溢流量減少超過 0.00000001 m³、同時至少一個井口增加 0.01 m³
或以上的場數，每場只算一次。同一場暴雨可有多個井口的溢流量增加，因此不可把各井
的場數直接相加。箭頭表示管道的下游方向。[統計資料](spill-map.json)顯示水在哪些
井口溢出，不能追蹤個別水流或據此推算街道水深。

## Reproduce / 重現

From `virtual-city`, use PowerShell. The first command checks the original
rain alone. The second checks all rain settings. The third verifies the
map against all of those timing results and each storm's spill totals.
在 `virtual-city` 以 PowerShell 執行。第一項只核對原降雨，第二項核對全部降雨設定。
第三項按所有派工結果和逐場溢流總量核對井口圖。

```powershell
.\runtime\python\python.exe -I -B -X utf8 experiments\dispatch_delay.py
.\runtime\python\python.exe -I -B -X utf8 experiments\dispatch_delay.py --rain
.\runtime\python\python.exe -I -B -X utf8 experiments\spill_map.py
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests/test_dispatch_delay.py tests/test_spill_map.py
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
