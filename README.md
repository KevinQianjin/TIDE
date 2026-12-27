<h1 align="center">TIDE</h1>

<p align="center"><strong>城市供排水世界模型</strong><br>地下哪裏出了問題？如果現在處理，半小時後的街道會有甚麼不同？</p>

<p align="center"><strong>繁體中文</strong> · <a href="README.en.md">English</a> · <a href="https://github.com/KevinQianjin/TIDE/releases/tag/hong-kong-v6.0.0">下載與版本紀錄</a></p>

TIDE 讓你在地圖上埋下一個或多個故障。AI 根據有雜訊的讀數選擇檢查位置，鎖定診斷後預演不同處理方式。兩個版本都支援供水漏水、雨水渠堵塞、30 分鐘推演與處理後複查，**可分開下載和運行**。

| 想體驗甚麼 | Windows x64 下載 | 解壓後啟動 |
| --- | --- | --- |
| 在街頭看爆管、積水與疏通效果 | **[虛擬城市版 · 83 MB](https://github.com/KevinQianjin/TIDE/releases/download/autonomous-2026.12/TIDE-Virtual-City-Windows-x64.zip)** | `virtual-city\START.bat` |
| 在香港十八區出題，核對 AI 的證據 | **[香港實景版 v6 · 513 MB](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/TIDE-Hong-Kong-v6-Windows-x64.zip)** | `TIDE-HK-v6\START.bat` |

完整解壓所選的 ZIP，保留啟動視窗，以支援 WebGL 2 的 Chrome 或 Edge 操作。兩版皆有繁體中文及 English。離線演示可使用內附資料。

SHA-256 · [香港版 v6](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/SHA256SUMS.txt) · [虛擬城市版](https://github.com/KevinQianjin/TIDE/releases/download/autonomous-2026.12/SHA256SUMS.txt)

## 01　虛擬城市版

![虛擬海港城市的日夜、區域掃描、爆管和沙井溢流](virtual-city/docs/media/tide.gif)

**同一場雨，兩種處理結果。** 在 3D 海港城市指定一段雨水渠，讓 AI 從區域初查追到單井。把時間軸停在第 15 分鐘，比較維持原狀和疏通抽水後，同一個街口的積水有多深。

- **供水**　逐點設定漏水程度，沿地下掃描查看檢查進度，再從街景放大框查看噴水與漏水。
- **雨水渠**　調整降雨、設定多點堵塞，沿地形觀察溢流、路面積水和交通反應。
- **場景**　切換時段、跟拍車輛或行人，讓觀眾從街道視角理解地下故障。城市、管網與天氣均為合成場景。

適用於 Windows 10 / 11 x64。可用 `START-EN.bat` 直接進入英文介面。

**[虛擬城市操作與示範](virtual-city/README.md)**　·　[實驗與驗證](virtual-city/docs/VALIDATION.md)　·　[程式碼](virtual-city/)

## 02　香港實景版

![香港維港日景與中環夜景、雨水渠積水預測和供水定位](hong-kong/docs/hong-kong.gif)

**香港版 v6 會根據訊號強弱選擇取樣時間。** 設定好管段和嚴重程度，按一次「標準檢查」。AI 先比較鄰站讀數，再決定去哪裏量測或複查。鎖定診斷後，評委可以先看 30 分鐘推演，再揭曉答案、執行模擬方案及重新檢查。

| 全站回應的合成盲測 | 標準雜訊 · v6 | 兩倍雜訊 · v5 → v6 | 兩倍雜訊 · 平均到場次數 |
| --- | ---: | ---: | ---: |
| 供水 | 4,095 / 4,096 | 92.31% → **99.49%** | 14.48 → 11.45 |
| 雨水渠 | 4,096 / 4,096 | 82.45% → **99.61%** | 14.81 → 11.75 |

每個管網各有 4,096 個新情境，同題更換雜訊。漏檢、誤報和未確定都算失敗。1.5× 雜訊下，雨水渠比 v5 少通過 1 題。另測九檔部分失聯時，供水找回全部故障的 63.13%，雨水渠找回 48.26%，沒有一題達到全網完整查證。**測站覆蓋會直接影響結果。**

[下載中英文互動報告](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/v6-results.html) · [四頁摘要 PDF](hong-kong/docs/v6-evaluation-zh-HK.pdf) · [訓練、對照試驗與限制](hong-kong/docs/V6.md) · [檢查畫面](hong-kong/docs/v6-active-zh.png)

**試用 37% 測站回應率。** 在評委端跨區選取管段並設定多個異常點。按「未回應」查看盲區，在揭曉前比較不處理和施工後的預測，再核對哪些位置真正得到查證。

- **地圖**　同一張 3D 地圖涵蓋十八區，呈現公開建築和地形。可切到 2D 精確選線，無須切換小區。
- **雨水渠**　使用渠務署公開記錄中的 135,248 段幾何資料。可使用天文台雨量資料、自訂雨強及局部雨區。
- **供水**　沿道路與公開水務設施建立代理網絡，有 61,743 條可選線段。**實景指香港地理資料，供水走線未經實地測繪。**
- **盲測**　評委保管答案，可調整測站可用率與 1×、1.5×、2× 雜訊。綠勾代表本題位置全中，綠盾還要求揭曉前已有足夠證據。可匯出憑證及重播核對。

適用於支援 AppContainer 的 Windows 11 x64。第一次試用可在同一台電腦開啟評委視窗。正式展示建議評委使用另一台可信任電腦。

**[香港版操作與示範](hong-kong/README.md)**　·　[評委手冊](hong-kong/docs/CHALLENGE.md)　·　[過往基線](hong-kong/docs/SELECTION.md)　·　[地圖出處](hong-kong/docs/SOURCES.md)　·　[程式碼](hong-kong/)

## 使用範圍與原始碼

兩版的故障、讀數和預測均為合成模擬。即使使用真實降雨輸入，結果也僅供研究及展示，不能用於防洪預警、施工定位或現場調度。兩版的測試情境與檢查成本不同，請按各自的測試說明解讀。香港版的[獨立 SWMM 對照](hong-kong/docs/VALIDATION.md)有 550 / 694 批未達 0.1% 水量連續性誤差門檻，故障定位成績不能用來證明積水深度準確。

從 Git 取得專案時，進入 `virtual-city` 或 `hong-kong` 啟動。香港版第一次啟動會從本次發佈下載對應 ZIP，核對 SHA-256 後只補齊缺少的大型資料和執行檔。要離線使用，請直接下載上方的 Windows 版。

## 作者與來源

由 [CHEN Qianjin](https://github.com/KevinQianjin) 開發。世界模型工作源自 [BLACK BOX / MTTWorldModel](https://github.com/RioluMeltan/MTTWorldModel)，介面採用 [Liquid Glass](https://github.com/bilalgursen/liquid-glass)。[MIT](LICENSE) 涵蓋 TIDE 的原創程式及文件。第三方程式、素材和政府資料各自保留權利，詳見[虛擬城市授權](virtual-city/licenses/README.md)及[香港版授權](hong-kong/licenses/README.md)。

© The Government of the Hong Kong Special Administrative Region. Data from the Lands Department, Drainage Services Department, Water Supplies Department, Home Affairs Department and Hong Kong Observatory via [DATA.GOV.HK](https://data.gov.hk/en/terms-and-conditions), the [Common Spatial Data Infrastructure (CSDI) Portal](https://portal.csdi.gov.hk/csdi-webpage/doc/TNC) and departmental sites. The Government and the respective providers retain the intellectual property rights in their data. Processing, interpretation and simulation are by TIDE. No government endorsement is implied.
