# Does local rain change the dispatch? / 區域雨量會改變派工決定嗎？

In the [offline viewer](#replay), try **East storm**. With 50% remaining
capacity assumed, neither planner packs a refill. Switch to 35%. D11
now has predicted demand for extra flow. The rain, actual blockages
and inspection reports stay fixed. The two planners now disagree on
880,640 of 1,658,880 draws. Select **West storm** and switch back to
50% to explore the breakdown below.

在[離線重播](#replay)選「東側暴雨」。假設剩餘排水能力為 50% 時，
兩種規劃都不帶補給。調至 35% 後，D11 出現額外排水需求。降雨、
實際堵塞和複查報告保持不變，但兩種規劃在 1,658,880 次配對抽樣中
有 880,640 次作出不同決定。再選「西側暴雨」並調回 50%，查看下表。

## What drives the average? / 平均值受甚麼影響？

Each cell compares **local gauges minus city average** under the same
west storm. Negative means less spill or a lower peak. All the draws
where both measures improve come from orders with a missed job on
the check route. Both measures worsen more often than they improve.
The planner cannot see which group the order belongs to.

下表各列均為同一西側暴雨下的「區域雨量減全城平均」。負值表示溢流量
減少或最高水深下降。兩項同時改善的情況全部來自路線內漏派，兩項
同時變差的次數更多。規劃時無法得知派工單所屬組別。

| Orders / 派工單 | Spill / 溢流量 (m³) | Peak / 最高水深 (mm) | Both lower / 同降 | Both higher / 同升 |
| --- | ---: | ---: | ---: | ---: |
| All / 全部 | −0.121499 | −0.163302 | 82,472 | 162,406 |
| Missed on route / 路線內漏派 | −0.956883 | −1.644663 | 82,472 | 0 |
| Complete / 齊全 | +0.071621 | +0.202721 | 0 | 46,948 |
| Missed elsewhere / 路線外漏派 | +0.085005 | +0.192607 | 0 | 115,458 |

Open **Does the mix of plans matter?** The main results weight each
order equally. Giving each source plan equal weight changes the west
spill difference to −0.294658 m³. Removing one entire plan at a time
and averaging the remaining orders gives −0.127310 to −0.108680 m³.
For **Combined stress** the corresponding range crosses zero
(−0.001484 to +0.002550 m³). These are sensitivity checks.

展開「方案組合會影響結果嗎？」。主要結果按派工單等權計算。若按原始
方案等權計算，西側溢流量差異為 −0.294658 m³。每次剔除一個方案及其
全部派工單，其餘派工單的平均差異介乎 −0.127310 至 −0.108680 m³。
「雙重壓力」下的範圍跨越零（−0.001484 至 +0.002550 m³）。
這些是敏感度檢查。

The comparison with **no refill** matters too. Under the original
simulated conditions at 50%, local gauges beat the average by
0.001906 m³ yet add 0.011034 m³ compared with skipping the refill.
This synthetic study leaves the city's default policy unchanged.

也要比較「不帶補給」。在原始模擬條件及 50% 假設下，區域雨量相對
全城平均減少 0.001906 m³ 溢流量，但相對不帶補給增加 0.011034 m³。
本合成實驗保留城市預設策略。

## Faster loading / 加快裝載

Select **Compare faster loading**. The upper panels use a 10 s load.
The lower table replays those decisions with a 5 s load or a refill
already aboard (0 s). **Keep assignment** preserves each draw's
original carrier, including the choice to skip the refill. **Replan**
scores the possible carriers again with the faster time before seeing
the inspection report. The simulated job times change in both cases,
even when the refill goes unused. The preloaded setting ignores the
cost and logistics of stocking a vehicle.

選「比較較快裝載」。上方比較採用 10 秒裝載，下表改用 5 秒或假設
車上已有補給（0 秒）。「維持分配」保留每次抽樣原定的攜帶隊伍，
包括不帶補給的決定。「重新規劃」在收到複查結果前，依較短的裝載時間
重新評估各隊。兩者都按實際裝載時間重算工程時間，即使最後沒有用上
補給也一樣。預載情境未計算預先配備車輛的成本和物流安排。

For example, in the west storm at 50%, take plan 251 with D10 missing
from the work order. For the most frequent paired outcome, the original
planner chooses D11. At 5 s the revised planner chooses D06. Both trips
take 15 s plus 40 s of setup. D06 can leave its own gate 10 s earlier.

以西側暴雨、假設剩餘排水能力 50%、漏派 D10 的方案 251 為例。
在最常見的配對結果中，原定由 D11 攜帶補給，按 5 秒裝載重新規劃後
改由 D06 攜帶。兩隊都需 15 秒行車及 40 秒準備，D06 可提早 10 秒離閘。

| Choice / 分配 | Carrier opens / 原閘開通 | D10 opens / D10 開通 | Spill / 溢流量 (m³) |
| --- | ---: | ---: | ---: |
| 10 s · D11 | 85 s | 140 s | 23.7537 |
| 5 s · D11 | 80 s | 135 s | 22.7605 |
| 5 s · D06 | 70 s | 125 s | 20.6232 |

Each [speed comparison](crew-weather-speed.csv) pairs the same noise
draws and alarms before calculating changes and counts. The four
baselines answer different questions.

[裝載時間統計](crew-weather-speed.csv)先按相同雜訊抽樣及警報配對，
再計算變化和次數。各比較基準解答不同問題。

| Baseline / 基準 | Question / 問題 |
| --- | --- |
| `depot` | Does packing beat no refill? / 帶補給比不帶好嗎？ |
| `original` | How much changes from the original 10 s plan? / 相對原定 10 秒方案有多少變化？ |
| `average` | Do local gauges help at the same loading and planning times? / 在相同裝載及規劃時間下，區域雨量有幫助嗎？ |
| `fixed` | At the same faster speed, does choosing again help? / 同樣加快裝載後，重新分配有幫助嗎？ |

At **West storm**, 50% assumed capacity and all checked orders,
the comparison with **no refill** gives the following results.
At 5 s, replanning reduces average spill and peak more than keeping
the assignment, but both measures worsen together more often.
Under the original simulated rain and blockages, replanning at 5 s
adds 0.009318 m³ and 0.002639 mm relative to keeping the assignment
at 5 s. A faster load alone does not justify always choosing again.

選「西側暴雨」、假設剩餘排水能力 50% 及全部複查派工單，與「不帶補給」
比較結果如下。裝載 5 秒時，重新規劃令平均溢流量和最高水深降幅更大，
但兩項同時變差的次數也更多。原始模擬雨量及堵塞條件下，同樣裝載
5 秒，重新規劃相對維持分配增加 0.009318 m³ 和 0.002639 mm。
裝載加快後，重新規劃未必每次都有利。

| Loading / 裝載 | Spill / 溢流量 (m³) | Peak / 最高水深 (mm) | Both higher / 同升 |
| --- | ---: | ---: | ---: |
| 10 s · Original / 原定 | −0.121499 | −0.163302 | 162,406 |
| 5 s · Keep / 維持分配 | −0.206012 | −0.424377 | 150,118 |
| 5 s · Replan / 重新規劃 | −0.306238 | −0.719149 | 253,952 |
| 0 s · Keep / 維持分配 | −0.285691 | −0.674941 | 0 |
| 0 s · Replan / 重新規劃 | −0.443571 | −1.069511 | 0 |

### A downstream reversal / 下游反例

Select **Load West storm · 35% to trace a reversal**. Keep the
assignment and compare 5 s with the original 10 s. Both measures
increased in 8 of 1,658,880 paired draws. One example is plan 47
with D09 missing and alarms on D09 and D11. D05 opens at 60 s
instead of 65 s. Its downstream pipe D09 remains blocked until 170 s.
Spill at D05 falls from 2.391426 to 2.203322 m³, while D09 rises from
5.155625 to 5.472437 m³. The peak increases from 44.8965 to 45.7577 mm.
The regression test changes each affected opening separately. Changing
only D05 reproduces the increase. Changing only the already clear D11
has no effect on the water.

選「載入西側暴雨 · 35% 查看反例」。維持分配，將 5 秒與原定 10 秒
比較。1,658,880 次配對抽樣中有 8 次兩項同時上升。方案 47 漏派 D09，
D09 及 D11 發出警報。D05 從第 65 秒提早到第 60 秒開通，下游 D09
直到第 170 秒才疏通。D05 的溢流量由 2.391426 降至 2.203322 m³，
D09 則由 5.155625 增至 5.472437 m³。最高水深由 44.8965 增至
45.7577 毫米。回歸測試分別調整兩個開通時間。只改 D05 即重現增幅，
只改原已暢通的 D11 則沒有水量變化。

## How the comparison works / 比較方法

- Start with [downstream rechecks](CREW-RECHECKS.md). Among 240 plans,
  134 have eligible routes, giving 405 orders. Each order gets 4,096
  paired draws per setting. Variants reuse the same plan's noise.
  These are repeated observations of the same simulated storms.
- Sample each gauge at 60, 120 and 180 s with 2.5 mm/h noise, using
  the existing rain estimator. Gauge seed 3181 is separate from the
  inspection seed. The average planner replaces each rate with the
  catchment-weighted mean for that draw, preserving total estimated
  runoff **within** the pair. The west and east storms share a peak
  of 180 mm/h, but their total runoff can differ.
- Route estimated steady flows downstream, limiting each upstream
  contribution to design capacity. For each pipe, subtract assumed
  remaining capacity from the smaller of predicted flow and design
  capacity, flooring at zero. Multiply this extra flow by the seconds
  saved at that pipe and sum across pipes. Give no alarm and each
  possible single alarm equal weight. At 50% the west D10 estimate
  averages 68.26 L/s with local gauges. The 35% and 65% settings are
  follow-up sensitivity checks.
- Choose [one carrier](CREW-TRANSFER.md) before inspection results.
  Resolve equal scores by skipping the refill, then by earliest scheduled
  opening and site ID. Charge the selected loading time even if unused. Replay actual
  alarms together with prompt reports, including simultaneous alarms.
  Each distinct opening schedule goes through the pipe and street model.

- 沿用[下游複查](CREW-RECHECKS.md)。240 個方案中有 134 個具備可用路線，
  共 405 張派工單。每個情境每張單配對抽樣 4,096 次。不同版本共用原方案
  的感測雜訊，屬於同一批模擬暴雨的重複觀測。
- 在第 60、120、180 秒讀取各雨量計，以原有估計器處理標準差 2.5 毫米/小時
  的雜訊。雨量抽樣種子 3181 與複查分開。全城規劃採用集水面積加權平均，
  保持每一配對的估計總徑流量不變。東西兩場雨的峰值同為每小時 180 毫米，
  總徑流量則可不同。
- 預測穩定流量時，各上游貢獻以設計流量為限。每條管道取預測流量和設計
  流量的較小值，減去假設剩餘排水能力，最低為零。乘以各管提早開通的秒數
  後加總。無警報及各個單一警報等權計算。假設 50% 時，西側暴雨下 D10 的
  區域預測平均增加 68.26 公升/秒。35% 與 65% 是後續敏感度檢查。
- 收到複查結果前選擇[一隊攜帶補給](CREW-TRANSFER.md)。平手時優先不帶，
  再依原定開通時間和管道編號排序。即使沒用上也要計入裝載時間。複查完成後
  立即報告，重播時可同時出現多個警報。每種開通時間表均經管道及街道模型驗證。

[CSV](crew-weather.csv) · `loaded` counts draws carrying a refill under
`policy`. `differentCrew` includes a switch to or from no refill.
`bothLower` and `bothHigher` use the existing tolerances of 10⁻⁸ m³
and 10⁻⁶ mm. Other draws include ties and opposing changes.
`equalPlan` gives each plan equal weight. `omitMin` and `omitMax`
drop a whole plan at a time. Values are rounded after aggregation.

[統計表](crew-weather.csv)中，`loaded` 為該策略攜帶補給的次數。
`differentCrew` 包括改為攜帶或不帶。`bothLower` 和 `bothHigher`
沿用 10⁻⁸ m³ 及 10⁻⁶ mm 的容差，其餘包括平手或變化方向相反。
`equalPlan` 為各方案等權，`omitMin` 與 `omitMax` 為逐一剔除整個
方案後的範圍。先彙總再四捨五入。

<a id="replay"></a>
## Replay / 重播

Run from `virtual-city`. The exporter checks the [loading controls](crew-loading.csv),
paired decisions and alarms, water balances and both public CSVs before
writing `.work/TIDE-crew-weather.html`. Open that file directly. Omit
`--demo` to verify only. The browser check needs the frontend test
dependencies and Chrome or Edge.

在 `virtual-city` 執行。匯出前會核對[裝載對照](crew-loading.csv)、
配對決策與警報、水量平衡及公開統計。直接開啟 `.work/TIDE-crew-weather.html`。
只驗證可省略 `--demo`。瀏覽器檢查需前端測試依賴及 Chrome 或 Edge。

```powershell
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_weather.py --demo
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_crew_weather.py
node tests/crew-weather.mjs
```
