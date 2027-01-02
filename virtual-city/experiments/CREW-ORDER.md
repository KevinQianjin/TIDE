# Which pipes reopen first? / 哪些井口先疏通？

In the [source preview](../docs/RENDERER-STARTUP.md#drain-strategies), open
**Crew order** from the timing chart or inlet map. The direct link
`?lang=en&study=crews` starts with the original rain and no extra delay.
Compare **Outlet first** with **As ready**. Both finish at the same time
as **Together** in each storm.

在[原始碼預覽版](../docs/RENDERER-STARTUP.md#drain-strategies)的派工時間圖或井口溢流圖
選「**疏通次序**」。以 `?study=crews` 直接開啟時採用原降雨和零額外等候。
比較「**下游優先**」和「**就緒即開**」。每場的最後完工時間均與「**同步疏通**」相同。

## Original rain / 原降雨

| Schedule / 次序 | First to last / 首次至最後疏通 (s) | Mean spill / 平均溢流量 (m³) | Mean peak / 平均積水峰值 (cm) | Largest local rise / 單井最大增幅 (m³) | Storms with a rise / 有井口增加的場數 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Together / 同步疏通 | 190–200 | 57.81 | 7.388 | 2.900 | 5 |
| Outlet first / 下游優先 | 165–200 | 56.73 | 7.308 | 1.474 | 5 |
| As ready / 就緒即開 | 140–200 | 55.63 | 7.280 | 5.436 | 5 |

**As ready** gives the lowest mean spill here. It also produces the
largest rise at a single inlet. The table measures local rises against
**no repair**. The note below it compares each alternative with **Together**.
With **As ready**, one storm has a higher street peak and five have more
spill at an inlet than with **Together**. No storm has more total spill.

Try **80 s** of extra delay. **Together** now matches no repair on both
means. **Outlet first** still lowers mean spill from 64.51 to 63.79 m³.
Some pipes reopen while rain is still falling.

「**就緒即開**」在此設定下平均溢流量最低，單井最大增幅也最高。
表內每個井口的增幅均以**不疏通**為基準。表下的說明則與**同步疏通**比較。
「**就緒即開**」有 1 場積水峰值較高，5 場有個別井口溢流量較多，
各場總溢流量均沒有增加。

試把額外等候調至 **80 秒**。「**同步疏通**」的兩項平均值與不疏通相同。
「**下游優先**」仍可在雨停前疏通部分井口，平均溢流量由 64.51 降至 63.79 m³。

## Fixed plans and different timings / 同一方案，不同疏通時間

We replay the [timing study](DISPATCH-DELAY.md)'s 15 synthetic storms
where the limited policy waited. The clock starts at that decision.
All plans complete the recorded inspections and send parallel jet crews
to the same 161 targets across the storms. Each crew needs its usual travel
and setup time. The step chart adds up completed repairs across storms.

- **Together** restores all targets in a storm when the last crew is ready.
- **Outlet first** lets targeted pipes within two steps of the outfall
  reopen early. D11 drains directly to the outfall. D07, D10 and D12 must
  wait for D11 if it is also a target. All other pipes follow **Together**.
- **As ready** restores each target when its own crew is ready.

Each restoration affects flow from the next second onward. The replay
carries pipe storage, flow and spill across changes, then solves street
depth over the joined history. It checks water balance, the pre-repair
history and final capacities. Each mean covers the next 30 minutes.
The [aggregate](crew-order.json) includes no individual storm records.

沿用[派工時間實驗](DISPATCH-DELAY.md)中限額檢查決定等待的 15 場模擬暴雨，
從決定等待時計時。各方案均完成已記錄的檢查，並由多隊人員同時出發，
高壓沖洗相同的合共 161 個目標。各隊須完成本身的行程和準備工作。
階梯圖累計各場已疏通的井口數目。

- **同步疏通**等最後一隊就緒後，才一次過恢復該場所有目標的排水。
- **下游優先**只讓距排水口兩段管道以內的目標提早開放。D11 直通排水口。
  若 D11 也是目標，D07、D10 和 D12 須等它就緒。其餘管道沿用同步疏通時間。
- **就緒即開**讓每隊在準備好後立即恢復各自目標的排水。

每次疏通從下一秒起影響流量。各階段沿用上一步的管內蓄水、流量和溢流量，
再用完整時序計算路面積水。程式檢查水量平衡、疏通前的狀態和最終排水能力。
平均值涵蓋其後 30 分鐘。[統計資料](crew-order.json)不含逐場記錄。

## Sensitivity and limits / 敏感度與限制

The largest local rise is the greatest positive spill difference for any
storm and inlet, or zero if none rose. Count a storm once if any inlet
rises by at least 0.01 m³. Total spill and peak comparisons use tolerances
of 0.00000001 m³ and 0.0000001 cm respectively, before display rounding.

Across 9 rain settings and 25 delays, **Outlet first** lowers mean spill
in 161 of 225 settings and ties in 64. No storm crosses any of the three
increase thresholds relative to **Together**. **As ready** lowers mean
spill in 183 settings. In 173 settings at least one storm has a local
increase relative to **Together**.

These settings reuse the same storms. We explored the outlet rule on
this sample. Real networks may require crews to isolate several pipes
together. The experiment leaves the city policy and published service
scores unchanged.

單井最大增幅取所有場次、井口中最大的正溢流差值，若沒有增加則為零。
只要一個井口增加至少 0.01 m³，該場便計一次。總溢流量與峰值分別採用
0.00000001 m³ 和 0.0000001 cm 的容差，先比較才四捨五入。

在 9 種降雨和 25 個等候時間組成的 225 種設定中，與「**同步疏通**」相比，
「**下游優先**」有 161 種的平均溢流量較低，64 種相同。各場的三項增幅
均未達上述判定標準。「**就緒即開**」有 183 種設定的平均溢流量較低，
但有 173 種設定至少一場出現個別井口溢流量增加。

所有設定重用同一批暴雨。下游優先規則也是用這批案例探索的。
實際管網可能需要同時隔離多條管道。本實驗不改動城市策略或已公布的服務評分。

## Other recorded repairs / 其餘已記錄的疏通案例

We kept the rule fixed and excluded the 15 storms above. Of the remaining
241 cases in the [service study](../reports/economy-service.csv), one used
a pump. We replayed all 240 jet plans once each, starting at the recorded
dispatch with the original rain and no extra delay. The replay checks both
the untreated and recorded post-repair peaks before comparing schedules.
The last three columns count storms with increases relative to **Together**.

固定規則後，排除上述 15 場。[服務研究](../reports/economy-service.csv)餘下
241 場有 1 場使用抽水泵。其餘 240 場高壓沖洗案例各重播一次，從已記錄的
派工時間開始，採用原降雨和零額外等候。重播先核對不疏通和原方案的積水峰值。
末三欄為相對「**同步疏通**」出現較高數值的場數。

| Schedule / 次序 | Timing changed / 時間改變 | Mean spill / 平均溢流量 (m³) | Mean peak / 平均峰值 (cm) | Higher peak / 峰值 | Higher total / 總溢流量 | Higher at any inlet / 個別井口 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Together / 同步疏通 | 0 | 34.46 | 5.277 | — | — | — |
| Outlet first / 下游優先 | 102 | 34.22 | 5.237 | 0 | 0 | 0 |
| As ready / 就緒即開 | 175 | 33.96 | 5.226 | 4 | 4 | 32 |

**Descriptive subsets.** The primary comparison above includes all 240
plans. Below, each rule uses the storms where it actually changed an
opening time. Together is restricted to those same storms. The subsets
differ, so use the full comparison to compare rules. The
[aggregate](crew-subsets.json) also gives the unchanged cases.

**描述性子組。** 上表以全部 240 個方案為主要比較。下表只計各規則實際改動
開放時間的暴雨，同步疏通亦限於相同場次。兩組場次不同，規則之間宜以上表比較。
[統計檔](crew-subsets.json)亦列出時間不變的場次。

| Rule / 規則 | Changed / 改動 | Unchanged / 不變 | Mean spill, Together → rule / 平均溢流量 (m³) | Mean peak, Together → rule / 平均峰值 (cm) |
| --- | ---: | ---: | ---: | ---: |
| Outlet first / 下游優先 | 102 | 138 | 30.277 → 29.710 | 5.837 → 5.743 |
| As ready / 就緒即開 | 175 | 65 | 35.073 → 34.384 | 5.602 → 5.533 |

The means include unchanged schedules. **Outlet first** avoided increases
relative to **Together** in this check. All schedules still had 51 storms
with a local rise relative to **no repair**. These additional cases share
the same simulated network. The [pipe layout experiment](CREW-LAYOUTS.md)
tests how a narrower outfall can reverse the result for peak street depth.

平均值包含時間不變的案例。這次「**下游優先**」與「**同步疏通**」相比沒有
增加，但各方案與**不疏通**相比仍有 51 場個別井口溢流增加。這批案例沿用
同一模擬管網。[管網佈局實驗](CREW-LAYOUTS.md)顯示較窄的出水管可令積水峰值的比較結果逆轉。

## Reproduce / 重播

From `virtual-city` in PowerShell, run the short tests, then the full replay.
The replay checks the timing and inlet studies and compares the result with
the preview. Add `--json` to print a fresh aggregate. The last command runs
the separate check on the remaining jet plans.

在 `virtual-city` 的 PowerShell 先執行測試，再作完整重播。程式核對派工時間與
各井口資料，再與預覽版比較。加上 `--json` 可輸出重新計算的統計資料。
最後一行另行核對餘下的高壓沖洗方案。

```powershell
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_crew_order.py
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_order.py
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_order.py --other-jets
```
