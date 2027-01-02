# 虛擬城市實驗 · Virtual City experiments

[城市首頁](../README.md) · [English](../README.en.md) · [驗證指令 / Checks](../docs/VALIDATION.md) · [報告 / Reports](../reports/README.md)

從 `virtual-city` 開啟 PowerShell。只想逛城市可用 `.\START.bat`，檢查安裝可用 `.\VERIFY.bat`。以下是原始碼倉庫的研究入口。舊版 ZIP 內的批次檔仍在城市根目錄，執行時省略 `experiments\`。

Run commands from `virtual-city` in PowerShell. Use `.\START-EN.bat` for the city and `.\VERIFY.bat` for the installation checks. The paths below apply to a source checkout. In older release ZIPs, omit the `experiments\` prefix.

## 預設排水策略 · Default drainage policy

完整查證使用 `pulsed`。請按[驗證指南](../docs/VALIDATION.md)依序執行 `economy_boundary.py`、`economy_service.py`、`economy_eval.py` 和 `economy_controls.py`。詳見[完整查證報告](../reports/economy-validation.md)。

For the default `pulsed` policy, follow the [four replay commands](../docs/VALIDATION.md). The [localisation runs](../reports/economy-holdout.csv) and [end-to-end checks](../reports/economy-service.json) measure different tasks.

[派工時間實驗 / Repair timing experiment](DISPATCH-DELAY.md)重播限額檢查選擇等待的 15 場暴雨，比較派工時間和其後的降雨如何影響積水峰值與溢流量。
This separate experiment replays the 15 waits with different dispatch delays, rain durations and intensities while keeping the published scores intact.

[疏通次序 / Crew order](CREW-ORDER.md)沿用相同目標和最後完工時間，測試提早開放下游管道能否減少溢流。
Compare reopening together, starting near the outfall and reopening as crews become ready. See how a lower citywide average can hide a larger increase at one inlet.

[管網佈局 / Pipe layouts](CREW-LAYOUTS.md)測試 64 種流向組合、兩種出水管徑和五種疏通成效。
Redirect upstream pipes, narrow the outlet or vary how much of its lost capacity the crew restores.

[兩個出水口 / Two outfalls](CREW-OUTFALLS.md)比較只等出水口與等候沿途所有下游工程的差別。
Follow a failed repair through a second network and compare waiting for the outlet with waiting for every job downstream.

[漏派的堵塞 / Missed clogs](MISSED-CLOGS.md)提供離線互動重播，比較缺少巡查紀錄和誤報暢通對街道水深的影響。
Remove a job from the work order and compare a missing record with a false clearance in the offline viewer.

[下游複查 / Downstream rechecks](CREW-RECHECKS.md)比較先複查再派工、途中複查及保留原有重開時間。
Use the offline timeline to compare checking before dispatch and during travel, including missed alarms and unnecessary repairs.

[一份備用補給 / One refill](CREW-TRANSFER.md)在派工前選擇攜帶補給的隊伍，並比較預計與實際報告延遲。
Pick a crew on the offline map and see how a late report changes the trip, spill and peak street depth.

## 分項重播 · Individual replays

| PowerShell | 內容 / Scope | 對照 / Reference |
| --- | --- | --- |
| [`.\experiments\SERVICE.bat`](SERVICE.bat) | 供水及上一版排水策略 / Supply and previous drainage policy | [Service CSV](../reports/service.csv) |
| [`.\experiments\FLOOD.bat`](FLOOD.bat) | 積水預測、干預與觀測 / Flood forecasts, interventions and observation checks | [Flood JSON](../reports/flood.json) |
| [`.\experiments\MAPS.bat`](MAPS.bat) | 地圖與局部降雨 / Map cases and local rain cells | [Map trials](../reports/map-trials.csv) · [Rain cells](../reports/rain-cell-trials.csv) |
| [`.\experiments\RESEARCH.bat`](RESEARCH.bat) | 區域調查 / District survey replication | [District CSV](../reports/district.csv) |
| [`.\experiments\REPRODUCE.bat`](REPRODUCE.bat) | 原始棋盤的 1,000 個世界 / Original 1,000-world board evaluation | [Board results](../app/docs/RESULTS.md) |

安裝工具在 [`scripts/INSTALL.bat`](../scripts/INSTALL.bat)。一般啟動會準備所需環境。The standard launch prepares the runtime automatically.

<a id="replay-runtime"></a>
## OpenBLAS 與重播結果 · OpenBLAS and the recorded results

在支援 x86-64-v3 的電腦上，`VERIFY.bat` 和 `experiments\RESEARCH.bat` 會為主程式和獨立決策程序選用 OpenBLAS 的 Haswell 核心。若無法確認處理器支援，則沿用自動選擇，逐位元組比對仍可能失敗。一般啟動方式不變。

OpenBLAS can round the same calculation differently on different CPUs, even
with one thread. In district world 56, change scenario, adaptive policy, seed 7,
QA and QB belong to the same class under the standard probes. Their final
probabilities are so close that rounding can reverse the winning label while
leaving the probe sequence unchanged. Small differences also affect the exact
pressure and forecast errors saved in the service and flood recordings.

On machines where the bundled NumPy detects x86-64-v3 support, `VERIFY.bat`
and `experiments\RESEARCH.bat` select the Haswell kernel before OpenBLAS
loads. Isolated decision processes use the same kernel. If support cannot be
confirmed, the launchers announce native dispatch and keep all comparisons
strict. Other launchers and direct Python runs retain their normal defaults.

To run only the evidence tests with the replay settings, open a fresh Windows
Command Prompt in `virtual-city` and run these commands. Close that prompt afterward
to discard the local environment settings.

```bat
call scripts\environment.cmd replay
"%BBPY%" -I -B -X utf8 -m pytest -q -p no:cacheprovider tests\test_evidence.py
```
