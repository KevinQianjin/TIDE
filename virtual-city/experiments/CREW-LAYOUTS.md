# Does outlet capacity change the result? / 出水管徑會改變結果嗎？

Open `?lang=en&study=layouts` in the [source preview](../docs/RENDERER-STARTUP.md#drain-strategies),
or choose **Crew order → Try a different pipe layout**. Leave **Outlet first**
selected and switch the D11 outlet from **870 mm** to **650 mm**. On the
original layout the mean spill still falls when crews reopen downstream
pipes first. The mean peak street depth now rises.

在[原始碼預覽版](../docs/RENDERER-STARTUP.md#drain-strategies)開啟 `?study=layouts`，
或選「**疏通次序 → 試改管網佈局**」。保留「**下游優先**」，把 D11 出水管徑
從 **870 mm** 改為 **650 mm**。在原有佈局下，提早疏通下游仍能減少平均溢流量，
但平均積水峰值反而上升。

| D11 | Schedule / 次序 | Mean spill / 平均溢流量 (m³) | Mean peak / 平均積水峰值 (cm) |
| --- | --- | ---: | ---: |
| 870 mm | Together / 同步疏通 | 57.81 | 7.388 |
| 870 mm | Outlet first / 下游優先 | 56.73 | 7.308 |
| 870 mm | Capacity / 按容量 | 56.73 | 7.308 |
| 650 mm | Together / 同步疏通 | 134.88 | 23.370 |
| 650 mm | Outlet first / 下游優先 | 134.25 | 23.397 |
| 650 mm | Capacity / 按容量 | 134.14 | 23.209 |

With the narrower pipe, **5 of 15** storms have less total spill but more
spill at D11. Orange numbers count affected storms by inlet. Select the
bright inlets to change their downstream connections. Try **As ready**
to see why summing the orange numbers can overcount storms. Choose
**Original network** to restore the pipes and full repair while keeping the selected schedule.

使用較窄的出水管時，**15 場中有 5 場**總溢流量較少，但 D11 的溢流量較多。
橙色數字表示該井口溢流量增加的場數。點選亮色井口改變流向，再按「**就緒即開**」。
同一場可有多個井口增加，因此不可直接相加。按「**原管網**」會還原管道和完全疏通設定，並保留疏通次序。

## How often does the difference appear? / 多少種佈局出現差異？

Each cell below counts **layouts** out of 64 where at least one storm
got worse on that measure. Compare each plan with **Together** on the
**same layout and outlet size**. The same 15 storms are reused throughout.

下表各欄統計 64 種**佈局**中，至少一場出現該項增幅的佈局數。各方案與
**相同佈局和管徑**下的「**同步疏通**」比較。全部設定重用同一批 15 場暴雨。

| D11 | Schedule / 次序 | Higher peak / 峰值增加 | Higher total spill / 總溢流量增加 | More at any inlet / 個別井口增加 |
| --- | --- | ---: | ---: | ---: |
| 870 mm | Outlet first / 下游優先 | 0 | 0 | 0 |
| 650 mm | Outlet first / 下游優先 | 32 | 5 | 64 |
| 870 mm | Capacity / 按容量 | 0 | 0 | 0 |
| 650 mm | Capacity / 按容量 | 0 | 0 | 0 |
| 870 mm | As ready / 就緒即開 | 59 | 28 | 64 |
| 650 mm | As ready / 就緒即開 | 64 | 60 | 64 |

**Outlet first** reduced mean spill on every layout at both diameters.
With the smaller pipe, the only inlet where it increased spill by at least
0.01 m³ was D11. A lower citywide mean alone misses that tradeoff.

「**下游優先**」在兩種管徑的所有佈局均降低平均溢流量。使用較窄的出水管時，
此方案只有 D11 出現至少 0.01 m³ 的溢流增幅。只看全市平均值會忽略這項代價。

## Try the capacity check / 試用容量檢查

Choose **Capacity** with the 650 mm outlet, or use
`?lang=en&study=layouts&plan=capacity&outlet=650`. Only D11 reopens early
in this configuration. The bars compare the pipe's design rating with an
upper bound on incoming flow. The bound adds each immediate feeder's full
rating and local runoff at the simulator's maximum rain of 180 mm/h.
It describes how much could arrive at once. Actual flow varies over time.

A crew can reopen early if **every pipe downstream** can carry its own
inflow bound and any targeted downstream crews are ready. Otherwise it
waits for the group. A bottleneck can itself reopen early to drain stored
water. The rule uses the public network and planned crew times. It does
not read the storm, hidden losses, water levels or replay outcomes.

Try the 870 mm outlet, then redirect D06 to D07. This relieves D10 of an
incoming branch. D09 can now reopen early when targeted. Green rings mark
sites that reopened early in at least one storm.

**The comparison changes with the baseline.** Capacity lowers mean spill
against Together on every layout at both diameters. With the narrow outlet,
Outlet first still has a lower mean peak than Capacity on 43 of 64 layouts
and lower mean spill on 32. In the original layout, change only D06 to feed
D07 with the 650 mm outlet. Outlet first now has both lower averages but
increases local spill in two storms relative to Together. Capacity avoids
those increases here. We developed this rule after examining these storms.

使用 650 mm 出水管，選「**按容量**」，或開啟
`?study=layouts&plan=capacity&outlet=650`。此時只有 D11 提早開放。
圖條比較設計排水能力和流入量上限。把各條直接支管的滿流量加上模擬器
最高雨強每小時 180 毫米的本地徑流量，得出可能同時到達的水量上限。
實際流量隨時間變化。

只有當**沿途每段下游管道**均可承受各自的流入量上限，且下游目標的
疏通隊伍已就緒，才會提早開放，否則等候同步疏通。瓶頸管道本身仍可
提早開放以排走蓄水。規則只讀取公開管網及隊伍的預定時間，無須讀取
暴雨、隱藏堵塞程度、水位或重播結果。

切換至 870 mm 出水管，再把 D06 改接至 D07。D10 少了一條支管來水，
此時若 D09 是疏通目標，便可提早開放。綠圈標示至少一場曾提早疏通的井口。

**比較基準影響結論。**「按容量」在兩種管徑的所有佈局均比「同步疏通」
有較低的平均溢流量。但使用較窄的出水管時，64 種佈局中仍有 43 種採用
「下游優先」的平均峰值較「按容量」低，32 種的平均溢流量較低。
試以 650 mm 出水管配合原佈局，僅把 D06 改接至 D07。「下游優先」的
兩項平均值均較低，但有兩場個別井口的溢流量比「同步疏通」多。
「按容量」在這裏避免了這些增幅。此規則是觀察這批模擬結果後設計的。

## What if the outlet stays clogged? / 出水口仍然堵塞會怎樣？

Open `?lang=en&study=layouts&outlet=650&recovery=0`. Each bar compares the
selected schedule with **Together** at the same repair level. A bar above
zero means more mean spill. Try **Outlet first**, then **Capacity**.
The values below use the original connections and the 650 mm outlet.

開啟 `?study=layouts&outlet=650&recovery=0`。每欄與相同成效下的「**同步疏通**」
比較，高於零代表平均溢流量增加。先試「**下游優先**」，再選「**按容量**」。
下表採用原有連接和 650 mm 出水管。

| Lost capacity restored / 損失容量恢復比例 | Together / 同步疏通 (m³) | Outlet first / 下游優先 (m³) | Capacity / 按容量 (m³) | As ready / 就緒即開 (m³) |
| --- | ---: | ---: | ---: | ---: |
| 0% | 139.830 | 139.930 | 139.830 | 140.310 |
| 25% | 138.405 | 138.240 | 138.127 | 138.633 |
| 50% | 137.082 | 136.753 | 136.645 | 137.112 |
| 75% | 135.927 | 135.475 | 135.370 | 135.767 |
| 100% | 134.882 | 134.252 | 134.140 | 134.554 |

The percentage applies to the capacity **lost** at D11. If the original
blockage removed 14% of the rating, a half repair leaves 7% missing.
At 0% the outlet keeps carrying what it could before. We freeze every
crew schedule before setting this outcome. All other repairs succeed.
Changes apply on the first interval after the scheduled release.

With the narrow outlet and no recovery, **Outlet first** raises mean
spill in 24 of 64 layouts and increases total spill in at least one storm
in every layout. **Capacity** ties **Together** on every layout because
only D11 could open early and its flow never changes. At 870 mm, changing
the repair level leaves the spill and peak averages unchanged in this
sample. These are controlled tests on one grid with the same 15 storms.

百分比以 D11 **損失**的容量計算。若堵塞令排水能力下降 14%，恢復一半後仍少
7%。0% 表示維持原有排水能力。先固定各隊的疏通時間，再設定成效。其餘井口
均完全疏通。容量變化由預定疏通時刻後的首個時段生效。

在較窄出水管且未能恢復容量時，「**下游優先**」在 64 種佈局中有 24 種的
平均溢流量較高，所有佈局均有至少一場總溢流量增加。「**按容量**」只有 D11
可提早疏通，流量不變，故各佈局的結果均與「**同步疏通**」相同。在 870 mm
出水管下，改變成效並不影響這批模擬的平均溢流量和平均峰值。以上比較均採用
同一網格和相同的 15 場暴雨。

## Check on the other jet plans / 其餘高壓沖洗方案的核對

We also applied the same rule on the original connections to the remaining
240 recorded jet plans. We excluded the 15 storms above and the pump case.
Each comparison starts at the recorded dispatch time. We checked the
original 870 mm simultaneous peak against the published value in every case.

在原有佈局下，對餘下 240 個高壓沖洗方案採用相同規則，排除上述
15 場暴雨和抽水泵案例。每場從已記錄的派工時間開始比較，並逐場核對
870 mm 同步疏通方案的原有峰值是否符合已發佈數值。

| D11 | Schedule / 次序 | Mean spill / 平均溢流量 (m³) | Mean peak / 平均峰值 (cm) | Higher peak / 峰值增加場數 | Higher total / 總量增加場數 | Higher at an inlet / 單井增加場數 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 870 mm | Together / 同步疏通 | 34.465 | 5.277 | — | — | — |
| 870 mm | Outlet first / 下游優先 | 34.224 | 5.237 | 0 | 0 | 0 |
| 870 mm | Capacity / 按容量 | 34.224 | 5.237 | 0 | 0 | 0 |
| 650 mm | Together / 同步疏通 | 105.149 | 22.009 | — | — | — |
| 650 mm | Outlet first / 下游優先 | 104.782 | 21.953 | 23 | 21 | 24 |
| 650 mm | Capacity / 按容量 | 104.780 | 21.934 | 0 | 0 | 0 |

The table assumes full repairs. **58 of 240** plans target D11. To see
what happens when that crew fails, use the original connections with
**Capacity**, **870 mm** and **0%**. Scroll to **Separate check**. Mean
spill falls from 35.310 to 35.209 m³ against Together. Yet 3 storms
have a higher peak, 5 have more total spill and 5 have more spill at D11.
At 25% recovery one storm still has a higher peak. The original 15 storms
miss this failure mode because D11 never spills in those wide-outlet runs.

The rule plans against design ratings. It does not observe the actual
repair outcome. This [separate check](crew-other-jets.json) uses the
same recovery percentage and diameter for each paired comparison.
Changing an upstream connection hides these counts because the 240 plans
were tested only on the original connections. There is no guarantee for
other networks, different blockages or backwater.

上表假設完全疏通。240 個方案中有 **58 個**派隊疏通 D11。沿用原有連接，
選「**按容量**」、**870 mm** 和 **0%**，向下捲動至「**另行核對**」。
相對同步疏通，平均溢流量由 35.310 降至 35.209 m³，卻有 3 場峰值較高，
5 場總溢流量較多，5 場在 D11 溢流較多。恢復 25% 仍有一場峰值較高。
原來 15 場暴雨在較寬管徑下 D11 均沒有溢流，因此未能顯示這種情況。

方案按設計容量編排，沒有觀測實際疏通成效。[另行核對](crew-other-jets.json)
的各項比較均採用相同恢復比例和管徑。240 個方案只在原有連接下測試，
改變上游流向即隱藏相關場數。其他管網、堵塞情況或回水效應可能帶來不同結果。

## What stays fixed / 固定條件

- The [crew experiment](CREW-ORDER.md) supplies the recorded jet targets,
  inspection times, travel, setup and release rules. Use the original rain
  and zero added delay. Returning to **Crew order** restores its weather
  and delay settings.
- D01, D02, D04, D05, D06 and D08 can each drain to either of two adjacent
  intersections with a positive pipe slope. Enumerate every combination.
  D11 remains the sole outlet. The alternative diameter matches D10.
- Recalculate slope, storage, capacity and routing for each configuration.
  Start the pipes and streets dry at the onset of rain. Score the 30 minutes
  from the original wait decision, including existing street water and
  excluding earlier spill. Check pipe, surface and combined water balances.
- Count a local rise from 0.01 m³. Compare peak and total differences before
  rounding with tolerances of 0.0000001 cm and 0.00000001 m³ respectively.
  Per-inlet counts can overlap. The summary counts each storm once per measure.

- 沿用[疏通次序實驗](CREW-ORDER.md)的高壓沖洗目標、檢查時間、行程、準備時間及
  疏通規則。採用原降雨和零額外等候。返回「**疏通次序**」時恢復先前的降雨和等候設定。
- D01、D02、D04、D05、D06、D08 各可通往兩個相鄰且管道向下傾斜的路口，
  逐一測試所有組合。D11 保持為唯一出水口。較窄的管徑取自 D10。
- 每種設定重新計算坡度、蓄水量、排水能力和流向。從降雨開始時的乾燥管網和街道
  重播。由原定等待時刻起計算 30 分鐘，計入當時的路面積水，排除先前溢流。
  分別檢查管道、地面及整體水量平衡。
- 單井增幅至少 0.01 m³ 才計入。峰值和總量在四捨五入前比較，容差分別為
  0.0000001 cm 和 0.00000001 m³。不同井口可涉及同一場，摘要每項每場只計一次。

These are synthetic variants of one grid. The recorded plans are fixed
even though new pipes could change what an inspection observes. The
experiment does not test diagnosis on a new city or model backwater.
The browser reads [aggregate results](crew-layouts.json) without changing
the live simulation, policies or published scores.

所有佈局均來自同一合成網格。改動管道可能影響檢查讀數，本實驗仍固定原方案，
並未測試新城市的診斷能力或模擬回水效應。預覽版只讀取[統計結果](crew-layouts.json)，
不改動實時模擬、策略及已發佈的評分。

## Reproduce / 重播

Use `--check-inputs` for a quick check without storm replays. Both
aggregates record the service CSV digest, the hydraulic and terrain
source files and network definition (LF line endings), and the evaluated
runoff, rating, storage and routing tables (little-endian float64). A
changed table can therefore fail the check even when the CSV is identical.
The Pulse test verifies the public rain limit and local runoff conversion.

使用 `--check-inputs` 可快速核對輸入，無須重播暴雨。兩份統計檔均記錄服務
CSV、水力和地形程式、管網定義（統一 LF 換行）以及徑流、排水能力、蓄水和流向
數表（小端序 float64）的雜湊值。即使 CSV 不變，數表改動亦能被偵測。
另以 Pulse 測試核對雨強上限和本地徑流換算。

Run from `virtual-city` in PowerShell. The default replay checks all
five repair levels in the layout preview. Use `--other-jets` to check the
second aggregate. Add `--json` to either command to print its results.

在 `virtual-city` 的 PowerShell 執行。預設重播會核對五種成效下的佈局數據。
使用 `--other-jets` 另行核對餘下的高壓沖洗方案。兩項指令均可加上 `--json` 輸出統計結果。

```powershell
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_layouts.py --check-inputs
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_crew_layouts.py
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_layouts.py
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_layouts.py --other-jets
```
