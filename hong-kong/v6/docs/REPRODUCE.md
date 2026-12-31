# TIDE HK v6 · 本機重現 / Local reproduction

[繁體中文首頁](../README.md) · [English overview](../README.en.md) · [技術說明](V6.md) · [Technical notes](V6.en.md) · [Results](v6-results.html)

以下指令由解壓後的 `TIDE-HK-v6` 目錄執行。請用 Windows 11 x64 和可寫入的短路徑，先核對原包。開發測試請另用一份副本。範例都在本機執行。

Run PowerShell from the extracted `TIDE-HK-v6` directory on Windows 11 x64. Use a short writable path. Verify the original distribution first and keep a separate working copy for development. The commands below run locally.

Additional [development checks](DEVELOPMENT-CHECKS.md) cover analytical routing
budgets. Separate [development tools](DEVELOPMENT-TOOLS.md) cover simulation
clocks, portable packages and the proposed bilingual map guide. They supplement
the frozen release evidence and leave its scores unchanged. 額外開發檢查不會取代原有發佈驗證。

## 1 · 離線查驗 / Offline checks

```powershell
.\VERIFY.bat --quiet
```

驗證器檢查檔案清單和內容，在 `.run` 暫時還原舊版並執行原驗證。它會核對固定的訓練輸入與模型、檢查隔離紀錄、逐題重算評分與成本、重抽配對信賴區間、核對兩種語言的結果表，並重新執行每組每網一個預先指定的案例。留出原程式解壓大小以外的暫存空間。檔案清單可偵測意外更改，來源仍須自行信任。

The verifier checks file coverage and content, temporarily reconstructs v5 in `.run` and runs its original verification. It checks the frozen model inputs and weights, inspects isolation records, rebuilds scores and costs from all records, repeats the paired bootstrap, checks both languages and reruns one prespecified case per network per suite. Allow extra disk space for the temporary copy. A local checksum only detects changes relative to a trusted copy.

```powershell
$py = ".\runtime\python\python.exe"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
& $py -I -B -X utf8 -u -m unittest discover -s tests -p "test_*.py" -v
& $py -I -B -X utf8 -u tools\replay_six.py --suite stress --per-network 3
& $py -I -B -X utf8 -u tools\six_impact.py --audit
```

內置 Python 3.14.6 和 NumPy 2.5.5，日常使用及離線查驗毋須安裝訓練環境。部分測試啟動回環服務。要加大抽查，修改 `--per-network`。要重算全部策略的決策與逐次量測，使用下列長時間指令。此步是單程序，耗時遠高於查表校驗。

Python 3.14.6 and NumPy 2.5.5 are bundled. Inference and offline verification need no training packages. Some tests use loopback services. Increase `--per-network` for a larger deterministic sample. The optional single-process command below reruns every policy and sensor sequence, which takes substantially longer than verifying the saved results.

```powershell
& $py -I -B -X utf8 -u tools\replay_six.py --all
```

### 試題索引 / Trial index

| 組別 / Suite | 條件數 / Conditions | 策略數 / Arms | 內容 / Design |
| --- | ---: | ---: | --- |
| `regression` | 3,072 | 2 | 原有全站題 · Original full-response noise grid |
| `placed` | 4,224 | 2 | 原有可用率題 · Original availability grid |
| `network` | 4,224 | 4 | 新題及兩個消融對照 · Fresh availability grid and two ablations |
| `stress` | 24,576 | 3 | 新題及固定取樣時機 · Fresh noise grid and fixed-clock control |
| `layout` | 512 | 2 | 同題散落及成片失聯 · Paired scattered and clustered outages |
| `capacity` | 48 | 2 | 每題 96 處異常 · 96 faults per incident |
| `correlated` | 2,048 | 2 | 2× 時間相關雜訊 · Temporally correlated 2× noise |

兩套管網合計 38,704 組條件，110,432 次策略運行。同一場景可出現在不同雜訊、測站佈局或策略下。每組的 `.jsonl.gz` 含逐題紀錄，`.json` 含摘要，均在 [reports/autonomy](../reports/autonomy/)。[主規格](../reports/autonomy/protocol.json)固定種子、上限、來源、模型及評分。請勿重新寫入原規格。數值對照在同一程序執行，正式盲查另用 Windows 隔離程序。

Across both networks these are 38,704 conditions and 110,432 policy runs. Incidents recur across noise levels, layouts or policies. Each suite has a `.jsonl.gz` ledger and a `.json` summary under [reports/autonomy](../reports/autonomy/). The [protocol](../reports/autonomy/protocol.json) fixes seeds, limits, sources, models and grading. Preserve this record. Numeric comparisons run in process. Live blind challenges exercise Windows isolation separately.

### 額外抽樣 / Additional spot checks

主測試規格固定後，額外請 agy 的 Neon 選出兩個匿名類別各 8 個索引。它只收到每類的索引範圍和六組讀數相等與否的代號，沒有收到管網檔案、量測數值、出題設定或答案。選出的索引對應原有亂序佇列。下列[離線工具](../tools/six_spot.py)核對兩組相同讀數的輸出，再重算所選 16 組條件中的全部 48 次策略運行。這是額外抽查，不能擴大樣本數或改變正式評分。重現時無需 agy 或網絡連線。

After the main protocol was fixed, Neon in agy selected eight extra positions per anonymous class. It saw only index ranges and six symbols encoding equality of measurement streams. No network files, measurement values, settings or answers were supplied. The positions refer to the shuffled dispatch order. This [offline check](../tools/six_spot.py) checks both equivalent pairs and reruns all 48 policy runs for the selected 16 conditions. This supplemental check does not increase the sample size or change a grade. Reproduction requires neither agy nor an internet connection.

```powershell
& $py -I -B -X utf8 -u tools\six_spot.py
```

### 在開發副本比較 / Comparisons in a development copy

```powershell
& $py -I -B -X utf8 -u tools\six_bench.py --study network --label local --repeat 2 --seed 547210816 --workers 4
```

這項額外測試寫入 `.work/six-study/local-network`。使用新標籤可保留不同的本機結果。它不計入任何正式成績。
This example writes an extra development study to `.work/six-study/local-network`. Use distinct labels to retain multiple studies. These results do not contribute to release scores.

## 2 · 盲查、推演及複查 / Blind runs, forecasts and reinspection

```powershell
& $py -I -B -X utf8 -u tools\six_custody.py
& $py -I -B -X utf8 -u tools\six_challenge.py --replay
& $py -I -B -X utf8 -u tools\check_six_plans.py
& $py -I -B -X utf8 -u tools\six_impact.py --smoke
```

這些項目會用到臨時 AppContainer。關閉已佔用同一測試目錄的工作階段，讓程序正常完成清理。若無法隔離，測試應停止。先比較相同量測、不同封存的輸出，再跑每網 16 個簽署流程。可加 `--mode drain --case mixed` 單獨重播一種簽署流程。兩個三點推演為工程範例。額外的[處理成效規格](../reports/autonomy/impact-protocol.json)把每網 24 題各測兩個可用率。用 `--audit` 由[逐題紀錄](../reports/autonomy/impact.json)重算處理、效用和複查評分。`--smoke` 則另跑四個開發案例。新複查會獨立抽取雜訊。若想核對已公布案例，可加 `--replay` 代替 `--smoke`，按原合成量測種子重建兩套管網、兩種回應率合計四題的初查、推演、執行結果及有採取行動的複查。`--replay-all` 重建全部 96 組條件。

These checks use temporary AppContainers. Avoid parallel sessions in the same test directory and allow cleanup to finish. Failure to isolate must stop the test. The custody test compares changed commitments with identical readings. The signed test runs 16 flows per network. Add `--mode drain --case mixed` to that command for one replay. The two three-site forecasts are engineering fixtures. A separate [outcome protocol](../reports/autonomy/impact-protocol.json) repeats 24 incidents per network at two response rates. Use `--audit` to recompute actuators, utility and reinspection grades from the [recorded trials](../reports/autonomy/impact.json). The smoke test runs four development incidents. Each new review draws fresh noise. To replay recorded outcomes with their original synthetic draws, replace `--smoke` with `--replay`. This reconstructs four prespecified cases across both networks and response rates, including first inspection, predictions, outcomes and any post-action checks. Use `--replay-all` to rerun all 96 conditions.

## 3 · 瀏覽器及雙端測試 / Browser and two-window checks

開發副本需 Node.js 及 [ui](../ui/package.json) 和 [tools](../tools/package.json) 所列的依賴。本次使用 Node.js 24.24.0、esbuild 0.25.12、playwright-core 1.66.1 和本機 Chromium。若需安裝套件，請在開發副本中取得相應依賴。下例假設它們已安裝。將示意路徑換成本機相容的瀏覽器。

For development, install the dependencies listed in [ui](../ui/package.json) and [tools](../tools/package.json) in their respective directories. This build used Node.js 24.24.0, esbuild 0.25.12, playwright-core 1.66.1 and local Chromium. The example assumes dependencies are present. Substitute a compatible local executable.

```powershell
$env:TIDE_BROWSER = "C:\Tools\chrome-headless-shell.exe"
node ui\bundle-blind.cjs --test
& $py -I -B -X utf8 -u tools\six_parity.py
node tools\six_report_check.cjs
& $py -I -B -X utf8 -u tools\six_ui.py --port 8907 supply-normal-zh-full drain-normal-en-full
& $py -I -B -X utf8 -u tools\six_export.py supply-normal-zh-full drain-normal-en-full
$extra = "supply-noise200-zh-archive","drain-noise200-en-archive","supply-mixed-en-archive","drain-mixed-zh-archive"
& $py -I -B -X utf8 -u tools\six_ui.py --port 8908 @extra
& $py -I -B -X utf8 -u tools\six_export.py @extra
```

儀器測試逐一比較瀏覽器和 Python 的整數讀數。獨立報告測試使用離線瀏覽器。雙端測試使用本機 8907 和 8917，額外四題使用 8908 和 8918。測試使用臨時瀏覽器設定檔，將測試截圖及合成題收據寫入 `.work`。匯出核對先比對程式與資料依賴，再重播剛下載的測試題。切勿把個人憑證加入發佈包。若修改介面，使用 `node ui/bundle-blind.cjs` 重建，舊發佈包的雜湊將不再適用。

The parity test compares integer measurements from the browser and Python. The standalone report runs offline. The paired UI test uses loopback ports 8907 and 8917 for the first pair, then 8908 and 8918 for four more cases. It uses temporary browser profiles, saving screenshots and synthetic receipts in `.work`. The export check validates code and data dependencies before replaying those test downloads. Keep personal receipts private. If you change the UI, rebuild with `node ui/bundle-blind.cjs`. The original release checksums will no longer apply to the modified copy.

[副本核對](../tools/six_openings.py)需要已揭曉、完成預測的多點合成題，且至少有一個已查證位置，才有可獨立改動的定位紀錄。低回應率題有機會完全找不到位置，此時保留其原成績。它無法用來驗證不存在的定位欄位。一般題每份檢查 42 項，含水力測試的題目檢查 44 項。驗證副本不參與準確率統計。

[Altered-copy tests](../tools/six_openings.py) need an opened multi-site synthetic case with a forecast and at least one confirmed position. A new low-response case may find no site. Keep its original score. It cannot exercise checks on absent fields. Each standard receipt has 42 tests and each hydraulic receipt has 44. Modified copies are excluded from localization statistics.

### 重新產生列印版 / Regenerate the print editions

在開發副本完成驗證後，可執行 `node tools/six_print.cjs` 生成[繁體中文](v6-evaluation-zh-HK.pdf)和[英文](v6-evaluation-en.pdf)摘要。這會以本機資料重新產生並取代兩份 PDF。文件日期、字型及瀏覽器版本會影響檔案指紋，請保留原包以供比對。

After verification, run `node tools/six_print.cjs` on a development copy to regenerate the [Chinese](v6-evaluation-zh-HK.pdf) and [English](v6-evaluation-en.pdf) print editions. The command replaces both PDFs. Dates, fonts and browser versions affect the checksums. Retain the original package for comparison.

## 4 · 訓練及校準 / Training and calibration

只在獨立開發副本中進行。用內置 Python 產生特徵。訓練請以 `$devPy` 指定已配置相容版本的開發 Python。本次訓練使用 PyTorch 2.11.0+cu128、CUDA 12.8 和 NVIDIA GeForce RTX 5050 Laptop GPU。獨立水力核對使用 SciPy 1.18。若 Torch 位於另一個套件目錄，可用 `--torch-dir`。無 GPU 可選 `--cpu`。硬件和庫版本會影響浮點運算，請核對分數及排序。

Use a separate development copy. Generate features using the bundled runtime. Set `$devPy` to a compatible developer Python installation. The recorded fit used PyTorch 2.11.0+cu128, CUDA 12.8 and an NVIDIA GeForce RTX 5050 Laptop GPU. An independent hydraulic check used SciPy 1.18. Use `--torch-dir` for a separate PyTorch package directory, or `--cpu` for CPU training. Compare scores and ranks, allowing for floating-point variation across hardware and libraries.

```powershell
$devPy = "C:\Tools\Python314\python.exe"
& $devPy -I -B -X utf8 tools\check_six_field.py
foreach ($mode in "supply","drain") {
    $workers = if ($mode -eq "supply") { 3 } else { 7 }
    foreach ($part in "validation","calibration","train") {
        & $py -I -B -X utf8 -u tools\six_examples.py --mode $mode --split $part --workers $workers
        if ($LASTEXITCODE) { throw "Feature generation failed" }
    }
    & $devPy -I -B -X utf8 -u tools\train_six.py --mode $mode --trial attentionC --epochs 36
    if ($LASTEXITCODE) { throw "Training failed" }
    & $py -I -B -X utf8 -u tools\six_dispatch.py --mode $mode --count 1536 --workers 4
    if ($LASTEXITCODE) { throw "Calibration failed" }
}
```

每網各有 4,096 個訓練、768 個驗證及 1,536 個校準情境。訓練輸出在 `.work/six-train`。預設補查校準使用已安裝權重，另跑 1,536 條路徑。若研究新模型，於開發副本訓練時加入 `--install` 後再校準，補查校準亦可加入 `--install`。這些選項會取代相應的模型或報告。從公開圖重新生成排水算子可用開發 Python 執行 `tools/build_six_field.py`，亦會寫入資料檔。上述更新均需另作驗收，不能套用本版成績。

Each network uses 4,096 training, 768 validation and 1,536 calibration scenarios. Training artifacts go to `.work/six-train`. The dispatch calibration uses the installed weights for another 1,536 paths. To test new weights, use `--install` during training in the development copy before recalibrating. Dispatch also accepts `--install`. These options replace model files or reports. Running `tools/build_six_field.py` with the developer Python rebuilds the drainage operator from the public graph and overwrites data files. Changes require fresh evaluation.

## 5 · 封裝範圍 / Package scope

```powershell
& $py -I -B -X utf8 -u tools\package.py --dry-run
```

先檢查選定的檔案數量與大小。正式封裝省略 `--dry-run`。只包含香港版程式、地圖、模型、執行環境、說明及驗收資料。排除工作目錄、個別挑戰紀錄、相依套件快取及臨時資料。
Check the selected file count and size before packaging. Omit `--dry-run` to create an archive. The package contains the Hong Kong software, maps, models, runtime, documentation and evaluation evidence. Working directories, personal challenge records, package caches and temporary data are excluded.
