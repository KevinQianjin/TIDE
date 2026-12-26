# 早期全港基線 · Historical Hong Kong baseline

> 本頁保留早期全港模型的驗證數值與開發步驟。新版入口、量測及評分見 [TIDE Adaptive](ADAPTIVE.md)。
> This historical baseline predates the blind challenge. See [current methods and scores](ADAPTIVE.md).

[主頁](../README.md) · [English](../README.en.md) · [資料與假設 / Sources](SOURCES.md) · [各區 / Districts](DISTRICTS.md)

**結論。** 18 區可同輪操作，兩個系統都已完成 96 點壓力測試。以下診斷分數只量度虛擬設備在合成故障上的辨識能力。水力求解另行評估，獨立 SWMM 模型未達 0.1% 的連續性要求。

**Scope.** Both systems passed a simultaneous 18-district run and a separate 96-site stress run. The following exact-set scores concern artificial instruments and synthetic faults. The separate SWMM comparison failed the 0.1% continuity criterion. No field prediction accuracy has been established.

## 1　整組定位 · Exact-set diagnosis

一次成功必須同時符合完整管段集合和正確結論。漏判、多判和「證據不足」均失敗。位置誤差與程度誤差另計。表內只列到場次數，每個案例還有兩次全網掃描。供水每次覆蓋 31,355 組虛擬量測站，雨水渠每次覆蓋 67,624 組。

Success requires the complete set of host links and the correct status. A wrong link, extra link or inconclusive answer fails the entire case. Coordinate and severity errors are separate. **Add two sweeps per row** to the mean visits for a count of operations. Each sweep uses 31,355 supply or 67,624 drainage station groups.

| 異常點 Faults | 供水 Supply | 平均到場 Visits | 雨水渠 Drainage | 平均到場 Visits |
|---|---:|---:|---:|---:|
| 1 | 640/640 · 100% | 2.0016 | 640/640 · 100% | 2.0141 |
| 2 | 640/640 · 100% | 4.0031 | 640/640 · 100% | 4.0297 |
| 3 | 640/640 · 100% | 6.0047 | 640/640 · 100% | 6.0156 |
| 4–12 | 640/640 · 100% | 15.5344 | 638/640 · 99.6875% | 16.0438 |
| **以上四組 / Four strata** | **2,560/2,560 · 100%** | **6.8859** | **2,558/2,560 · 99.9219%** | **7.0258** |
| 無異常 / Clear | 319/320 | 2.0062 | 320/320 | 2.0000 |
| 同站強弱並存 / Paired | 320/320 | 7.0094 | 320/320 | 7.0156 |
| 微弱 / Weak | 640/640 | 8.9438 | 639/640 | 9.0016 |
| 96 | 20/20 | 192.2000 | 20/20 | 192.1500 |
| **全部 / All** | **3,859/3,860 · 99.9741%** | **7.7930** | **3,857/3,860 · 99.9223%** | **7.8951** |

95% Wilson intervals for the full sets are 99.8534–99.9954% and 99.7717–99.9736% respectively. The four unsuccessful cases were one inconclusive supply control, two inconclusive multi-blockage cases and one missed weak blockage. No extra link was returned. Intervals describe these synthetic sampling plans only.

[供水彙總](../reports/city/supply-blind.json) · [Supply cases](../reports/city/supply-trials.jsonl) · [雨水渠彙總](../reports/city/drain-blind.json) · [Drain cases](../reports/city/drain-trials.jsonl)

### 獨立輕微異常組 · Extra low-severity set

Another 4,096 cases use disjoint seed ranges, with 1–8 sites and severity at most 34%. The band is the **minimum** severity of the case. No change was made to the observer, budget, noise or grading to obtain these scores. These cases are separate from the table above.

| 最輕程度 Minimum | 供水 Supply | 到場 Visits | 雨水渠 Drainage | 到場 Visits |
|---|---:|---:|---:|---:|
| 1–4% | 512/512 | 8.9707 | 512/512 | 8.7988 |
| 5–9% | 512/512 | 8.7031 | 512/512 | 9.0684 |
| 10–14% | 512/512 | 9.6289 | 512/512 | 8.5684 |
| 15–34% | 509/512 | 9.1484 | 512/512 | 9.4434 |
| **全部 / Total** | **2,045/2,048 · 99.8535%** | **9.1128** | **2,048/2,048 · 100%** | **8.9697** |

供水 3 個證據不足案例都計為失敗。95% 區間下限分別為 99.5702% 和 99.8128%。[分層結果 / Scores](../reports/city/weak-blind.json) · [逐例資料 / Cases](../reports/city/weak-trials.jsonl)


## 2　盲查與操作成本 · Observer boundary and cost

- 初始位置、數量、程度、降雨設定、用水量和亂數種子留在模擬器。診斷程序以公開管段量測幾何和匿名數值封包推理。完成後，介面按使用者順序編排**已回報**的點位。未回報的原始設定不會被補入結果。
- 兩次掃描改變量測閘門時序。每站在 3、6、10 秒取得兩管合計反應，採用 2.85 的合併噪聲和 3.20 的局部噪聲。初查及逐點量測為模擬的受控測試。位置由到場後四個帶噪聲的脈衝時間估計，定位資訊不參與選管。
- The synthetic instrument directly responds to normalised hydraulic imbalance. Sparse prior odds, ideal diagnostics and a virtual detector at every pair greatly simplify this task. These scores cannot be transferred to real, intermittently sampled utility systems. The model has no field-trained neural network.
- The observer first bounds the missed mass of screened-out pairs. Candidate pairs use BLACK BOX `ExactBelief` over 101×101 integer loss hypotheses, including zero. It allocates visits using information gain, uncertainty and corroboration. Every positive pair is checked on both sides where a second side exists. An independent negative control is required. A clean case still receives control visits.
- Acceptance requires the joint score to reach 95%, omitted risk at most 0.5%, two visited locations, complete corroboration and consistent evidence. Each link receives at most three local visits. The full-network budget is **204 actions including sweeps**, linked to the 96-point maximum. Comparing these counts directly to a 12-well setup would hide different instrumentation and scale.
- Cost is 3.6 units per station per sweep plus 4.6 per visit including the trace. Model time is 10 seconds per parallel sweep and 12 per visit. Animation speed changes only the display. The consecutive sweeps use 62,710 supply or 135,248 drainage station readings in total, with multiple samples per station.
- Interactive sessions, map runs and the first case of each benchmark stratum use an isolated observer interpreter. The remaining bulk cases call the same observer class directly to avoid interpreter startup. Tests check packet structure, hidden-coordinate invariance and the dependence of belief updates on measurements. This is a process and protocol boundary, without a claim of operating-system containment.

## 3　地圖及干預 · Map and intervention checks

| 測試 Test | 結果 Result |
|---|---|
| [區名、空間與天氣 / Coverage](../reports/city/coverage.json) | 18/18 representative points inside their own district, 168 exact indexed-versus-exhaustive searches per mode including occupied hosts, 12,288 grid and gauge estimates checked against exhaustive neighbours. |
| [地圖盲測 / Map cases](../reports/city/map-cases.json) | 32/32 per system, 1,480 pins per system. Town, boundary, dense and scattered cases with 4, 13, 18, 24, 48, 72, 95 or 96 sites. Simulated location error at the 95th percentile was 4.600 m for supply and 6.112 m for drainage. |
| [跨界渠流 / Drain continuity](../reports/city/engineering.json) | In the simulated Kwai Tsing–Sham Shui Po crossing, 190 mm/h over the test catchment gave 274.94 L/s downstream. Complete upstream blockage reduced it to zero. The former Yuen Long cut also responded from 22.89 L/s to zero. |
| [跨界水壓 / Pressure coupling](../reports/city/engineering.json) | A synthetic leak in Tai Po reduced pressure head at a Sai Kung point 5.041 km away by 1.910 m. This is a response of the assumed supply topology. |
| 完整操作 / Intervention | Both systems ran 0, 4, 18 and 96 points through the server model. All six nonempty scenarios applied a recommendation, re-solved the hidden world and passed a fresh inspection. An empty scenario appropriately withheld an action. |
| 操作頁面 / Browser | One start per system for 18 district searches. All 18 host IDs were recovered after 2 sweeps and 36 visits in each run. Separate map tests placed and moved faults, changed severity, paused, switched language and used local rainfall. A partial action left three faults from four. A second action cleared them. |
| 96 點地圖操作 / Dense placement | Each browser run placed 18 district pins plus 78 in about 100 m near Fook Hong Street. The last was changed to 1%. All 96 host IDs were recovered in each case. Supply used 122 visits, drainage 120, each plus two sweeps. The [screens](DISTRICTS.md) show the count and separate views. The 14-pin desktop and mobile runs also checked editing in an overlapping group. |
| 96 點壓力測試 / Stress | 96/96 located in each fixed run. Supply took 178 visits at high demand. Drainage took 164 visits with uniform 220 mm/h. Each also used two scans. These are specific scenarios, separate from the 20 crowd cases per mode. |

## 4　水量及數值重算 · Numerical checks

主模型的 8 個工程案例及所比較方案，最大相對收支誤差為 **0.022349%**。這項數值衡量進水、出水、蓄水及流失是否相符。它不能代表實地水深誤差。

The drain accelerator keeps whole hydraulic components, uses a conservative wet-cell footprint and expands that footprint if the new spill makes contact. It rechecks the complementary domain if a previous maximum becomes affected. The direct comparison uses the whole network and the whole terrain. The 12 alternatives below agreed on every original inlet-spill bucket, every channel of every reach, all 31 minute summaries and the sorted cell/depth rasters. The largest relative ledger difference was below 2.2 × 10⁻¹⁴.

| 測試 Faults | 降雨 mm/h | 原況 Base (s) | 3 方案重用 Reuse (s) | 3 方案全算 Direct (s) |
|---|---|---:|---:|---:|
| 3 | 90 | 6.277 | 0.918 | 16.461 |
| 18 | 65 + 3 local cells | 4.235 | 4.739 | 12.339 |
| 4 | 0 | 1.128 | 0.779 | 3.855 |
| 96 | 220 | 17.136 | 24.316 | 50.895 |

[逐方案原始結果 / Replay data](../reports/city/replay.json). Single local wall-clock measurements include the solver work but exclude inspection animation, display and final recheck. Timing varies with load and rainfall. Only the last two columns are directly comparable.


### 雨量及溢流 · Rainfall and overflow

感測資料經過 75 米及 400 米兩個尺度的鄰近量測核對，保留明顯偏離背景的局部強雨。先完成定位，再由獨立觀測程序輸出雨量估計。沒有取得雨區設定、預報檔案名稱或故障答案。參照組使用同一水力求解器及合成真值，因此只量度觀測誤差對預測的影響。

Five archived HKO grids, one gauge snapshot and a manual 32-cell case each had one obstruction per district. Score positive spill per junction and 10-second interval across the 30 minutes **after** warm-up, including lateral inlets keyed by host. For wet cells, compare area at or above 1 cm minute by minute. Empty event sets receive no F1. The predictions and synthetic reference share a solver. These are engineering comparisons on known cases.

| 配對試驗 Paired trials | 直接讀數 Unpooled | 鄰近校核 Spatial estimate |
|---|---:|---:|
| 定位 Localization | 7/7 | 7/7 |
| 溢流事件 Pooled overflow F1 | 0.9927571 | 0.9969037 |
| 積水地格 Pooled wet-cell IoU | 0.9881959 | 0.9929251 |
| 無雨站點快照的誤報溢流 Dry gauge case | 0.95162 m³ | 0 m³ |

[直接讀數 / Control](../reports/city/events-unpooled.json) · [空間估計 / Spatial](../reports/city/events.json) · [128 個額外合成雨場 / Additional fields](../reports/city/rain-fields.json)

128 independent synthetic noise and rain draws reduced mean absolute error across hosts from 0.632927 to 0.210152 mm/h. At 25 m shower centres mean error held at 1.30733 mm/h. Steep rain fronts are difficult. On the steep spatial profiles, error increased from 0.641977 to 0.667443 mm/h, and inferred rain sometimes extended into dry neighbours. At two of the four wet bulletin times, total spill error also grew slightly despite better localization of overflow. The tests are snapshots held fixed through each forecast.

## 5　獨立動力波比對 · SWMM comparison

The fixed 90 mm/h case uses three known synthetic restrictions as inputs to **both physics solvers**. It does not grade the observer. Comparing the two engines keeps all 135,248 original reaches and a 180-second warm-up plus 1,800 seconds of forecast. The comparison samples positive junction-flooding rates every two seconds. It compares sewer spill, without a second independent surface-water model.

| 項目 Check | 實測 Measured |
|---|---|
| SWMM 5.2.4, 0.5 s routing step | 694 complete-component batches. All 16,918 groups, 131,229 upstream junctions and 135,248 reaches were included. |
| 全港溢流 Spill | Fast 654,010.46 m³, SWMM 651,014.14 m³. Similar totals can mask large local differences. |
| 連續性 Continuity | **Failed**. 550/694 batches outside the strict absolute error < 0.1% criterion. Inflow-weighted absolute error 0.50096%, signed mean 0.10679%, maximum absolute error 15.23927%. 7,214 solver warnings. |
| 25 paired local cases | Only 4/25 passed continuity. In 16/25 cases the spill difference exceeded both 5 m³ and 20% of the larger estimate. |
| 0.25 s, maximum 4 m sub-reaches | Same 25 cases. 2/25 passed continuity and 16/25 exceeded the same spill criterion. Finer resolution alone did not remove the discrepancy. |

[單一模型 / Single SWMM input](../reports/city/district-single.json)　同一場景下，單一模型歷時 4,102.553 秒，溢流量為 650,792.3706 m³，與分批運算相差 0.03408%。兩者涵蓋的節點、管段、連通部分及警告數相同。單一模型的連續性誤差為 **0.109135%**，仍未通過 0.1% 標準。

The single model preserved the same inflow, all reaches, components, junctions and warning count. Its spill differed from the batched estimate by 221.77 m³, or 0.03408% of the single result. Its signed continuity error of 0.109135% also failed the original threshold. Signed errors can cancel between catchments. The absolute batch error above remains material.

**未經校準。** 整體總量相近，部分個別渠網的溢流和連續性仍有明顯偏差。沒有使用香港實際事故、水壓、水位或積水深度作驗證。這些數據不支持真實水浸預警，亦不能從中推算真實預報 F1。

[全港分批 / Batch evidence](../reports/city/district-swm.json) · [Local cases](../reports/city/wave-check.json) · [Refinement](../reports/city/refined.json)

## 6　如何重跑 · Reproduction

在解壓後的全港版目錄開啟 PowerShell。測試及求解器輸出到本機 `.run`。不要加入 `--reference`，以免覆蓋已封裝的基準資料。各種子只用來重現合成案例。實際介面每輪使用新的隨機誤差。

From the extracted application directory, use the bundled interpreter. Omit `--reference` to keep packaged records unchanged. Hash verification checks the package and the arithmetic of recorded outcomes. It does not rerun the expensive trials.

```powershell
$py = '.\runtime\python\python.exe'
& $py -I -B -X utf8 tools\verify.py
& $py -I -B -X utf8 tests\test_metropolis.py
& $py -I -B -X utf8 tests\test_district_service.py
& $py -I -B -X utf8 tools\hk_validation.py
& $py -I -B -X utf8 tools\city_bench.py --mode drain --size 640 --seed 2026122601
& $py -I -B -X utf8 tools\city_bench.py --mode supply --size 640 --seed 2026122602
foreach ($shard in 0..3) {
    & $py -I -B -X utf8 tools\city_weak.py --shard $shard
}
& $py -I -B -X utf8 tools\city_weak.py
& $py -I -B -X utf8 tools\city_map_cases.py
& $py -I -B -X utf8 tools\city_evidence.py
& $py -I -B -X utf8 tools\city_replay.py
& $py -I -B -X utf8 tools\city_events.py --unpooled
& $py -I -B -X utf8 tools\city_events.py
& $py -I -B -X utf8 tools\city_field_check.py
& $py -I -B -X utf8 tools\city_wave_check.py
& $py -I -B -X utf8 tools\city_refine.py 0 1
& $py -I -B -X utf8 tools\city_refine.py merge 1
& $py -I -B -X utf8 tools\city_audit_case.py
& $py -I -B -X utf8 tools\city_audit_case.py --single
```

`test_metropolis.py` covers 16 tests including all retained Yuen Long links, branch hydraulics, bounded inference, protocol isolation and independent rechecks. `test_district_service.py` adds 5 loopback tests, including concurrent modes and session cleanup. The refinement script pairs with the packaged `wave-check.json` by design. The final command uses a single large SWMM input and can take much longer than the normal parallel check.

Optional browser scripts require a development installation of Node.js and Playwright Core, with `TIDE_BROWSER` set to the Chrome executable and `TIDE_TEST_PORT` to the printed local port. The ordinary app, package verifier and numerical tests need none of these browser development dependencies. For example, use `node tools/citycrowd.cjs drain` and `node tools/citycrowd.cjs supply` for the dense map trials. Run `node tools/citypacks.cjs desktop` and `node tools/citypacks.cjs mobile` for keyboard and touch expansion. The simulated browser readings use fresh noise on each run.
