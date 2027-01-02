# Should crews wait for a recheck? / 隊伍應該等待複查嗎？

Rechecking downstream pipes helped most when the inspection ran **while
the original crews were travelling**. After an alarm, keeping their
original reopening times and revising the schedule gave different tradeoffs.
Try these two examples in the [offline viewer](#replay) under combined stress.

原有隊伍在途中時同步複查下游管道，在本模擬中最有利。收到警報後，保留
原定重開時間與重新排程各有取捨。在[離線重播](#replay)用雙重壓力比較下列兩例。

| Plan and alarm / 方案及警報 | Reopening change / 重開時間 | Spill / 溢流量 (m³) | Peak / 最高水深 (mm) |
| --- | --- | ---: | ---: |
| 126 · D09 | Hold D05 until 100 s / D05 等至 100 秒 | 176.124 | 158.72 |
| 126 · D09 | Keep D05 at 55 s / D05 仍於 55 秒重開 | 173.249 | 147.69 |
| 250 · D10 | Hold D09 until 75 s / D09 等至 75 秒 | 187.104 | 129.03 |
| 250 · D10 | Keep D09 at 50 s / D09 仍於 50 秒重開 | 189.296 | 180.97 |

In **Less spill, deeper water**, the D09 repair finishes at 70 s either
way. Delaying D05 adds 4.312 m³ at that inlet compared with no recheck.
In **When waiting helps**, D10 stays restricted until 75 s. Reopening
D09 at 50 s sends water there before the additional crew finishes.
Select a row to see all changed times, including D01 in plan 250.

選「總量減少，水深增加」，兩種安排都在第 70 秒疏通 D09。延遲重開 D05
使該井比不複查多溢流 4.312 立方米。選「等候有利」，D10 到第 75 秒才
疏通。第 50 秒重開 D09 會在額外隊伍完工前向 D10 排水。選擇表格內的
時間表可查看所有變動，包括方案 250 的 D01。

## Who gets a check? / 哪些位置需要複查？

Begin with [the missed-clog orders](MISSED-CLOGS.md) plus their complete
counterparts. Use **Path** to find upstream jobs that could reopen before
the last crew finishes. Inspect every distinct pipe downstream of these
jobs once. Only the work order and public design determine the routes.
Prior visits count against the budget. The simulation classifies the
omission *after* choosing sites.

沿用[漏派研究](MISSED-CLOGS.md)的派工單，另加入完整派工單作對照。
按沿途等候規則找出可提早重開的上游管道，沿途每段下游管道各查一次。
只按派工單與公開設計選點，已用巡查次數計入預算。選點後才按實際漏派
位置分組。

| Work order / 派工單 | Orders checked / 複查方案 | Checks / 複查次數 | Unnecessary jobs across all draws per load / 每種負荷下全部抽樣的多餘工程 |
| --- | ---: | ---: | ---: |
| Complete / 齊全 | 99 | 138 | 124 |
| Omission elsewhere / 漏派處在路線外 | 227 | 298 | 280 |
| Omission on route / 漏派處在路線上 | 79 | 134 | 64 |

Another 141 complete orders and 350 omissions need no check. Removing the
only job leaves 64 cases with no crew. The 79 on-route omissions come from
56 original plans. Under the recorded losses, the meter flagged the missed
site in 230,102 of 323,584 on-route draws. At 60% loss it flagged all
323,584. The repeated noise draws share the same underlying storms.

另有 141 份完整派工單及 350 次漏派無須複查，64 次漏派後沒有工程。
路線上的 79 次漏派來自 56 個原方案。原有堵塞程度下，323,584 次抽樣中
有 230,102 次找出漏派處。損失 60% 排水能力時全部找出。重複的雜訊抽樣
沿用相同暴雨。

## Effect of waiting / 等候的影響

Mean changes against **Path without rechecking**, conditional on the missed
pipe being on the checked route. Each cell shows spill in m³ / peak depth
in mm. Negative values indicate reductions. Each order has equal weight.

只計漏派處位於複查路線上的個案，與沿途等候但不複查比較。每格為平均
溢流量變化（立方米）及最高水深變化（毫米），負數為減少。各派工單等權。

| Conditions / 條件 | Delay only / 只延遲 | Check first / 先複查 | In transit, revise / 途中複查並改期 | In transit, keep / 途中複查並保留原時間 |
| --- | ---: | ---: | ---: | ---: |
| Recorded / 原有 | +0.563 / +0.518 | +0.814 / +0.660 | +0.292 / +0.108 | 0 / 0 |
| Uniform rain / 均勻降雨 | +1.099 / +0.772 | +0.068 / +1.103 | −1.046 / +0.290 | −1.552 / 0 |
| 60% loss / 損失 60% | +2.094 / +1.294 | −2.332 / −2.330 | −4.881 / −4.199 | −6.206 / −5.297 |
| Both / 雙重壓力 | +3.272 / +0.349 | −25.503 / −34.509 | −30.848 / −37.057 | −32.391 / −34.649 |

With both overrides, keeping the original times saved another 1.543 m³
on average relative to revising them, but peak depth averaged 2.408 mm
higher. It lowered peaks by at least 1 mm in 102,414 draws and raised
them by at least 1 mm in 86,016. For the 99 complete orders, waiting
to dispatch increased spill in every combined-stress draw. A recheck
can consume time and credits even when there is nothing to find.

雙重壓力下，保留原時間相較重新排程，平均再少溢流 1.543 立方米，平均
最高水深則增加 2.408 毫米。其中 102,414 次抽樣的最高水深減少至少
1 毫米，86,016 次增加至少 1 毫米。99 份完整派工單在雙重壓力下先複查
再出發，每次抽樣都增加溢流。沒有漏派時，複查仍會消耗時間及點數。

## Assumptions / 假設

- One inspector works sequentially, taking 10 s and 3.4 credits per
  check. The original district visit, local visits and rechecks fit the
  15-visit and 51.2-credit limits and the three-visit limit per site.
  Each alarm sends an additional jet crew costing 2 service units.
  No budget is transferred between inspections and repairs.
- Recompute isolated standard drawdown on the two-outfall pipes at 80%
  initial fill. Sample at 3, 6 and 10 s. Use independent Gaussian noise
  with standard deviation 3.2% of the clean 10 s drop, at least 1 mm.
  Round to 0.1 mm and use the service verification score threshold of 3.5.
  The noise stream uses seed 2027 and plan ID, paired by site across
  loads and orders. Evaluate 4,096 draws per order and simulate each
  distinct release schedule once per storm and load.
- **Delay only** holds the original order for the inspection duration.
  **Check first** dispatches the revised order after all readings.
  **Check in transit** starts the original crews immediately and applies
  Path to the revised crew times. **Keep original times** adds the new
  crews without moving existing releases. Both start extra crews after
  all checks. The shortest gap to the first ready crew was 15 s.
- Use the same [two-outfall grid](CREW-OUTFALLS.md), 30-minute scoring
  window and thresholds. Uniform rain is 180 mm/h for 480 s. The loss
  override covers every original job. This is an offline sensitivity
  study with available extra crews and successful jets. It changes no
  live observer, solver or published benchmark. It cannot estimate how
  often actual orders are incomplete.

一名巡查員順序複查，每處 10 秒、3.4 點，連原有巡查不超過 15 次、
51.2 點及每處 3 次。每個警報另派一隊沖洗，工程費用為 2。按雙出水口
管道重新計算獨立降水測試，初始水深為管徑的 80%，於第 3、6、10 秒
取樣。高斯雜訊標準差為暢通時 10 秒降幅的 3.2%，最低 1 毫米。讀數取至
0.1 毫米，警報門檻為 3.5。各方案按種子 2027 及方案編號產生 4,096 組
雜訊，同一位置在不同條件下配對。只延遲組按複查時間等候，先複查組
等全部讀數才派工。途中複查的兩組都立即派出原有隊伍，複查完成才
增派隊伍，並比較更新及保留重開時間。最早準備好的隊伍仍有 15 秒餘裕。
沿用雙出水口管網及 30 分鐘評估。均勻降雨為首 480 秒每小時 180 毫米。
堵塞測試涵蓋所有原工程位置。假設可增派隊伍且沖洗成功。離線實驗
不變更實時觀測、求解器和已發佈的基準，亦不能推算實際漏派率。

## Late reports and limited crews / 報告延遲與隊伍限制

The [extended replay](#replay) adds two controls to the same timeline.
Try **When waiting helps**, choose **Check in transit**, and change the
report delay from 0 to 60 seconds. In plan 250 the D10 test takes 10 s.
With a prompt report and a reserve crew, D09 waits until D10 opens at
75 s. With the delay, D09 has opened at 50 s and D01 at 70 s by the
time the report arrives. Neither can be closed retroactively. D10 now
opens at 135 s and the simulated peak rises from 129.03 to 239.13 mm.

在[延伸重播](#replay)選「等候有利」及「途中複查」，將報告延遲由 0 調至
60 秒。方案 250 的 D10 複查需時 10 秒。如有後備隊伍並即時收到報告，
D09 會等到 D10 於第 75 秒重開。若延遲 60 秒，收到報告時 D09 已於第
50 秒重開，D01 也在第 70 秒重開，不能追溯更改。D10 於第 135 秒才重開，
模擬最高水深由 129.03 增至 239.13 毫米。

### Which schedule reduces the peak? / 哪種安排能降低最高水深？

Mean changes from **No recheck** for the 79 on-route omissions under
combined stress. Each cell shows city spill in m³ / peak depth in mm.
Both policies send the original crews immediately.

雙重壓力下，79 次漏派處在複查路線上的個案，兩組均立即派出原有隊伍。
各格為相對不複查的全城溢流量（立方米）及最高水深（毫米）平均變化。

| Report lag after checks / 複查後延遲 | Reserve, revise / 後備改期 | Reserve, keep / 後備保留 | Remote gates, revise / 遙控改期 | Remote gates, keep / 遙控保留 |
| --- | ---: | ---: | ---: | ---: |
| 0 s | −30.848 / −37.057 | −32.391 / −34.649 | −15.357 / −27.739 | −19.740 / −17.662 |
| 30 s | −23.786 / −32.615 | −26.089 / −24.823 | −15.317 / −27.375 | −19.740 / −17.662 |
| 60 s | −12.717 / −14.274 | −18.569 / −16.595 | −11.288 / −12.741 | −17.201 / −15.517 |
| 120 s | −5.458 / −4.424 | −5.458 / −4.424 | −5.366 / −4.351 | −5.366 / −4.351 |

At 30 s, revising the schedule lowers the mean peak more. At 60 s, keeping
the original times does. This is a comparison at sampled delays. It does
not locate a universal threshold. At 120 s, all original jobs have opened.
The rounded means conceal small differences in new jobs when a second
alarm holds a newly assigned feeder. With reserve crews this changed total
spill in 14 of 323,584 on-route draws under combined stress.

報告延遲 30 秒時，重新排程較能減低平均最高水深。延遲 60 秒時則以保留
原時間較佳。這是指定延遲的比較，不能推算通用界線。延遲 120 秒時，所有
原工程已重開，但第二個警報仍可延遲新增的上游工程。表內平均值經取整後
相同，雙重壓力及有後備隊伍下，323,584 次路線內抽樣中仍有 14 次總量不同。

### Who can leave the gate? / 哪一隊可以離開閘門？

Select **No crew can leave** or open the extended replay with `#staffed`.
In plan 250, holding D01 and D09 until D10 opens would leave nobody to
repair D10. With **Staffed gates**, D09 opens at 50 s and D01 at 70 s as
scheduled. The D09 crew returns to the depot and opens D10 at 125 s.
Switch to **Remote gates**. Now that crew can leave a closed gate, all
three pipes open at 125 s and simulated peak depth falls from 234.46 to
141.69 mm. This comparison assumes identical rain and alarms.

Under combined stress, **Check in transit** with staffed gates kept the
original schedule to avoid tying up all crews in 57,365 of 323,584
on-route draws (17.73%) with immediate reports. This happened in 26 of
79 orders. At 60 s it affected 20,480 draws in 5 orders. Repeated sensor
draws on the same synthetic orders do not estimate field frequency.

選「無隊伍可離開」，或在延伸重播網址末加上 `#staffed`。方案 250 中，
若 D01 和 D09 均等 D10 重開，就沒有隊伍能去修復 D10。「留守閘門」下，
D09 及 D01 按原定時間分別於第 50 及 70 秒重開。D09 隊伍返回基地後出發，
於第 125 秒重開 D10。改選「遙控閘門」，隊伍可在開閘前離開，三條管道
均於第 125 秒重開。在相同降雨及警報下，模擬最高水深由 234.46 降至
141.69 毫米。

在雙重壓力、途中複查、留守閘門並立即收到報告時，路線內 323,584 次抽樣中
有 57,365 次（17.73%）須保留原定開閘時間，涉及 79 張派工單中的 26 張。
延遲 60 秒時則有 20,480 次，涉及 5 張派工單。這是同一批合成派工單的
重複感測抽樣，無法推算實際發生率。

### Replay rules / 重播規則

- The inspector takes exactly the same readings. Add communication time
  **after** the last check. An opening due on or before that tick stands.
  Delay only and Check first wait for the full report time.
- **Reserve crews** can leave the west entrance as soon as the report
  arrives. **Remote gates** (`reuse`) and **Staffed gates** (`onsite`)
  use only the original crews. A remote crew can leave after finishing
  its repair. An on-site crew must also open its gate. Return travel uses
  the original straight-line speed of 5 m/s, rounded up to 5 s. Each
  new job then incurs the full jet travel and setup time.
- For multiple alarms, assign the site with fewer downstream links first,
  then lower pipe ID. Use the earliest available crew and include the
  return trip before assigning it again. An unnecessary job takes real
  crew time even when its pipe is already clear.
- At report time, check the entire revised order before dispatching extra
  jobs. If every remaining crew would be waiting for another job to finish,
  keep the original openings and serve all alarms as crews return. For
  **Check first**, those openings already include the report delay.
  `fallbackTrials` counts these cases for `serial` and `overlap` only.
- The [aggregate CSV](crew-limits.csv) uses one row per load, delay,
  staffing assumption, work-order group and comparison. All changes
  are relative to Path without checks except `addOnlyVsOverlap`, which
  compares keeping with revising times. Trial counts include repeat noise
  draws. The original order is fixed. This test varies staffing for
  follow-up work only.

複查讀數保持不變，最後一次複查後才加入通訊延遲。報告送達時或之前重開
的管道維持原安排。「只延遲」和「先複查」等到收到報告才派工。後備隊伍
可即時從西面入口出發。「遙控閘門」及「留守閘門」只用原隊伍，前者
完工即可離開，後者須先開閘。以每秒 5 米沿直線返回入口，需時向上取至
5 秒。每項新增工程均計入完整行程及準備時間。多個警報先處理
下游段數最少者，同等則按管道編號由小至大，派最早可用的隊伍。誤報也
佔用隊伍。收到報告時先檢查整份新安排。若所有隊伍均須留守等候其他
工程完成，則按原定時間開閘，隊伍返回後處理所有警報。「先複查」的
原定時間已計入報告延遲。`fallbackTrials` 只統計 `serial` 及 `overlap`
因此保留時間的次數。[統計表](crew-limits.csv)按負荷、延遲、隊伍、派工組別及比較
方式分列，次數包括重複雜訊抽樣。除 `addOnlyVsOverlap` 比較保留與
重新排程外，均與不複查比較。隊伍限制只適用於後續工作。

<a id="replay"></a>
## Replay / 重播

Run from `virtual-city`. The last command verifies [the aggregate](crew-rechecks.json)
and writes `.work/TIDE-rechecks.html` for offline use. Omit `--demo` to verify
without writing a viewer. Keep generated trials local.

在 `virtual-city` 執行。最後一行核對[公開統計](crew-rechecks.json)，產生
`.work/TIDE-rechecks.html` 供離線開啟。只需驗證可省略 `--demo`。重播檔只留在本機。

```powershell
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_rechecks.py --check-inputs
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_crew_rechecks.py
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_rechecks.py --demo
```

With frontend test dependencies and Chrome or Edge, run `node tests/crew-rechecks.mjs`
to check the viewer offline. 已安裝前端測試依賴及 Chrome 或 Edge 時，
可用同一指令離線檢查介面。

For the extended viewer, run the following from the same directory.
The first command also checks the immediate-report results against the
original aggregate. Open `.work/TIDE-crew-limits.html` directly.
The browser check is optional.

在同一目錄執行以下指令以建立延伸重播。第一行亦會核對原有即時報告
結果。直接開啟 `.work/TIDE-crew-limits.html`。瀏覽器檢查可按需要執行。

```powershell
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_limits.py --demo
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_crew_limits.py
node tests/crew-rechecks.mjs --limits
```
