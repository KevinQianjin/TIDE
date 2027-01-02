# Who should carry one refill? / 由哪一隊攜帶一份補給？

Try **Late report** in the [offline viewer](#replay). In plan 251 the
report arrives at 70 s. D06 has already opened. D11 opens at 75 s,
travels for 15 s and finishes D10 at 130 s. The depot schedule finishes
D10 at 155 s. Select D06 on the map, then set the actual delay to 0 s.
With that earlier report D06 can finish at 120 s, ahead of D11.

在[離線重播](#replay)選「報告延遲」。方案 251 於第 70 秒收到報告，
D06 已開閘。D11 於第 75 秒開閘，行程需 15 秒，第 130 秒完成 D10。
經基地則到第 155 秒才完成。在地圖選 D06，再把實際延遲調至 0 秒。
提早收到報告時，D06 可於第 120 秒完成，比 D11 更早。

## What changes? / 改動範圍

Start from [staffed gates with the original openings](CREW-RECHECKS.md).
Every crew opens its own gate before leaving. A single extra jet refill
can replace one return to the depot. The carrier is chosen **before**
the report. The viewer shows the omitted pipe to explain outcomes.
Dispatch decisions have no access to that label, the true blockage,
rain or future water levels.

沿用[留守閘門並保留原定開閘時間](CREW-RECHECKS.md)。每隊須先開閘。
額外一份沖洗補給可省去一次返回基地的行程。收到報告**之前**已決定
由哪一隊攜帶。介面顯示漏派管道供解讀結果，派工時無法得知漏派位置、
實際堵塞、降雨或未來水位。

- **First gate** assigns the refill to the first crew due to open.
- **Expect a delay** scores each possible carrier for every single alarm
  on the inspection list. Add the seconds saved over depot return,
  counting zero if the crew has left or cannot save time. Choose the
  highest total, then the earliest opening, then the lowest pipe ID.
  **All delays equally likely** sums those scores over all sampled delays.
  These weights describe a planning assumption.
- **Actual delay** is added after all checks. A report arriving at or
  after the carrier's opening is too late. The planned assignment stands
  even if the delay forecast was wrong.
- A direct trip uses the same 5 m/s straight-line travel, rounding up
  to 5 s, and 40 s of jet work. After that the carrier must return to
  the depot to take another job. Other alarms use the existing downstream
  priority and earliest depot returns. A direct trip must speed up its
  own job and leave every other alarm on time. Among feasible trips,
  maximize total job seconds saved, breaking ties by lower destination ID.
  A false alarm still uses crew time. See **Two alarms** and **False alarm**.

「最早開閘」把補給交給最先開閘的隊伍。「預計延遲」把每個複查點分別
當作唯一警報，按預計送達時間計算每隊相對經基地可節省多少秒。已離開
或未能加快則計零。取合計節省最多者，同分取較早開閘、再取編號較小者。
「各延遲等可能」把所有延遲的分數相加。這些權重是規劃假設。

「實際報告延遲」由完成所有複查起計。開閘同時或之後才收到報告便趕不上，
預計錯誤也不可重新分配補給。直達行程沿用每秒 5 米直線速度，向上取至
5 秒，另計 40 秒沖洗。完成後再接工程仍須返回基地。其餘警報按原有下游
優先次序由最早返回的隊伍處理。直達須加快該工程而不延遲其他工程。
選合計節省最多的路線，同分取目的地編號較小者。誤報也佔用隊伍時間，
可試「兩處警報」及「誤報」。

## Results / 結果

The 79 orders with an omission on the checked route use the same
323,584 sensor draws at each setting. Under combined stress, the table
shows mean savings relative to **depot only**, including trials with
no direct trip. A correct forecast is a scenario to compare against
forecast errors. The dispatch rule does not know the actual delay.

複查路線上有漏派的 79 張派工單在各設定均用相同的 323,584 次感測抽樣。
下表為雙重壓力下相對**經基地**平均節省的數值，包含沒有直達的抽樣。
預計正確只是一種比較情境，決定補給分配時仍未知實際延遲。

| Assignment / 分配 | Actual delay / 實際延遲 | Earlier repair draws / 提早完成次數 | Spill avoided / 減少溢流量 (m³) | Peak reduction / 降低最高水深 (mm) |
| --- | ---: | ---: | ---: | ---: |
| First gate / 最早開閘 | 0 s | 323,584 | 6.731 | 6.595 |
| Expect / 預計 60 s | 0 s | 237,578 | 4.212 | 4.104 |
| First gate / 最早開閘 | 60 s | 20,480 | 0.865 | 0.227 |
| Equal delays / 各延遲等可能 | 60 s | 32,768 | 1.167 | 0.714 |
| Expect / 預計 60 s | 60 s | 184,321 | 2.818 | 1.171 |
| Expect / 預計 60 s | 120 s | 0 | 0 | 0 |

With recorded conditions and immediate reporting, the first-gate rule
sped up a repair in 230,115 on-route draws without changing mean spill or
peak depth. Across the sampled settings no city spill or peak increase
was measured against depot return. Earlier completion alone does not
guarantee that result on another network. The forecast grid assumes no loading
delay, extra cost or speed penalty for carrying supplies. Noise draws
share storms and orders. They are not independent field observations.

原有條件、即時送達時，最早開閘規則在路線內 230,115 次抽樣中加快工程，
但平均溢流量及最高水深均不變。所有測試設定均未錄得全城溢流量或
最高水深高於經基地的情況。在其他管網提早完成未必有相同效果。
預計延遲表假設攜帶補給不增加裝載時間或費用，車速不變。雜訊抽樣沿用相同暴雨
及派工單，並非獨立實地觀測。

The [CSV](crew-transfer.csv) reports **signed changes** (refill minus
depot) for each load, group, actual delay and assignment. Negative
water changes mean reductions. Job seconds saved are summed across
alarms per draw. `all` pools the 405 checked orders. The other groups
separate complete orders, on-route omissions and off-route omissions.
`higherInlets` counts a rise of at least 0.01 m³ at any inlet.

[統計表](crew-transfer.csv)按負荷、組別、實際延遲及分配列出**有正負號的差值**
（補給減經基地）。水量水深為負表示減少。每次抽樣合計所有警報工程
節省的秒數。`all` 包含全部 405 張複查派工單，其餘分為齊全、路線內漏派及
路線外漏派。`higherInlets` 統計任何井增加至少 0.01 立方米的次數。

## What if loading takes time? / 裝載補給需時會怎樣？

The [loading experiment](crew-loading.csv) uses combined stress and
immediate reporting. Start with **Always pack** in the last panel.
Choose the crew scheduled to open first, then delay **its own departure**
even when no alarm comes. Recompute any dependent gate times. Keep the
inspection list fixed. The carrier can still go directly to one alarm
if it beats the depot option under that delay. Compare the whole result
against dispatching on time with no refill. Try the loading times in the
last panel of the viewer. Its conditions stay fixed when the map changes.

[裝載實驗](crew-loading.csv)固定在雙重壓力下即時收到報告。在最下方選
「最早開閘隊伍必定裝載」。先選原定最早開閘的隊伍，即使沒有警報，也要等裝載完成
才出發。重新計算受影響的開閘時間，保留原複查名單。若比延遲後經基地
更快，攜帶補給的隊伍仍可直達一處警報。整體結果與準時出發、不帶補給比較。
可在介面最下方選擇裝載時間，該處的測試條件不隨地圖改變。

| Loading / 裝載 | Mean spill change / 平均溢流量變化 | Mean peak change / 平均最高水深變化 | Draws with more spill / 溢流量增加次數 |
| --- | ---: | ---: | ---: |
| 0 s | −1.313 m³ | −1.286 mm | 0 / 1,658,880 |
| 5 s | −0.577 m³ | −0.848 mm | 1,339,400 / 1,658,880 |
| 10 s | +0.175 m³ | −0.381 mm | 1,359,874 / 1,658,880 |
| 15 s | +0.929 m³ | +0.093 mm | 1,429,483 / 1,658,880 |

These means cover **all 405 checked orders**. At 5 s most draws have
more spill, even though a smaller set of large reductions brings down
the mean. At 10 s the mean spill rises while the mean peak still falls.
The sampled delays do not establish an exact break-even point.

表內平均值包括**全部 405 張複查派工單**。裝載 5 秒時，大部分抽樣的
溢流量增加，但較少數的大幅減少令平均值下降。裝載 10 秒時，平均
溢流量增加，平均最高水深仍下降。取樣的延遲不足以確定準確分界。

## Can crews use a scheduled wait? / 可以利用原定等候時間嗎？

Select **Use scheduled waits** or open the viewer with `#spare`. In
plan 191 the D06 crew normally finishes at 65 s and waits to open at
90 s. Loading for 10 s before leaving puts it on site and ready at
75 s. It still opens at 90 s and can reopen D11 at 150 s instead of
165 s. Set loading to 30 s in the assignment menu. No useful trip fits
the unchanged schedule, so the refill stays at the depot.

The dispatcher checks all crews **before seeing alarms**. A candidate
must finish its original job by the scheduled opening. Recomputing the
full order must also leave every opening unchanged. Assume prompt reporting
and score each possible single alarm equally. Pick the crew with the largest
sum of seconds saved, breaking ties by earliest opening and then pipe ID.
Skip the refill if no candidate saves time. The actual report can contain
several alarms or arrive late. The crew choice then stays fixed.

選「利用等候時間」，或於重播網址末加上 `#spare`。方案 191 的 D06 隊伍
原定於第 65 秒完工，等到第 90 秒才開閘。出發前裝載 10 秒，則於第 75 秒
完工，仍能準時開閘，並於第 150 秒重開 D11，原需等到第 165 秒。在分配
選單把裝載時間改為 30 秒，便沒有隊伍能在原定時間內加快工程，補給留在基地。

派工時**尚未收到警報**。隊伍須能在原定開閘前或同時完工，而且重算後所有
開閘時間均須維持不變。假設即時收到報告，將每個複查點分別當作唯一警報，
取合計節省最多秒數的隊伍，同分取較早開閘者，再取編號較小者。沒有隊伍
能節省時間便不帶補給。實際報告即使延遲或有多個警報，也不重新選隊伍。

With 10 s loading, this rule packed a refill on 52 of 405 orders.
The table compares both rules to the same no-refill baseline, including
all skipped orders and unused refills. The improvement in mean spill was
small. Mean peak depth was unchanged with selective loading.

裝載 10 秒時，利用等候時間的規則在 405 張派工單中有 52 張攜帶補給。
下表兩種規則均與不帶補給比較，計入沒有攜帶及沒有使用補給的情況。
利用等候時間的規則令平均溢流量略減，平均最高水深不變。

| Rule / 規則 | Mean spill change / 平均溢流量變化 | Mean peak change / 平均最高水深變化 | Draws with more spill / 溢流量增加次數 |
| --- | ---: | ---: | ---: |
| Always pack / 必定裝載 | +0.175 m³ | −0.381 mm | 1,359,874 / 1,658,880 |
| Use scheduled waits / 利用等候時間 | −0.060 m³ | 0.000 mm | 0 / 1,658,880 |

In the loading CSV, `packedOrders` counts distinct work orders under
selective loading. `fasterTrials` counts draws with any earlier alarm
repair. The `selective` columns measure water changes for that rule.
The other water columns retain the always-pack comparison.

裝載統計表的 `packedOrders` 計算利用等候時間時攜帶補給的派工單數量，
`fasterTrials` 計算有警報工程提早完成的抽樣次數。`selective` 開頭的欄位
顯示該規則的水量及水深變化，其餘水量及水深欄位沿用必定裝載的比較。

<a id="replay"></a>
## Replay / 重播

Run from `virtual-city`. The exporter checks the existing
[depot controls](crew-limits.csv) and this experiment's aggregate before
writing `.work/TIDE-crew-transfer.html`. Open the file directly. Omit
`--demo` for verification only. The second command checks the separate
loading results embedded in the final panel. The last command requires the frontend
test dependencies and Chrome or Edge.

在 `virtual-city` 執行。核對[經基地對照](crew-limits.csv)及本實驗統計後，
直接開啟 `.work/TIDE-crew-transfer.html`。只驗證可省略 `--demo`。
第二行核對最下方的裝載實驗結果。最後一行需要前端測試依賴及 Chrome 或 Edge。

```powershell
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_transfer.py --demo
.\runtime\python\python.exe -I -B -X utf8 experiments\crew_loading.py
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_crew_transfer.py
node tests/crew-transfer.mjs
```
