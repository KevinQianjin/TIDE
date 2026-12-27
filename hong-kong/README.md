<h1 align="center">TIDE · 香港版 v6</h1>

<p align="center"><strong>在全港十八區出一道水務盲題</strong><br>你保管答案。AI 靠測站讀數找出異常，先預測未來 30 分鐘，再揭曉和複查。</p>

<p align="center"><strong>繁體中文</strong> · <a href="README.en.md">English</a></p>

![雨水渠及供水示範，從維港到中環](docs/hong-kong.gif)

**[開始使用](START.bat)**　·　[評委操作](docs/CHALLENGE.md)　·　[互動報告](docs/v6-results.html)　·　[四頁 PDF](docs/v6-evaluation-zh-HK.pdf)　·　[驗收數據](docs/V6.md)　·　[地圖來源](docs/SOURCES.md)

有三處管道出了問題。AI 找到了兩處，還值得再派人查第三處嗎？你可以在同一張地圖觀察它怎樣縮小範圍，查看每次到場的證據，再核對有沒有漏檢。出題時只有評委知道故障數量。

香港雨水渠採用渠務署公開的 **135,248 段渠線**。供水使用道路和水務設施建立的代理網絡，共 62,709 段，其中 61,743 段可出題。故障、量測和水流均為合成模擬。地圖支援 2D 選線和 3D 查看建築及地形。

**[下載香港版 v6 · Windows](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/TIDE-Hong-Kong-v6-Windows-x64.zip)** · [下載互動報告](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/v6-results.html) · [SHA-256](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/SHA256SUMS.txt)

從 Git 取得的原始碼會在首次啟動時核對發佈包並補齊執行環境和大型資料。要離線補齊，可把 ZIP 放在 `GET-ASSETS.cmd` 旁邊再啟動。互動報告下載後用瀏覽器開啟。

## 第一次使用

1. 在 Windows 11 x64 完整解壓至可寫入的短路徑，進入 `TIDE-HK-v6`，雙擊 **[START.bat](START.bat)**，保留啟動視窗。本機預設使用 [8906](http://127.0.0.1:8906/)。若埠已被佔用，請以視窗顯示的網址為準。地圖、模型和執行環境已內置，日常使用無需 RTX。
2. 選「雨水渠」或「供水」，按「建立挑戰」。同機試玩可按「開啟評委視窗」。正式演示建議兩部電腦分開保管出題和展示，詳見[評委操作](docs/CHALLENGE.md)。
3. 在評委地圖選已有管段，逐一設定位置與程度，可跨區設 0–96 處。試把雨水渠 `SWD4061772` 設為 27%，`SWD7061807` 設為 3%，降雨 90 mm/h，測站可用率 100%，標準雜訊 1×。供水可調用水量，雨水渠也可加入局部雨區或選擇天文台快照。
4. 按「封存並啟動檢查」，保持評委視窗開啟。展示端自動選擇取樣和補查方式。可暫停、加速和重播。點選管段編號可查看放大位置。
5. 診斷鎖定後，先看漏水或積水預測。評委另存憑證再揭曉。核對通過後便可執行模擬方案，由新一輪盲查確認效果。結束時在啟動視窗按 Ctrl+C。

![檢查中的位置、已查證數量與下一步理由](docs/v6-active-zh.png)

## 第二輪試試失聯和強干擾

把測站可用率改為 **37%**，雜訊設為 **1.5×**。點「未回應」看哪些管段缺乏資料。v6 會從鄰站的水力反應推斷哪裏值得補查。確認一處故障仍須有該處的直接量測。如果整片區域沒有訊號，系統會保留未知範圍。可用率為 0% 時沒有診斷位置或水流預測。

再試 **100% 和 2×**。系統會根據已有證據調整取樣時機，每次到場仍只讀三次水位。展開「證據紀錄」可重看當時的判斷。預測採用鎖定時的估計，揭曉後仍可查看原預測。

![揭曉前，同一張地圖左側查看積水和方案，右側核對證據](docs/v6-forecast-zh.png)

## v5 與 v6 的同題結果

每套管網各有 **4,096 道全新全站回應題**，每題設 0、1、2、3、4、6、9 或 12 處異常，同一批題目在三檔雜訊下重測。完整成功要求所有管段全中、無誤報，而且揭曉前已通過證據門檻。空白題須正確判斷無異常。誤報按多報的管段數計，到場包含重測。

<!-- six:results -->

| 條件 | v5 | v6 完整成功 | 平均到場 · v5 → v6 | v6 誤報 |
| --- | ---: | ---: | ---: | ---: |
| 供水 · 1× | 99.95% | 4,095/4,096 · 99.98% | 6.77 → 6.75 | 0 |
| 供水 · 1.5× | 99.61% | 4,093/4,096 · 99.93% | 11.10 → 9.66 | 0 |
| 供水 · 2× | 92.31% | 4,075/4,096 · 99.49% | 14.48 → 11.45 | 0 |
| 雨水渠 · 1× | 99.95% | 4,096/4,096 · 100.00% | 6.83 → 6.81 | 0 |
| 雨水渠 · 1.5× | 99.80% | 4,087/4,096 · 99.78% | 11.84 → 10.20 | 0 |
| 雨水渠 · 2× | 82.45% | 4,080/4,096 · 99.61% | 14.81 → 11.75 | 0 |

### 部分失聯，另計找回多少故障

| 管網 | v6 逐點召回 | v5 失聯區找回 | v6 失聯區找回 | 平均補查 · v5 → v6 |
| --- | ---: | ---: | ---: | ---: |
| 供水 | 5,045/7,992 · 63.13% | 1,426/4,526 · 31.51% | 1,579/4,526 · 34.89% | 2.95 → 4.81 |
| 雨水渠 | 3,857/7,992 · 48.26% | 289/4,534 · 6.37% | 399/4,534 · 8.80% | 7.07 → 1.05 |

<!-- /six:results -->

部分失聯另測每網 1,728 題，包含九檔可用率和兩種失聯分布。這些題目的完整成功率均為零。即使揭曉後看見綠勾「本題全部命中」，仍可能有未覆蓋的區域。只有綠盾「完整定位成功」計入完整成功。

**96 處同時異常另測**。全站回應時兩網在 1× 各通過 8/8 題。2× 時各找對 767/768 處，但每題到達 204 步上限仍未能確定，整題各為 0/8。

在瀏覽器打開 [v6-results.html](docs/v6-results.html)，可比較不同雜訊、故障數、最輕故障程度和相同補查上限。展開「逐題比較處理成效」，切換 100% 和 37% 回應率，可看同一事故的建議、施工成本、預測與揭曉後的模擬結果。可直接點選「損失增加」或「溢流增加」查看建議失準或有取捨的案例。舊題回歸、96 處故障、成本、失敗案例和信賴區間見[技術報告](docs/V6.md)。

## 本機查驗和使用限制

- **[VERIFY.bat](VERIFY.bat)** 核對本機檔案、舊版原始基準及 v6 逐題評分。它會在 `.run` 暫存一份舊版，完成後移除。查驗個別挑戰請使用評委保存的憑證和該題驗證包。
- Windows 須允許建立及移除臨時 AppContainer。出題設定與答案由評委保留到揭曉。推理程序只取得公開管網、量測規格、模型及整數讀數。從回應站數和讀數起伏可推斷部分條件。
- 使用封存雨量可離線示範。更新天文台資料需網絡連線。已揭曉的題目會保存在本機 `records` 和匯出紀錄中。
- **研究示範用途**。實際供水竣工位置、現場量測與真實故障標籤均未接入。即使採用真實雨量，結果也不能用作防洪預報、施工定位或實際調度。

[十八區資料](docs/DISTRICTS.md) · [資料清單](data/sources.csv) · [v5 歷史基線](docs/SELECTION.md) · [v4 歷史基線](docs/ADAPTIVE.md) · [早期驗證](docs/VALIDATION.md)

[CHEN Qianjin](https://github.com/KevinQianjin) · [TIDE 軟件授權](licenses/TIDE.txt) · [第三方權利聲明](licenses/README.md)

© The Government of the Hong Kong Special Administrative Region. Data from the Lands Department, Drainage Services Department, Water Supplies Department, Home Affairs Department and Hong Kong Observatory via [DATA.GOV.HK](https://data.gov.hk/en/terms-and-conditions), the [Common Spatial Data Infrastructure (CSDI) Portal](https://portal.csdi.gov.hk/csdi-webpage/doc/TNC) and departmental sites. The Government and the respective providers retain the intellectual property rights in their data. Processing, interpretation and simulation are by TIDE. No government endorsement is implied.
