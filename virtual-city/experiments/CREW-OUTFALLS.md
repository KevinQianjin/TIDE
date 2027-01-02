# When should a feeder reopen? / 何時重開上游管道？

On a network with two outfalls, waiting for the outlet crew alone can
miss a blockage between the crew and the sea. This offline experiment
changes the pipes and keeps the [recorded jet jobs](CREW-LAYOUTS.md).
The live solver, dispatch policy and published scores stay unchanged.

管網有兩個出水口時，只等出水口的隊伍，可能忽略中途仍然堵塞的管道。
這項離線實驗改動管網，沿用[原有的高壓沖洗任務](CREW-LAYOUTS.md)，
不改動實時模擬、派工策略或已發佈的分數。

## Follow the water / 追蹤水流

In the stress replay of plan 55, D05 feeds D09, which drains through D10.
The D09 job finishes at 50 seconds but restores no capacity. Neither
outlet has a job. Opening D05 at 55 seconds instead of 100 moves 4.312 m³
of spill from D05 to D09. The city total stays at 196.233 m³ while the
peak street depth rises from 133.47 to 139.98 mm. Waiting for the group
at D05 removes that increase. D09 can still reopen at 50 seconds.

| D09 outcome / D09 成效 | Together / 同步 (m³) | Basin / 按分區 (m³) | Path / 沿途等候 (m³) |
| --- | ---: | ---: | ---: |
| Successful / 成功 | 172.041 | 163.880 | 168.192 |
| Failed / 失敗 | 196.233 | 196.233 | 196.233 |

在方案 55 的壓力測試中，D05 經 D09 流向 D10。D09 的隊伍在第 50 秒完工，
卻未能恢復排水能力。兩個出水口都無須施工。若把 D05 從第 100 秒提早至
第 55 秒重開，就有 4.312 m³ 溢流從 D05 轉移到 D09。全市溢流總量仍為
196.233 m³，街道積水峰值卻從 133.47 升至 139.98 毫米。D05 等到同步時間
才重開可消除此增幅，D09 仍可在第 50 秒重開。

## Release rules / 重開規則

All schedules fix their times before any repair outcome is known.

- **Together** opens all jobs at the last crew's completion time.
- **Capacity** uses [the existing design check](CREW-LAYOUTS.md).
  A job can open early only when downstream crews are ready and every
  downstream pipe can accept its rated feeders plus maximum local runoff.
- **Basin** starts with Capacity. If a job's own outlet has work, hold the
  job until Together. The outlet itself keeps its Capacity time.
- **Path** starts with Capacity. Hold a job until Together if any pipe
  strictly downstream has work, including an intermediate repair. A crew
  never waits for a job in the other basin under this additional rule.

各方案均在得知疏通成效前決定重開時間。**同步**等最後一隊完工。
**按容量**須等下游隊伍就緒，並確認沿途每段管道均能承受直接支管的
滿流量與本地最大徑流。**按分區**在按容量的基礎上，若所屬出水口要施工，
該區上游任務便等到同步時間，出水口本身維持按容量的時間。
**沿途等候**則在按容量的基礎上，只要沿途任何下游管道要施工就等到
同步時間，包括中途的管道。另一區的工程不會觸發這項額外等候規則。

## Paired results / 配對結果

Across the recorded rain and losses, none of these schedules exceeded
Together on the three measures below, even with one failed job. Under
stress, Capacity still saved the most mean spill when all jobs succeeded.
The cost of waiting appears in that first comparison.

| All jobs succeed / 全部成功 | Together | Capacity | Basin | Path |
| --- | ---: | ---: | ---: | ---: |
| Recorded mean spill / 原有平均溢流量 (m³) | 30.456 | 30.209 | 30.307 | 30.337 |
| Stress mean spill / 壓力測試平均溢流量 (m³) | 182.352 | 178.471 | 179.318 | 179.549 |

The next table counts **stress trials** exceeding Together, paired
by plan and failed job. Each trial can count once per measure. The
last column counts distinct plans with any increase across those jobs.

| Failed job / 失敗位置 | Rule / 規則 | Higher peak / 峰值增加 | More spill / 總量增加 | More at any inlet / 單井增加 | Plans affected / 受影響方案 |
| --- | --- | ---: | ---: | ---: | ---: |
| Outlet / 出水口 | Capacity | 35 | 5 | 61 | 45 |
| Outlet / 出水口 | Basin | 0 | 0 | 0 | 0 |
| Outlet / 出水口 | Path | 0 | 0 | 0 | 0 |
| Upstream / 上游 | Capacity | 3 | 0 | 31 | 27 |
| Upstream / 上游 | Basin | 3 | 0 | 16 | 16 |
| Upstream / 上游 | Path | 0 | 0 | 0 | 0 |

沿用原有降雨與堵塞程度時，即使有一項疏通失敗，三種提早重開規則在
上述指標均未高於同步方案。壓力測試中，全部成功時按容量的平均溢流量
仍最低。上表以相同方案及同一項失敗任務配對，每場測試每項指標只計
一次。最後一欄把有任何增幅的方案去重，同一方案可涉及多項失敗測試。

## When two jobs fail / 同時有兩項疏通失敗

**A single failure can hide a spill increase.** In plan 87 under stress,
Capacity beats Together on total spill when either outlet job fails on
its own. When both fail, the change flips sign. Each row uses a fresh
Together control with exactly the same restrictions left in place.

| Failed jobs / 失敗任務 | Together (m³) | Capacity (m³) | Difference / 差額 (m³) |
| --- | ---: | ---: | ---: |
| None / 無 | 169.243 | 159.387 | −9.856 |
| D10 | 210.615 | 210.439 | −0.177 |
| D11 | 193.297 | 183.974 | −9.323 |
| D10 + D11 | 234.670 | 235.026 | +0.356 |

The two pipe basins export independently. In this example the change
with both failures equals the two single-failure changes added together
minus the no-failure change, before rounding. The signs can flip even
when there is no transfer between pipe basins. Street water shares a
surface, so the same arithmetic need not hold for peak depth.

在壓力測試的方案 87 中，若只有 D10 或 D11 疏通失敗，按容量重開的總溢流量
均低於同步方案。兩項同時失敗時，反而增加 0.356 m³。每列均與相同失敗
情況下的同步方案配對。兩區管網獨立排水。此例在四捨五入前，雙重失敗的
差額等於兩個單項失敗差額之和減去全部成功的差額。即使兩區管道之間沒有
水流交換，差額仍可由負轉正。路面水可以跨區流動，積水峰值未必遵循這個關係。

We tested each unordered pair once per plan. Of 240 plans, 176 have
at least two jobs. They contribute 1,380 pairs per load. A plan with
many jobs contributes more pairs. The recorded load produced no increases
above the study thresholds. The table below counts **stress pairs**.
The last column counts higher totals where neither single failure on its
own exceeded its matched control.

| Rule / 規則 | Early success / 有提早成功任務 | Higher peak / 峰值增加 | ≥1 mm higher / 增幅至少 1 mm | More spill / 總量增加 | Local rise / 單井增加 | More spill only as pair / 僅雙重失敗時總量增加 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Capacity | 1,217 | 149 | 144 | 19 | 466 | 12 |
| Basin | 1,176 | 3 | 1 | 0 | 63 | 0 |
| Path | 1,165 | 0 | 0 | 0 | 0 | 0 |

Path had a successful early job in 1,165 pairs. In the remaining 215,
no early release could change the flow. Under stress, Path reduced mean
spill by 3.123 m³ per pair versus 6.247 m³ for Capacity. All 12 new total
increases occurred under Capacity. Four came from 388 pairs along one
flow path, none from 244 pairs on separate branches of the same basin,
and eight from 748 pairs in different basins. No higher peak appeared
only in a pair.

Uniform stress can make different records identical. Counting each
dispatch time, target set and failed pair once leaves 1,233 trials.
All 12 new total increases remain. The [aggregate](crew-outfalls.json)
keeps this sensitivity check under `pairs.uniqueStress`. The main
comparison weights each recorded pair equally.

240 個方案中有 176 個至少包含兩項任務。每個方案內，每對任務只測一次，
每組負荷共 1,380 對。任務越多，配對越多。原有負荷下，各項增幅均未超過
門檻。上表為壓力測試結果，最後一欄只計兩項各自失敗均沒有令總溢流量
增加、但同時失敗卻令總量增加的配對。沿途等候有 1,165 對仍有提早重開
且成功的任務，餘下 215 對提早重開無法改變流量。相對同步重開，沿途等候
平均減少 3.123 m³，按容量則減少 6.247 m³。

12 對新增總量增幅均來自按容量。其中同一路徑有 4 對（共 388 對），
同一出水口不同支線有 0 對（共 244 對），不同出水口有 8 對（共 748 對）。
沒有只在雙重失敗才出現的峰值增幅。統一負荷後，部分記錄的條件完全相同。
按派工時間、目標集合及失敗任務配對去重後剩下 1,233 對，仍有上述 12 對。
統計檔的 `pairs.uniqueStress` 保留去重結果，主要比較仍以每個記錄配對等權計算。

## Scope / 範圍

- Redirect D10 south to a new outfall at (−35, 109) with the same depth
  of 3.16 m as the original. Retain D11. Widen D09 and D12 from 510 to
  600 mm so their feeders can qualify for early release. Both basins
  share the street grid. There is no backwater or return flow to pipes.
- Use the 240 other jet plans, without the 15 original waits. Keep dispatch
  times and targets fixed. Do not rerun diagnosis. Stress reuses the same
  plans with uniform 180 mm/h rain for the first 480 seconds and 60% capacity
  loss at each target. It varies rain and losses together.
- For each load, run every plan once with full repairs and fail each
  targeted job in turn, leaving its original restriction in place.
  There are 108 outlet failures from 88 plans and 612 upstream failures
  from 235 plans. A plan can appear in both groups. We weight each failed
  job equally in the single-failure comparison. The two-failure comparison
  replays every pair separately, keeping all other repairs successful.
- Start dry. Score the 30 minutes after dispatch including existing street
  water and excluding earlier spill. Use the same thresholds as [Pipe
  layouts](CREW-LAYOUTS.md). Peak and total increases must exceed
  0.0000001 cm and 0.00000001 m³. A local increase starts at 0.01 m³.

These repeats on one synthetic grid provide no real-world failure rates.
The test assumes all clogs are targeted and at most two jobs fail. It
does not establish that waiting along the path will always prevent harm.

D10 向南改接至座標 (−35, 109) 的新出水口，深度與原有出水口同為
3.16 米，保留 D11。D09 和 D12 從 510 加寬至 600 毫米，讓上游可符合
提早重開條件。兩區共用街道網格，不模擬回水或路面水流回管網。

沿用另外 240 個沖洗方案，排除原有的 15 場等待。派工時間與目標不變，
不重新診斷。壓力測試同時改動雨量和堵塞程度，首 480 秒全城每小時
180 毫米，每個目標損失 60% 排水能力。每組先重播全部成功，再逐項
令一個目標保留原堵塞。88 個方案涉及 108 次出水口失敗，235 個方案
涉及 612 次上游失敗，兩組可重疊。每個失敗任務權重相同，任務較多
的方案佔比較大。從乾燥狀態起算，評估派工後 30 分鐘，計入原有街道
積水但不計此前溢流。峰值和總量增幅須超過 0.0000001 厘米及
0.00000001 m³，單井增幅至少 0.01 m³。所有堵塞均有派工，每次最多
兩項失敗，其餘任務均成功。這些合成測試不能推算現實失敗率，亦不保證
沿途等候必定有效。

## Replay / 重播

Run from `virtual-city`. Check [the aggregate](crew-outfalls.json) with
the last command. `--check-inputs` skips simulation. Add `--json` to the
replay to print the results instead of comparing them.

在 `virtual-city` 執行。第一項只核對輸入，最後一項重播並比對統計檔。
在重播指令加上 `--json` 可直接輸出結果。

```powershell
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_outfalls.py --check-inputs
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_crew_outfalls.py
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_outfalls.py
```
