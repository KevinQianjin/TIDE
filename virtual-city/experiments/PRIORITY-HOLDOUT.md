# Does the priority rule transfer to unseen repairs? / 新派工單也適用嗎？

Under the west storm, **One strong alarm** sometimes reduces both spill
and peak street depth when a second pipe is partly blocked. If both
pipes lose 60% of capacity, the same rule leaves every repair time
unchanged. Try **Either higher**, then **Queue changed** in the
[viewer](#reproduce--重播). A zero in the first view can mean different
things in the second.

西側暴雨下，另一條管道部分堵塞時，「單一強警報」有時能同時降低
溢流量及街道最高水深。若兩條管道的排水能力均下降 60%，這項規則
會保留所有原有維修時間。在[檢視器](#reproduce--重播)中先選
「至少一項上升」，再選「隊列改動」，便可分辨零次上升的不同原因。

### West storm / 西側暴雨

Assume 35% capacity remains when choosing the carrier. The comparison
uses outfall first as the baseline and no extra delay limit. Means
include every draw. Each draw with either outcome higher counts once.

分配補給隊伍時假設剩餘排水能力為 35%，以出水口優先為基準，
不設額外延遲上限。平均值包括所有抽樣，至少一項上升只計一次。

| Rule / 規則 | Second loss / 另一管道損失 | Draws / 抽樣 | Changed / 改動 | Both lower / 同降 | Either higher / 至少一項上升 | Mean Δ m³ | Mean Δ mm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| One strong / 單一強警報 | 0% | 2,359,296 | 639 | 115 | 0 | −0.0003 | −0.0005 |
| One strong / 單一強警報 | 15% | 2,359,296 | 1,001,191 | 179,155 | 0 | −0.4925 | −0.7601 |
| One strong / 單一強警報 | 20% | 2,359,296 | 915,528 | 171,063 | 0 | −0.4711 | −0.7300 |
| One strong / 單一強警報 | 60% | 1,179,648 | 0 | 0 | 0 | 0 | 0 |
| Strongest / 最強警報 | 60% | 1,179,648 | 795,713 | 80,701 | 519,081 | +3.9947 | +15.9353 |

At 15% loss the selective rule can delay a repair by 85 s. Set the
limit to 60 s and the count with both measures lower drops from
179,155 to 131,719. No increase appeared in either measure in the
216 selective-rule comparisons in this challenge. Keep the
[earlier counterexample](CREW-PRIORITY.md) in mind. Plan 39 did
increase spill. Here one pipe always loses 60% and can be easy to
distinguish from a mildly restricted one. This synthetic exercise
does not establish safety or change live dispatch.

另一管道損失 15% 時，「單一強警報」最多可令維修延遲 85 秒。
將上限設為 60 秒，兩項同降的次數會由 179,155 降至 131,719。
在這組測試的 216 項「單一強警報」比較中，未觀察到任何一項上升。
但[先前反例](CREW-PRIORITY.md)中的方案 39 曾導致溢流量增加。
這次固定一條管道損失 60%，可能較容易與輕微堵塞分辨。這組合成
測試無法證明規則安全，也沒有改動實際派工。

## Separate check with two moderate restrictions / 兩處中度堵塞的獨立檢查

After seeing the zeros above, we tested a different case using the
outlet losses from plan 39. We reused the 12 unseen D10–D11 work orders,
set assigned pipes to 30% loss and used fresh noise keys starting at
200000. We used **One strong alarm**, uniform heavy rain, 35% assumed
remaining capacity and no delay limit for this comparison. The two
orientations share noise. Results below are separate from the CSV grid.

看到上表的零次上升後，我們採用方案 39 的出水口損失另作測試。
沿用 12 份新的 D10–D11 工單，已派工程的管道損失設為 30%，
雜訊識別碼由 200000 開始。使用單一強警報、全區強降雨、假設剩餘
排水能力為 35%，不設延遲上限。互換位置前後共用雜訊。下表的
獨立測試並未納入 CSV 表格。

| D10 loss | D11 loss | Draws / 抽樣 | Changed / 改動 | More spill / 溢流增加 | Per stream / 每組次數 | Mean Δ m³ |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 33% | 27% | 196,608 | 71 | 71 | 13–24 | +0.001596672 |
| 27% | 33% | 196,608 | 19,442 | 6,549 | 1,616–1,674 | +0.089449853 |

Spill increased in every stream in both orientations. Peak depth never
changed. The largest added delay was 75 s. The [regression test](../tests/test_priority_holdout.py)
recomputes both rows. Run the following command from `virtual-city`.

互換前後，每組雜訊都有溢流增加的情況。最高水深一直不變，
最長額外延遲為 75 秒。在 `virtual-city` 執行以下[回歸測試](../tests/test_priority_holdout.py)
可重算兩列結果。

```powershell
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_priority_holdout.py -k moderate_outlets
```

## Reproduce / 重播

Run from `virtual-city`. The quick preview reads [public results](priority-holdout.csv)
and writes `.work/TIDE-priority-holdout.html`. Open that file directly.
The full replay solves the hydraulics again, verifies the CSV and writes
the same viewer. The browser test needs the frontend test dependencies
and Chrome or Edge.

在 `virtual-city` 執行。快速預覽讀取[公開結果](priority-holdout.csv)，
直接開啟輸出的 `.work/TIDE-priority-holdout.html` 即可。完整重播會
重新進行水力模擬，核對 CSV，並產生同一個檢視器。瀏覽器測試需要
前端測試依賴及 Chrome 或 Edge。

```powershell
# Quick preview / 快速預覽
.\runtime\python\python.exe -I -B -X utf8 experiments\priority_holdout.py --preview

# Full replay and checks / 完整重播及檢查
.\runtime\python\python.exe -I -B -X utf8 experiments\priority_holdout.py --demo
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_priority_holdout.py
node tests/priority-holdout.mjs
```

## How the cases were chosen / 如何選取測試案例

- Start with 72 fresh work orders, 12 per pair among D09–D12. Exclude
  every original job set and every set formed by omitting one or two
  jobs from it. Choose inspections from the assigned jobs alone, with
  one earlier visit per job and the original inspection budget. Reserve
  each job set and its three possible sets of blocked pipes so they
  cannot recur under another order. None of the 216 blockage patterns
  appears among the earlier target sets. Sampling uses seed 22107,
  starting with the pairs that have fewest candidates.
- Assigned pipes and one inspected pipe lose 60% of capacity. The second
  inspected pipe loses 0%, 15%, 20% or 60%. Swap the two roles for
  unequal losses. Repeat each case under west, east and uniform heavy
  rain. We deliberately include moderate restrictions near the strong
  alarm threshold. The sample does not estimate their prevalence.
- Keep the [original decision rules](CREW-PRIORITY.md), alarm thresholds
  of 3.5 and 7, local forecasts, 10 s planned loading and 5 s actual
  loading. The forecast assumes 35%, 50% or 65% remaining capacity.
  The dispatcher sees the same readings for every rule. It never sees
  the true losses. A delay limit applies to each alarm individually.
- Each order has four fresh noise streams of 4,096 draws, using keys
  100000–100287. Reuse the noise within an order across storms, swapped
  locations and losses. Count each draw with more spill or higher peak
  depth once, even if both increase. Overall means and proportions include
  unchanged draws. The stream range uses the same denominator for each
  stream. It describes sensor variability on fixed cases only.

- 在 D09 至 D12 的六種配對中各抽取 12 份新派工單，共 72 份。
  排除先前的工單及其漏派一項或兩項工程的版本。只根據已派工程
  決定複查位置，每項工程先檢查一次，沿用原有預算。每份工單和
  三種可能的堵塞位置組合只分配給同一案例。全部 216 種堵塞組合
  均未出現在原有目標之中。抽樣種子為 22107，先選候選數最少的配對。
- 已派工程和其中一條受檢管的排水能力下降 60%。另一條受檢管下降
  0%、15%、20% 或 60%。損失不同時互換兩管位置。在西側、東側
  及全區強降雨下重播。特意選用接近強警報門檻的中度堵塞，
  因此無法以此樣本估算實際發生率。
- 沿用[原來規則](CREW-PRIORITY.md)、3.5 及 7 分的警報門檻和各區
  雨量預測。預計裝載需時 10 秒，實際為 5 秒。假設剩餘排水能力為
  35%、50% 或 65%。所有規則接收相同讀數，派工時無法得知實際損失。
  每處警報各自受延遲上限約束。
- 每份工單用四組新雜訊，每組抽樣 4,096 次，識別碼為 100000 至
  100287。同一工單在不同降雨、位置和損失下共用雜訊。溢流量或
  最高水深上升便計一次，兩者同升亦只計一次。整體平均值和比例
  包括無變化的抽樣。各組的分母一致，次數範圍只反映固定案例下
  感測器雜訊帶來的差異。
