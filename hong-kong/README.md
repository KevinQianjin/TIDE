<h1 align="center">TIDE · 香港實景版</h1>

<p align="center"><strong>在香港十八區出一道水務盲題</strong><br>評委保管答案，AI 先交出位置，再預演未來 30 分鐘。</p>

<p align="center"><strong>繁體中文</strong> · <a href="README.en.md">English</a></p>

![從維港日景到中環夜景，再查看積水預測及漏水定位](docs/hong-kong.gif)

**[下載香港實景版 · Windows x64](https://github.com/KevinQianjin/TIDE/releases/download/autonomous-2026.12/TIDE-Hong-Kong-Windows-x64.zip)**　·　[評委操作](docs/CHALLENGE.md)　·　[自主選模與實測](docs/SELECTION.md)　·　[地圖來源](docs/SOURCES.md)　·　[虛擬城市版](https://github.com/KevinQianjin/TIDE/tree/main/virtual-city#readme)

**如果 AI 找對了每一處漏水，為甚麼仍會說證據不足？** 試一次 99% 測站可用率。讓 AI 鎖定判斷，點「未回應」查看哪些管段沒有量測，再請評委揭曉。你可以分開核對它找對多少處，以及它能否排除其他位置也有異常。

香港實景版在同一張地圖顯示公開地形、建築和雨水渠記錄。**供水線路為代理模型，故障與讀數由程式模擬。** 按住滑鼠右鍵拖曳或用雙指調整 3D 視角。按「2D」可俯視選線，按「3D」回到立體地圖。定位放大框保持俯視，方便核對管段。

## 開始

1. 在 Windows 11 x64 把便攜包完整解壓到可寫入的短路徑，開啟 **TIDE-AI**，雙擊 [START.bat](START.bat)。保留啟動視窗。預設使用 [本機 8900](http://127.0.0.1:8900/)，若已被佔用，以啟動視窗列出的網址為準。
2. 選「雨水渠」或「供水」，建立挑戰。自己試用可按「開啟評委視窗」。正式演示請讓評委使用另一部受信任的電腦及獨立副本，見[盲測指南](docs/CHALLENGE.md)。
3. 在評委地圖點選已有線段，拖動位置，逐點填寫 1–100% 的異常程度。也可以搜尋街道、管段編號或載入示例。每輪可設 0–96 個異常點，跨區不用切換。空白地圖不能新增管段。
4. 供水可調整用水量。雨水渠可選天文台資料、0–220 mm/h 全港降雨，或加入最多 32 個局部雨區。感測器可用率和量測雜訊分開設定。建議先用 100% 和標準 1×。
5. 評委按「封存真相」，大屏按「標準檢查」。可隨時暫停。診斷鎖定後，可預覽積水或漏水。評委揭曉並通過核對後，才可執行模擬方案及複查。結束時在啟動視窗按 Ctrl+C。

![揭曉前的積水預測，左側查看影響，右側核對診斷](docs/forecast-before.png)

## 第二輪，讓 AI 找失聯位置

把可用率改為 **37%**，雜訊改為 **1.5×**，按同一個「標準檢查」。評委保管設定。AI 從實際回覆估算訊號品質，按管網連通性選擇檢查方式。右側顯示當前模型和原因，展開「證據紀錄」可逐步重看。

![供水檢查中的測站回應、鄰域覆蓋和估算雜訊](docs/model-selection.png)

- **測站回應**是成功傳回資料的比例。**鄰域覆蓋**把這些管段及直接相連的管段計入，兩個百分比可以相差很大。
- 一條管道沒有回應時，鄰站的壓力、流量或水位變化能提示下一步。AI 可調派流動隊伍。圖模型只影響先查哪裏，報出故障前仍須取得那一段的獨立讀數。
- 同樣有 37% 測站回應，成片失聯時可能找不到任何相鄰訊號。檢查結束後，點「未回應」查看資料缺口。

## 第 5 版測試結果

測試在模型固定後進行。**嚴格成功**要求整題位置全中，而且揭曉前的證據足夠。每個系統各有 512 題，分別套用三檔雜訊。另以每套管網 1,728 題、九檔部分失聯程度測試**逐點召回**。

| 實驗條件 | 供水 | 雨水渠 |
| --- | ---: | ---: |
| 全站回應，1× 嚴格成功 | 512 / 512 · 100.00% | 511 / 512 · 99.80% |
| 全站回應，1.5× 嚴格成功 | 510 / 512 · 99.61% | 507 / 512 · 99.02% |
| 全站回應，2× 嚴格成功 | 464 / 512 · 90.63% | 412 / 512 · 80.47% |
| 部分失聯，故障召回 | 4,919 / 7,992 · 61.55% | 3,761 / 7,992 · 47.06% |
| 其中經補查找回的失聯故障 | 1,428 / 4,501 | 301 / 4,532 |

部分失聯時，兩套管網均無誤報，所有題目也都保留了未查明的範圍，嚴格成功為零。失聯的 1–4% 微弱故障尤其難找，供水找回 44／452 處，雨水渠 0／433 處。這些數字來自合成情境。固定使用 Hybrid 的逐點召回率與自動選模接近。

**同樣一半測站在線，結果可以相差多遠？** 在另一組逐題配對的測試中，測站零散失聯時，供水和雨水渠分別命中 96.79% 和 63.34% 的故障點。把同樣數量的失聯測站集中在一片區域，結果降至 56.25% 和 51.01%。每套管網各測 128 題，故障位置和程度保持相同。

<details>
<summary>按測站回應比例查看前版與第 5 版的逐點召回率</summary>

![供水和雨水渠在九檔可用率下的逐點召回率](docs/response-recall.svg)

每檔每個系統 192 題，各有一半零散失聯和一半集中失聯。前版和新版用同一批題目。第 5 版可以付費補測，總成本較高。上文的 128 題分布對照採用另一批獨立題目。

</details>

[查看分組成績、成本與訓練方法](docs/SELECTION.md) · [重算發佈版證據](tools/verify.py) · [在獨立副本重訓](tools/retrain.py) · [一次選模紀錄](docs/model-report.png)

## 怎樣看結果

| 畫面 | 能確認甚麼 |
| --- | --- |
| 診斷已鎖定 | AI 依據當下的量測列出位置。如果證據不足，會列出缺測範圍、複查仍有疑點的管段、漏檢風險等本輪原因。 |
| 綠勾「本題全部命中」 | 揭曉後確認位置集合完全一致，漏檢及誤報皆為零。未覆蓋的位置仍屬未知。 |
| 綠盾「完整定位成功」 | 位置全對，揭曉前也已通過完整的證據門檻。只有這個等級算入嚴格成功率。 |
| 漏檢或誤報 | 點選對照表查看位置。離線測站所屬的漏檢管段會標示缺測。 |
| 沒有感測讀數 | 可用率為 0% 時，系統不會猜測故障或生成水流預測。 |

[揭曉前的缺測說明](docs/coverage-lock.png) · [同一題揭曉後的全中結果](docs/coverage-result.png)

![供水模型在沙田站附近的漏水定位與放大框](docs/supply-closeup.png)

## 適用範圍

- **雨水渠**採用渠務署公開圖層的 135,248 段幾何資料。供水以道路和水務設施建立 62,709 段代理模型，其中 61,743 段可出題。沒有全港實際供水管線的竣工位置資料。參閱[區域覆蓋](docs/DISTRICTS.md)與[來源清單](data/sources.csv)。
- **合成研究展示**。故障、測站讀數、洪水範圍、壓力、維修及隊伍行程均為模型輸出。即使選用天文台降雨，畫面也不能用作實際防洪預報、施工定位或調度。
- Windows 須允許建立及刪除臨時 AppContainer。已內置 Python、地圖、求解器及介面，不需 RTX 即可使用。模型訓練、瀏覽器驗收和重新編譯另有開發依賴。
- 介面可切換繁體中文、English 和明暗模式。已揭曉的本機紀錄保存在 `records`，請留意驗證包會包括公開後的題目。

[第 4 版基線](docs/ADAPTIVE.md) · [早期基線](docs/VALIDATION.md) · [授權](licenses/) · [英文使用指南](docs/CHALLENGE.en.md)

## 地圖與離線使用

[維港日景](docs/hong-kong-3d.png) · [中環夜景](docs/hong-kong-night.png) · [未回應測站](docs/quiet-station.png) · [手機查閱](docs/mobile-station.png)

Windows 下載包已包含執行環境和地圖，可用封存雨量離線示範。選用最新天文台資料才需更新天氣。從 Git 取得程式碼時，請在 `hong-kong` 內執行 `START.bat`。首次會透過 GitHub 下載並核對同版 ZIP，補齊大型地圖及執行檔。也可先將完整的 `TIDE-Hong-Kong-Windows-x64.zip` 放在該目錄再啟動。重建原始 GIS 資料另需[來源及工具](docs/SOURCES.md)。

[CHEN Qianjin](https://github.com/KevinQianjin) · [TIDE 軟件授權](licenses/TIDE.txt) · [第三方權利聲明](licenses/README.md) · [兩版比較](https://github.com/KevinQianjin/TIDE#readme)

© The Government of the Hong Kong Special Administrative Region. Data from the Lands Department, Drainage Services Department, Water Supplies Department, Home Affairs Department and Hong Kong Observatory via [DATA.GOV.HK](https://data.gov.hk/en/terms-and-conditions), the [Common Spatial Data Infrastructure (CSDI) Portal](https://portal.csdi.gov.hk/csdi-webpage/doc/TNC) and departmental sites. The Government and the respective providers retain the intellectual property rights in their data. Processing, interpretation and simulation are by TIDE. No government endorsement is implied.
