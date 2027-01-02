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
| 650 mm | Together / 同步疏通 | 134.88 | 23.370 |
| 650 mm | Outlet first / 下游優先 | 134.25 | 23.397 |

With the narrower pipe, **5 of 15** storms have less total spill but more
spill at D11. Orange numbers count affected storms by inlet. Select the
bright inlets to change their downstream connections. Try **As ready**
to see why summing the orange numbers can overcount storms. Choose
**Original network** to restore the pipes while keeping the selected schedule.

使用較窄的出水管時，**15 場中有 5 場**總溢流量較少，但 D11 的溢流量較多。
橙色數字表示該井口溢流量增加的場數。點選亮色井口改變流向，再按「**就緒即開**」。
同一場可有多個井口增加，因此不可直接相加。按「**原管網**」會還原管道並保留疏通次序。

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
| 870 mm | As ready / 就緒即開 | 59 | 28 | 64 |
| 650 mm | As ready / 就緒即開 | 64 | 60 | 64 |

**Outlet first** reduced mean spill on every layout at both diameters.
With the smaller pipe, the only inlet where it increased spill by at least
0.01 m³ was D11. A lower citywide mean alone misses that tradeoff.

「**下游優先**」在兩種管徑的所有佈局均降低平均溢流量。使用較窄的出水管時，
此方案只有 D11 出現至少 0.01 m³ 的溢流增幅。只看全市平均值會忽略這項代價。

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

Run from `virtual-city` in PowerShell. Add `--json` to the last command to
print a fresh aggregate. 在 `virtual-city` 的 PowerShell 執行。最後一行可加上
`--json` 輸出重新計算的統計結果。

```powershell
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_crew_layouts.py
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_layouts.py
```
