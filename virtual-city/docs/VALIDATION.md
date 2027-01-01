# 開發與驗證 · Development and checks

## 本機啟動 · Local launch

Use a writable folder on Windows 10 or 11 x64 with Windows PowerShell, `tar.exe` and a WebGL 2 browser. Extract the whole archive. `START.bat` opens Traditional Chinese and `START-EN.bat` opens English. For a dedicated Chrome or Edge window that requests the high-performance GPU, use `START-RTX.bat` or `START-RTX.bat --lang en`. The actual adapter depends on the system.

首次啟動會驗證及解壓隨附的 Python 與相依套件。預設只開放本機。連接埠被佔用時可執行 `START.bat --port 0`。關閉命令視窗或按 Ctrl+C 即可停止。

For connection-refused errors, changed local URLs, or the difference between a
startup check and a running demo, see [local startup help / 本機啟動說明](STARTUP.md).

## 驗證 · Verification

Run these in the `virtual-city` directory of a source checkout. [Research launchers](../experiments/README.md) and [reference reports](../reports/README.md) are indexed separately. In older release ZIPs, run the research launchers from the edition root without the `experiments\` prefix. Only the optional browser tests and frontend development require Node.js.

For exact replay across different CPUs, see [OpenBLAS and the recorded results](../experiments/README.md#replay-runtime).
不同處理器的逐位元組重播設定請參閱 [OpenBLAS 與重播結果](../experiments/README.md#replay-runtime)。

| Command | Purpose |
| --- | --- |
| `START.bat --check --port 0` | Prepare the offline runtime, test the local server and exit. |
| `START-RTX.bat --check --port 0` | Report the active WebGL 2 adapter as well. |
| `VERIFY.bat` | Check bundled dependencies, run the Python tests, verify the original board model and check its report. The first run builds three reference tables locally. |
| `experiments\SERVICE.bat` | Replay 1,024 supply cases and the previous drainage benchmark using the original district meters. Check that identical observations give identical decisions across hidden setups. |

### Event-feed lifecycle

```powershell
.\runtime\python\python.exe -I -B -X utf8 -m pytest -q -p no:cacheprovider tests/test_events.py tests/test_protocol.py
```

The WebSocket feed sends revision numbers only. After its existing origin and
pairing checks, it observes client disconnection while waiting for a revision
change or the existing idle heartbeat. Disconnection releases the handler and
its wait tasks without waiting for that heartbeat. Client frames do not become
operations. HTTP operation validation and model state remain unchanged.

The regressions use real loopback WebSocket connections for closed/active
client shutdown, reconnects, notifications to another client, idle heartbeats,
pairing-key validation and origin rejection. Nonlocal-peer classification is
exercised through a local ASGI wrapper; this does not certify physical LAN
devices. The browser-test runner also fails if its owned server cannot stop
cleanly, so a successful browser interaction does not hide a cleanup failure.

## 完整查證與重播 · Full verification and replay

`START.bat` and `START-EN.bat` use full verification for drainage. The simulation changes the water feed after the second sample of the shared meter. The observer must test each proposed site and check a clear inlet when one exists. The supply workflow is unchanged.

雨水渠預設為完整查證（`pulsed`）。`--drain-policy original` 重播上一次精密量測版本，`--drain-policy limited` 僅用於比較提早停查的取捨。各版本皆把未確定的案例計為失敗。詳見[驗收報告](../reports/economy-validation.md)。

Run the following from the `virtual-city` directory after the first launch. Each evaluation compares its output with the committed results. The 20,000-case evaluation also runs the previous fixtures and independent controls. No GPU is required.

```powershell
$env:OPENBLAS_NUM_THREADS="1"
$env:MKL_NUM_THREADS="1"
$env:OMP_NUM_THREADS="1"
.\runtime\python\python.exe -I -B -X utf8 docs\examples\d10.py
.\runtime\python\python.exe -I -B -X utf8 experiments\economy_boundary.py
.\runtime\python\python.exe -I -B -X utf8 experiments\economy_service.py
.\runtime\python\python.exe -I -B -X utf8 experiments\economy_eval.py
.\runtime\python\python.exe -I -B -X utf8 experiments\economy_controls.py
```

| Evidence | How to read it |
| --- | --- |
| [D10 replay](examples/d10.json) | Sensor seed 26. The first command prints this example for comparison. Minute 15 is 900 seconds on the forecast timeline. |
| [Supply visits](../reports/service.csv) | Filter to `task=supply`. Count `exact` matches and average `visits` over every case in each `count` group. |
| [Drainage visits](../reports/economy-holdout.csv) | Filter to `group=light` and `model=pulsed`. Count each case ID once. The other models are paired comparisons. |
| [End-to-end drainage](../reports/economy-service.json) | The `pulsed` section covers 256 cases with forecasts, simulated work and verification. The 20,000-case set assesses localization only. |
| [Previous precision policy](../reports/precision-validation.md) | Calibration and validation for the policy that precedes full verification. The CLI name `original` refers to this policy. |

The fault-count comparison in each README uses exact site sets. An incorrect size alone does not invalidate a correct location set. The test fixtures simulate isolated circuits with preinstalled synchronized water feeds. Read the [calibration sensitivity results](../reports/economy-controls.json) before interpreting the reported visit counts.

## 原始碼 · From source

The browser build is included. To rebuild it, use Node.js 22.12+ and npm in `frontend/`.

```sh
npm ci
npm run check
npm test
npm run build
```

`npm test` runs the renderer startup and output isolation unit tests, then
the weather motion checks. It needs no browser or running server.
For an isolated preview and browser-based shader startup checks, see
[renderer startup / 畫面初始化](RENDERER-STARTUP.md). The packaged browser assets
can remain intact while testing a source change.

`npm test` 會先測試渲染器啟動和輸出目錄隔離，再檢查天氣動畫。
以上測試不需啟動瀏覽器或伺服器。實際瀏覽器測試請參閱
[畫面初始化](RENDERER-STARTUP.md)。

<a id="test-output"></a>

### 本機測試輸出 · Local test output

Node checks in `tests/` save new results under
`.work/test-runs/<script>-<unique suffix>/`. Look for **Test output** in the
terminal. Each invocation gets its own directory, even if another copy is
running. JSON, screenshots, generated test bundles and any recordings stay
together. The labelled startup profiler retains its separate
`.work/startup-profiles/<label>/` folders.

The first artifact creates `run.json` with the entry script and Node version.
For runs launched through `tests/run_ui.py`, the browser section records the
frontend type, SHA-256 of its `index.html`, drainage policy and fixed sensor
seed (null when random). The index digest identifies the entry page only.
Browser profiles are temporary. Keep local outputs out of commits.

Check `outcome.json` before using a report. A check can save JSON and then
fail an assertion. Standalone Node checks write the outcome on exit. The
private browser runner waits for server shutdown before recording a pass.
It also records timeouts, interruptions and runner errors, even if the check
failed before saving any artifacts. A missing outcome means the check is
still running, stopped abruptly or predates this tracking.

For example, run these commands from `virtual-city` after installing the
frontend dependencies and preparing the Windows runtime. The first checks
the output paths, the second compares JavaScript and Python storm routing,
and the last two exercise the browser using temporary loopback servers.

```powershell
node --test tests/run-output.test.mjs
node tests/storm.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py parity.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py --drain-policy original parity.mjs
```

The first browser run uses the default `pulsed` policy. The second replays the
previous `original` policy. In the fixed-seed parity case these require four
and five drain visits respectively. The [archived run](../reports/parity.json)
matches the latter. Put the runner option before the script name. Arguments
after the name go to the script unchanged.

在 `tests/` 執行 Node 測試後，可在終端機的 **Test output** 找到本次輸出目錄。
同一測試同時執行也會分開儲存。結果、截圖及錄影保留在 `.work/test-runs/`，
不會覆寫 `reports/` 內的參考資料。請先查看 `outcome.json`，因為寫入結果後
測試仍可能失敗。瀏覽器測試須待測試伺服器正常關閉後才會記錄成功。
若沒有此檔案，測試可能仍在執行、突然中斷或早於此功能推出。
啟動效能測試仍按標籤儲存在 `.work/startup-profiles/`。
首次輸出時，`run.json` 會記錄腳本及 Node 版本。透過測試伺服器執行時，還會記錄
前端類別、入口頁摘要、排水策略及固定感測種子。上述兩次瀏覽器測試分別
使用預設的 `pulsed` 和上一版 `original`，排水檢查分別為四次及五次。
若要對照舊版紀錄，請把 `--drain-policy original` 放在腳本名稱前。

### 比對測試紀錄 · Compare saved runs

From `virtual-city`, compare the latest saved reports with their published
counterparts. These commands only read local files. The first uses the
storm and parity runs above. The second prints every parity difference
as JSON for another tool.

```powershell
.\runtime\python\python.exe -I -B -X utf8 scripts\compare_runs.py --latest storm.mjs parity.mjs
.\runtime\python\python.exe -I -B -X utf8 scripts\compare_runs.py --latest parity.mjs --json
```

To compare two local runs, use the folder names printed beside **Test output**
or their full paths. After running both parity commands, this example uses
the older of the two most recent directories as the reference.

```powershell
$runs = Get-ChildItem .work\test-runs\parity-* -Directory | Sort-Object LastWriteTime -Descending
.\runtime\python\python.exe -I -B -X utf8 scripts\compare_runs.py --against ($runs[1].FullName) ($runs[0].FullName)
```

Both local runs must come from the same script and contain the same report
names. The output shows the reference first, then the observed values.
For example, `/drains/checks  5 -> 4` is the change in the parity case
from the original policy to the pulsed policy. Check the displayed policy,
seed and frontend before interpreting a difference. Live traffic counts,
recording timings and floating-point results can vary across runs.

| Exit | Meaning |
| --- | --- |
| `0` | All selected result JSON files match byte for byte. |
| `1` | At least one file differs. `FORMAT` means equal JSON values with different bytes. |
| `2` | A run failed, is unverified or invalid, or has no comparable reference. |

`--latest` uses directory modification time, including unfinished folders.
It never falls back to an earlier success. For a stable comparison, pass an
explicit folder. Each local input, including a local reference, needs
`run.json`, the result files and an `outcome.json` with `status` set to
`passed` and `exitCode` set to `0`. Rerun older checks to get a verified
result. The byte match excludes metadata, screenshots and videos.

在 `virtual-city` 執行上述指令，可唯讀比對本機測試和已發佈的 JSON 紀錄。
`--latest` 按目錄修改時間選取最近一次輸出，可能包含未完成的測試。
要重複比對同一組結果，可指定目錄名稱。以 `--against` 指定另一個同腳本
的本機紀錄作基準，變化按「基準 → 本次」顯示。請核對策略、種子及前端版本。
結束碼 `0` 代表結果逐位元組相同，`1` 代表有差異（包括格式差異），
`2` 代表測試失敗、未能確認成功、輸入有誤或缺少對照。所有本機紀錄
（包括本機基準）的 `outcome.json` 都必須顯示 `passed` 且結束碼為 `0`。
若最新一次未通過，工具不會改用上一次成功的結果。舊版紀錄需重新執行測試。
比對不包括截圖、影片和執行環境資料。

### Python 開發環境 · Python development

For a Python development environment, activate a virtual environment with Python 3.11+ and run these commands from the `virtual-city` directory.

```sh
python -m pip install -r requirements.txt
cd app
python -m harbour.server --open --lang en
```

## 模擬範圍 · What is simulated

[Supply](../app/harbour/supply.py) and [drainage](../app/harbour/flood/dispatch.py) use separate physical models. The operator chooses the hidden scenario. The [decision process](../app/harbour/decision.py) receives sensor responses, selects inspections and can report uncertainty. The city displays the predicted outcome before the operator confirms an intervention. A fresh check then measures the simulated result.

The [recorded trials](../reports/) and [board benchmark](../app/docs/RESULTS.md) describe different tasks. The city, weather and sensors are synthetic. No municipal telemetry or live weather feed is involved.
