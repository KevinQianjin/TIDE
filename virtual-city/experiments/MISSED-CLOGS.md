# What if a blocked pipe is marked clear? / 把堵塞的管道誤當暢通，會怎樣？

Try **Largest peak rise** in the [offline replay](#replay). Leave plan 115
on combined stress. Switch between **Missing record** and **False clearance**.
The crew never fixes D10 in either case. Only its inspection record changes.

在下方的[離線重播](#replay)選「水深升幅最大」，保持方案 115 和雙重壓力，
切換「缺少紀錄」與「誤報暢通」。兩次都沒有疏通 D10，只改變其巡查紀錄。

| Plan 115 / 方案 115 | D05 / D06 (s) | D10 spill change / 溢流量變化 (m³) | City spill / 全城溢流量 (m³) | Peak / 最高街道水深 (mm) |
| --- | ---: | ---: | ---: | ---: |
| Missing record / 缺少紀錄 | 100 / 100 | 0 | 190.582 | 203.91 |
| False clearance / 誤報暢通 | 55 / 65 | +7.595 | 190.510 | 224.01 |

D05 drains through D09 to D10. D06 feeds D10 directly. When both reopen
early, the city spills slightly less, yet peak depth rises by 20.11 mm.
In **Same total, deeper water** (plan 23), opening D06 at 65 seconds
moves 3.354 m³ of overflow from D06 to D10. Peak depth rises from
271.78 to 277.11 mm while the city total stays at 240.662 m³.

D05 經 D09 流到 D10，D06 則直接流到 D10。兩者提早重開後，全城溢流量
略減，最高水深卻增加 20.11 毫米。選「總量不變，水深增加」（方案 23），
D06 在第 65 秒重開，3.354 立方米的溢流由 D06 移到 D10，最高水深由
271.78 增至 277.11 毫米。全城溢流量維持 240.662 立方米。

## Matched comparisons / 配對比較

Start with the 240 public jet plans from [Two outfalls](CREW-OUTFALLS.md).
Remove one job at a time, leaving its full original restriction in place.
The other crews succeed. Keep dispatch time fixed and recompute the last
crew's finish. All comparisons use **Together** on that same shortened
order. Of 720 omissions, 64 leave no crew and are excluded. This leaves
656 comparisons per load from 176 plans. The group finishes earlier in
172. All increases below occur in the remaining 484.

沿用[兩個出水口](CREW-OUTFALLS.md)的 240 個公開沖洗方案，每次漏派一項，
保留該處原有的堵塞，其餘均成功疏通。固定派工時間，按剩餘工程重算最後
完工時間，與同一份縮短後的派工單同步重開比較。720 次漏派中有 64 次
沒有剩餘工程，剔除後每種條件有 176 個方案、656 次比較。其中 172 次
提早完工，下列所有增幅均出現在完工時間不變的其餘 484 次。

- **Work order only** uses the design capacity check and waits for the group
  if any downstream pipe has a job. **Outlets only** restricts early releases
  to D10 and D11.
- **Missing record** and **False clearance** apply the same extra rule.
  Every pipe downstream must also have a recorded visit. In the first
  replay the omitted visit is absent. In the second it counts as clear
  despite the blockage. The scheduler sees visits and assigned jobs.
  The replay uses the true restrictions only to calculate outcomes.
- **只看派工單** 先檢查設計容量，下游任何一段有工程就同步重開。
  **只提早開出水口** 僅容許 D10 與 D11 提早重開。
- **缺少紀錄** 和 **誤報暢通** 同樣要求沿途所有下游管道都有巡查紀錄。
  前者刪去漏派處的巡查紀錄，後者保留紀錄並誤當暢通。排程只用巡查紀錄
  和派工資料，重播才使用實際堵塞情況計算結果。

| Combined stress / 雙重壓力 | Early feeder / 上游提早重開 | Higher city total / 總量增加 | Higher inlet / 單井增加 | Peak up ≥ 1 mm / 水深增幅 ≥ 1 毫米 | Mean city spill / 平均總量 (m³) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Together / 同步 | 0 | 0 | 0 | 0 | 194.165 |
| Work order only / 只看派工單 | 306 | 12 | 79 | 31 | 191.351 |
| Missing record / 缺少紀錄 | 17 | 0 | 0 | 0 | 192.707 |
| False clearance / 誤報暢通 | 65 | 14 | 49 | 20 | 192.705 |
| Outlets only / 只提早開出水口 | 0 | 0 | 0 | 0 | 192.839 |

Each count is a number of omissions. Plans with more jobs contribute more
trials. A higher inlet means at least one inlet gains ≥ 0.01 m³. In the
combined stress replay every early reopening above the missed blockage
produces such an increase. The reverse also holds here. Keeping one
copy of each dispatch time, missed site and set of release clocks leaves
566 distinct stress replays. False clearance still gives 45 local
increases and 18 peak increases of at least 1 mm.

每次漏派只計一次，工程較多的方案佔比較高。單井增加指至少一處溢流量
增加 0.01 立方米或以上。在雙重壓力下，所有在漏派處上游提早重開的個案
都出現單井增加，其餘個案均沒有。按派工時間、漏派位置及各規則的重開
時間去重後餘下 566 次，誤報暢通仍有 45 次單井增加、18 次最高水深增加
至少 1 毫米。

## What changed with load? / 負荷有何影響？

| Omissions with a higher inlet / 單井增加次數 | Recorded / 原有 | Uniform rain / 只改雨量 | Greater loss / 只改堵塞 | Both / 雙重壓力 |
| --- | ---: | ---: | ---: | ---: |
| Work order only / 只看派工單 | 0 | 13 | 28 | 79 |
| False clearance / 誤報暢通 | 0 | 6 | 13 | 49 |
| Missing record / 缺少紀錄 | 0 | 0 | 0 | 0 |
| Outlets only / 只提早開出水口 | 0 | 0 | 0 | 0 |

Uniform rain replaces the spatial pattern with 180 mm/h for the first
480 seconds. The loss override removes 60% of capacity at **all original**
job sites, including the omission. Start dry and score 30 minutes after
dispatch. Include existing street water and exclude earlier spill.
Total and peak increases must exceed 1e-8 m³ and 1e-7 cm respectively.
The simulation checks water balance for each basin, the streets and the
whole city. These synthetic comparisons hold visits and dispatch costs
fixed. They cannot estimate inspection error rates or establish safety.
No live policy, solver or benchmark changes.

均勻降雨將首 480 秒改為全城每小時 180 毫米。堵塞測試令**所有原有工程**
位置（包括漏派處）損失 60% 排水能力。由乾燥狀態起算，評估派工後
30 分鐘，計入原有街道積水，排除派工前的溢流。總量和水深增幅須分別
超過 1e-8 立方米及 1e-7 厘米。重播核對各分區、街道及全城水量平衡。
合成測試固定巡查及派工成本，不能估算巡查出錯率或保證安全。實時策略、
求解器和基準測試維持原狀。

<a id="replay"></a>
## Replay / 重播

Run from `virtual-city`. The last command checks the [public aggregate](missed-clogs.json)
before creating `.work/TIDE-missed-clogs.html`. Open it directly in a browser.
Omit `--demo` to verify without writing the viewer. Keep generated replays local.

在 `virtual-city` 執行。最後一行先核對[公開統計](missed-clogs.json)，再產生
`.work/TIDE-missed-clogs.html`，可直接用瀏覽器開啟。只需驗證可省略
`--demo`。產生的重播檔案只留在本機。

```powershell
.\runtime\python\python.exe -I -B -X utf8 experiments\missed_clogs.py --check-inputs
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_missed_clogs.py
.\runtime\python\python.exe -I -B -X utf8 experiments\missed_clogs.py --demo
```

With the frontend test dependencies and Chrome or Edge installed, run
`node tests/missed-clogs.mjs` to check the generated viewer offline in both languages.

如已安裝前端測試依賴及 Chrome 或 Edge，可執行 `node tests/missed-clogs.mjs`
離線檢查兩種語言的重播介面。
