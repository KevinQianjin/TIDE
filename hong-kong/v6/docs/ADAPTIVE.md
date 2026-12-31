# 香港實景版歷史基線 · Hong Kong baseline

> 此頁保留第 4 版及更早版本的驗證結果。第 5 版新增水力量測與流動查證，請看[自主選模實測](SELECTION.md)。<br>
> These are historical results for the paired protocol through v4. See the [v5 evaluation](SELECTION.en.md) for the new hydraulic channels and mobile checks.

[中文指南](../README.md) · [English guide](../README.en.md) · [評委操作](CHALLENGE.md) · [Sources](SOURCES.md) · [Recorded trials](../reports/adaptive/)

**研究問題**　當評委保管題目，系統只取得有雜訊的量測時，能否找齊全部異常、排除誤報，並交出可以獨立核對的判斷？

**What the numbers measure.** These tests grade diagnosis in a synthetic instrument model on Hong Kong geography. They do not measure the accuracy of field sensors, buried main coordinates or real flood forecasts. The Virtual City edition uses a different network, test distribution and inspection accounting.

## 如何閱讀 · Read the verdict

- `matched` 指揭曉後，預測與真實的異常管段編號集合完全相同。The green check means there are no extra or missing IDs in this case.
- `exact` 同時要求揭曉前已達完整查證門檻。The green shield additionally requires a conclusive lock. Uncertain, partially covered and incorrect cases count as failures in the strict rate. Severity and distance errors are measured separately.
- **到場次數**指針對單一管段的直接量測，包括重測及對照。初查已量度大量虛擬測站。Visits include direct checks, repeats and controls. A regional scan can produce many readings. A low visit count alone says little about sensor cost.
- [揭曉前的說明](coverage-lock.png)與[揭曉後的對照](coverage-result.png)來自同一題。Coverage gaps survive the reveal even when the predicted set matches the answer.

## 全部測站在線，標準雜訊 · Full availability at 1×

[50,000 synthetic trials](../reports/adaptive/fresh-adaptive.json) · [Per-case records](../reports/adaptive/fresh-adaptive.jsonl.gz) · [Benchmark](../tools/adaptive_bench.py)

| 系統 Network | 嚴格成功 Strict | 95% interval | 平均到場 Visits | 初查後反向量測 Reverse | 證據不足 Inconclusive |
| --- | ---: | ---: | ---: | ---: | ---: |
| 供水 Supply | 24,987 / 25,000 (99.948%) | 99.9110–99.9696% | 6.15 | 12.38% | 13 |
| 雨水渠 Drains | 24,986 / 25,000 (99.944%) | 99.9060–99.9666% | 6.22 | 16.34% | 14 |

每個系統都先做一輪全域初查，再按風險選擇反向量測及到場位置。初查有 31,355 個供水測站或 67,624 個雨水渠測站。相對完整正反向掃描，兩組測站工作量分別為 56.19% 和 58.17%。這些測站由模擬器生成。標準測試共有 27 題未通過，全部計為失敗。

Each network contributes 20,000 primary and 5,000 additional weak-fault cases. The table below regroups them by actual fault count, including the weak cases. The denominator includes clean challenges. This is a recorded simulator benchmark. A subset ran in isolated processes. The separate interactive challenge checks below exercise the judge protocol.

| 異常數 Sites | 供水完整定位 Supply | 平均到場 Visits | 雨水渠完整定位 Drains | 平均到場 Visits |
| --- | ---: | ---: | ---: | ---: |
| 0 | 1,997 / 2,000 | 2.02 | 1,998 / 2,000 | 2.02 |
| 1 | 4,630 / 4,631 | 2.02 | 4,596 / 4,596 | 2.12 |
| 2 | 4,633 / 4,633 | 3.14 | 4,605 / 4,606 | 3.21 |
| 3 | 4,584 / 4,589 | 4.35 | 4,595 / 4,597 | 4.41 |
| 4+ | 9,143 / 9,147 | 11.58 | 9,192 / 9,201 | 11.58 |

兩組在最輕 1–4% 組均為 1,249 / 1,250。[另行測試的 96 點情境](../reports/adaptive/stress.json)有 1,022 / 1,024 題達標。These subsets must be read with their own denominators. The heavy stress set is separate from the 50,000 cases.

The [earlier selection rule](../reports/adaptive/paired-selective.json) and [adaptive rule](../reports/adaptive/paired-adaptive.json) use the same 11,816 comparison cases. Strict matches rose from 11,805 to 11,810. Mean direct visits fell from 8.29 to 5.67 for supply and from 8.38 to 5.74 for drains. This comparison cohort is separate from the fresh benchmark.

## 未回應與干擾 · Missing sensors and noise

[測站可用率實驗](../reports/adaptive/availability.json)使用每個系統 48 題，包含 6 題無異常及合共 222 個異常點。同一組題目在 11 種可用率下重測，共 1,056 次。下表的「全中」只核對集合。可用率低於 100% 而存在未觀測管段時，這批試驗都沒有達到嚴格全網標準。

| 可用率 Availability | 供水命中點 Supply sites | 供水全中 Sets | 雨水渠命中點 Drain sites | 雨水渠全中 Sets |
| --- | ---: | ---: | ---: | ---: |
| 100% | 222 / 222 | 48 / 48 | 222 / 222 | 48 / 48 |
| 99% | 219 / 222 | 45 / 48 | 220 / 222 | 46 / 48 |
| 75% | 172 / 222 | 19 / 48 | 172 / 222 | 25 / 48 |
| 50% | 95 / 222 | 11 / 48 | 111 / 222 | 12 / 48 |
| 0% | 0 / 222 | 6 / 48 | 0 / 222 | 6 / 48 |

At 0% every answer is inconclusive. Six empty predictions happen to match the six clean cases. The interface suppresses hydraulic forecasts without readings. The **No reply** layer counts stations and shows their associated links. It derives gaps from the first valid scan without receiving the hidden answer.

[雜訊測試](../reports/adaptive/noise.json)在相同的 24 題上測試三種雜訊，兩系統共 144 次。每組的異常集合全數命中。強干擾下，供水有 2 題、雨水渠有 19 題經複查仍未達門檻。這是小型壓力測試，不能從標準成績推算強干擾的成功率。

| Noise | 供水嚴格成功 Supply | Visits | 雨水渠嚴格成功 Drains | Visits |
| --- | ---: | ---: | ---: | ---: |
| 1× | 24 / 24 | 6.58 | 24 / 24 | 6.92 |
| 1.5× | 24 / 24 | 10.88 | 24 / 24 | 12.13 |
| 2× | 22 / 24 | 25.79 | 5 / 24 | 69.17 |

The [virtual instruments](../app/station_feed.py) take paired samples at 3, 6 and 10 seconds. Nominal deviations include 2.85 mm for the paired signal, 3.20 mm for a direct check and 1.6 ms for the echo. The judge selects a multiplier and availability mask. The observer estimates dispersion from the measurements and can request extra checks. A conclusive decision requires sufficient coverage, at least 95% joint confidence, at most 0.5% estimated miss risk, consistent evidence, direct checks and controls within budget.

## 驗證流程 · Replay and validation

1. 以[評委指南](CHALLENGE.md)建立挑戰。保留評委端憑證，再揭曉並下載驗證包。按[獨立核對步驟](CHALLENGE.en.md)重建量測、請求、鎖定的預測摘要和判分。
2. [32 isolated challenges](../reports/adaptive/challenge.json) exercise the recorded protocol. [42 deliberate alterations](../reports/adaptive/integrity.json) were rejected in two replay cases. [Browser and Python parity](../reports/adaptive/browser-parity.json) covers 5,986,264 nominal and 2,016,292 stress values. These checks do not establish the integrity of an untrusted host. Use an independently checked judge machine and a trusted LAN.
3. [路線核對](../reports/adaptive/routes.json)涵蓋 61,743 條可選供水線與 135,248 條雨水渠線，抽驗 4,805 次點選。[3D 核對](../reports/adaptive/scene-check.json)另行記錄相機角度、標記和圖層。地理對齊不代表地下管道位置經過現場測量。
4. In a clean extracted **TIDE-AI** folder, run the following from PowerShell. The check compares local files with the manifest and recalculates statistics from bundled records. It does not rerun every simulated world. Verify the downloaded ZIP against the separate release checksums first.

```powershell
.\runtime\python\python.exe -I -B -X utf8 tools\verify.py
```

研究用的[稀疏感測器](../reports/adaptive/sparse.json)、[跨工況測試](../reports/adaptive/transfer.json)、[離線策略](../reports/adaptive/policy.json)與[狀態演化](../reports/adaptive/evolution.json)採用其他測試設計，不併入標準檢查成績。See [historical baselines](VALIDATION.md) and [engineering limitations](SOURCES.md) before interpreting the simulation. The public map, proxy supply network and simulated interventions have no field calibration.
