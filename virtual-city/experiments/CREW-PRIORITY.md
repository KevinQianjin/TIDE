# Which alarm gets the first crew? / 多處同時警報，先處理哪一處？

[Check the same rules on unseen work orders](PRIORITY-HOLDOUT.md)
with new sensor noise and a partially blocked second pipe.
[用新派工單測試相同規則](PRIORITY-HOLDOUT.md)，更換感測器雜訊並改變另一條管的堵塞程度。

Try **One strong alarm** in the [offline viewer](#replay). The opening
example is the [west storm reversal](CREW-WEATHER.md) in plan 47.
Keep the original order and 35% capacity assumption. D05 opens at
60 s in every queue. Its crew can travel directly to one alarm.
Switch the delay limit from **45 s** to **60 s**.

在[離線重播](#replay)選「單一強警報」。預設範例是方案 47 的
[西側暴雨反例](CREW-WEATHER.md)。保留原有派工單和 35% 剩餘排水
能力假設。D05 仍在第 60 秒開通，該隊可直達一處警報位置。將容許
額外延遲由 **45 秒** 改為 **60 秒**。

| Queue / 隊列 | Direct trip / 直達 | D09 | D11 | Spill / 溢流量 (m³) | Peak / 最高水深 (mm) |
| --- | --- | ---: | ---: | ---: | ---: |
| Outfall first / 出水口優先 | D05 → D11 | 170 s | 135 s | 11.538 | 45.758 |
| One strong alarm, 45 s / 單一強警報，上限 45 秒 | D05 → D11 | 170 s | 135 s | 11.538 | 45.758 |
| One strong alarm, 60 s / 單一強警報，上限 60 秒 | D05 → D09 | 115 s | 195 s | 6.404 | 42.729 |

The revised queue clears D09 earlier and delays D11 by 60 s. D11 was
already clear in this example. Dispatch has no access to that fact.
The limit applies separately to every alarm. If any proposed completion
exceeds its original time by more than the limit, keep the entire
outfall-first timetable. Equality is allowed.

改動後 D09 提早疏通，D11 延遲 60 秒。此例的 D11 原已暢通，派工時
無法得知。延遲上限逐一套用到各警報。有任何工程超出上限，即保留
整份出水口優先時間表。延遲剛好等於上限則可接受。

## When both pipes are blocked / 兩處都堵塞時

Choose **Two missing repairs**. Under the same west storm and 35%
assumption, the strongest signal alone often gives the wrong priority.
These are paired mean changes from outfall first, **only among reports
with multiple alarms**, with no extra delay limit. A negative change
means less spill or a lower peak.

改選「漏派兩項工程」。同一西側暴雨和 35% 假設下，只看最強訊號
常會排錯次序。下表只計同時有多個警報的報告，沒有額外延遲限制，
列出相對出水口優先的配對平均變化。負值表示溢流量減少或最高水深下降。

| Orders / 派工單 | Priority / 優先規則 | Reports / 多警報報告 | Spill Δ (m³) | Peak Δ (mm) | Both worse / 同升 | Max delay / 最長延遲 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Original / 原有 | Follow the flow / 沿水流方向 | 64 | +1.109649 | +3.702607 | 14 | 70 s |
| Original / 原有 | Strongest / 最強 | 64 | −1.447940 | −2.459866 | 0 | 70 s |
| Original / 原有 | One strong / 單一強警報 | 64 | −1.447940 | −2.459866 | 0 | 70 s |
| Two missing / 漏派兩項 | Follow the flow / 沿水流方向 | 151,715 | +2.775095 | +21.636448 | 36,900 | 90 s |
| Two missing / 漏派兩項 | Strongest / 最強 | 151,715 | +4.656585 | +22.726082 | 68,100 | 85 s |
| Two missing / 漏派兩項 | One strong / 單一強警報 | 151,715 | −0.001345 | −0.001135 | 0 | 85 s |

With two omissions the single-strong rule changes just 78 schedules in
this example. Its mean spill change over **all** 2,691,072 draws is
−0.000075854 m³. It can still hurt. Under **Heavy rain**, plan 39 has
both D10 and D11 missing. In two draws only D11 crosses the strong
threshold. D10 then opens at 155 s instead of 125 s, raising spill
from 152.030 to 155.520 m³ without changing peak depth.

漏派兩項的例子中，單一強警報規則只改動 78 次時間表。計入全部
2,691,072 次抽樣後，平均溢流量變化為 −0.000075854 m³。
此規則仍可能令情況變差。「強降雨」下，方案 39 漏派 D10 及 D11。
其中兩次抽樣只有 D11 達到強警報門檻。D10 由第 125 秒延至第 155 秒
開通，溢流量由 152.030 增至 155.520 m³，最高水深不變。

## Matching and controls / 配對與對照

- **Outfall first** takes the alarm with the fewest downstream pipes,
  breaking ties by site ID. **Follow the flow** finds the earliest
  scheduled gate with an alarm below it and promotes the nearest such
  alarm. **Strongest** promotes the largest observed service-test score.
  **One strong** promotes it only if exactly one score reaches 7. The
  detection threshold remains 3.5. The last rule was added after seeing
  the two-omission results. Its cutoff is exploratory.
- The crew carrying [one refill](CREW-TRANSFER.md) is selected using
  local gauges assuming 10 s loading. Actual loading takes 5 s.
  Inspections report together with no extra lag. Only the first alarm
  in the depot queue can change. Remaining alarms keep outfall order.
  Direct travel must improve its own completion while meeting every
  deadline in that queue's depot schedule. The separate delay limit
  uses the original outfall-first schedule **including** its direct trip.
- The original 405 checked orders include complete orders and single
  omissions. A second test removes each pair of targets before choosing
  [checks](CREW-RECHECKS.md). Of 1,380 pairs, 64 leave no crew, 658
  need no checks and one exceeds the budget. This leaves 657 checked
  orders. Both missing pipes lie on the check route in 37 orders.
  Hidden omissions are used for evaluation and explanation only.
- Each order has 4,096 repeated draws. Order variants share weather and
  meter noise by source plan. Zero or one alarm gives identical schedules
  under every rule and contributes zero to the overall difference.
  The [CSV](crew-priority.csv) uses `multi` for simultaneous reports and
  `trials` for all draws. The estimates describe synthetic cases.
  No live policy is changed.

- 「出水口優先」先處理下游管道最少的警報，平手按位置編號排序。
  「沿水流方向」從最早開通且下游有警報的閘門開始，優先處理其下游
  最近的警報。「最強警報」優先處理量測分數最高的一處。「單一強警報」
  僅在恰好一處達 7 分時優先處理該處，偵測門檻維持 3.5。最後一項
  規則在觀察漏派兩項的結果後才加入，門檻屬探索性質。
- 依區域雨量及假設裝載 10 秒選擇[攜帶補給的隊伍](CREW-TRANSFER.md)，
  實際裝載 5 秒。複查結果同時送達，沒有額外延遲。只調整基地隊列首位，
  其餘警報仍按出水口次序。直達必須提早完成該工程並符合該隊列經基地
  的全部期限。額外延遲上限則以包含直達行程的原有出水口優先時間表為準。
- 原有 405 張複查派工單包括齊全或漏派一項的情況。第二組先移除每對
  工程再選[複查點](CREW-RECHECKS.md)。1,380 對中，64 對沒有剩餘隊伍，
  658 對無需複查，一對超出預算。餘下 657 張單中，37 張的兩處漏派
  均在複查路線上。漏派答案只供評估與解釋。
- 每張單重複抽樣 4,096 次。原方案的各個版本共用天氣和量測雜訊。
  零或單一警報不會改變時間表，對整體差異的貢獻為零。
  [統計表](crew-priority.csv)以 `multi` 表示多警報報告次數，`trials`
  表示全部抽樣次數。結果只描述合成情境，沒有改動現行策略。

<a id="replay"></a>
## Replay / 重播

Run from `virtual-city`. Open `.work/TIDE-crew-priority.html` directly.
Omit `--demo` to verify only. The browser check requires the frontend
test dependencies and Chrome or Edge.

在 `virtual-city` 執行，直接開啟 `.work/TIDE-crew-priority.html`。
只驗證可省略 `--demo`。瀏覽器檢查需前端測試依賴及 Chrome 或 Edge。

```powershell
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_priority.py --demo
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_crew_priority.py
node tests/crew-priority.mjs
```
