<h1 align="center">TIDE</h1>

<p align="center"><strong>城市供排水世界模型</strong><br>在地圖上藏起故障，看 AI 如何查證，再預演未來 30 分鐘的水流。</p>

<p align="center"><strong>繁體中文</strong> · <a href="README.en.md">English</a> · <a href="https://github.com/KevinQianjin/TIDE/releases/tag/hong-kong-v9.0.0">V9 發佈說明</a> · <a href="https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v9.0.0/TIDE-Hong-Kong-v9-Results.html">離線成績報告</a></p>

## 下載與啟動

| 想做甚麼 | Windows x64 完整版 | 解壓後雙擊 |
| --- | --- | --- |
| 用香港十八區的公開渠圖出題，逐步核對 AI 的判斷 | **[香港實景版 V9 · 523 MB](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v9.0.0/TIDE-Hong-Kong-v9-Windows-x64.zip)** | `TIDE-HK-v9\TIDE-V9.bat` |
| 在 3D 海港街頭觀察爆管、積水與疏通效果 | **[虛擬城市版 · 83 MB](https://github.com/KevinQianjin/TIDE/releases/download/autonomous-2026.12/TIDE-Virtual-City-Windows-x64.zip)** | `virtual-city\START.bat` |

兩版可獨立執行，均支援繁體中文及英文。完整解壓所選 ZIP 到可寫入的短路徑，保留啟動視窗，用支援 WebGL 2 的 Chrome 或 Edge 操作。V9 已包含地圖、管網和 Python，毋須先安裝 V6。

**SHA-256**　[香港版 V9](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v9.0.0/SHA256SUMS.txt) · [虛擬城市版](https://github.com/KevinQianjin/TIDE/releases/download/autonomous-2026.12/SHA256SUMS.txt)　｜　[所有版本](https://github.com/KevinQianjin/TIDE/releases)

## 香港實景版 V9

![香港維港和中環的日夜地圖、雨水渠積水預測及供水定位](hong-kong/v6/docs/hong-kong.gif)

**同一個堵塞，測站失聯後還找得到嗎？** 先在 2D 地圖選取相隔幾區的管段，再切回 3D 觀察。雨水渠採用香港渠務署公開記錄中的 **135,248 段渠線**。供水網由道路和公開水務設施推算，有 61,743 條可選管段。

1. 在評委端設定各點的異常程度。雨水渠可選天文台雨量或自訂降雨，第一次可試 90 mm/h。
2. 先讓全部測站回應，再試 37% 可用率。按「封存並啟動檢查」，用「未回應」查看盲區。AI 只取得公開模型及獲准讀數。
3. AI 鎖定結果後，先看 30 分鐘推演，再揭曉答案。比較處理方案，模擬疏通或維修，最後用新量測複查。

V9 在原有檢查完成後，把單井量測與同區水力訊號合併。**已確診失聯堵塞的程度誤差下降 24.1%，失聯找回率維持 8.56%。** 每題的檢查次數與成本均未增加。

| 3,456 題部分失聯雨水渠盲測 | 同題基線 | V9 |
| --- | ---: | ---: |
| 失聯堵塞找回 | 782 / 9,138 | 782 / 9,138 |
| 全部堵塞召回率 | 47.72% | 47.72% |
| 平均現場檢查 | 11.068 | 11.068 |
| 已確診失聯堵塞的程度平均絕對誤差 | 0.6013 個百分點 | **0.4565 個百分點** |

<details>
<summary><strong>這項改善對全港預測有多大影響？</strong></summary>

只有 544 題含已確診的失聯堵塞。計入整區失聯與漏檢後，90 和 180 mm/h 雨量下的全網溢流量絕對誤差分別下降 **0.366% 和 0.285%**。單看上述確診分區，降幅為 29.1% 和 28.3%。

1,264 題的管段集合完全吻合，按原規則達到全網查證且完全正確的有 0 題。沒有誤報，六項定位指標均未達第一檔目標。另有 61,744 道歷史回歸題通過，未納入新題計分。

[評分口徑及分組](hong-kong/v9/RESULTS.md) · [全網影響](hong-kong/v9/results/network-effect.json) · [歷史回歸](hong-kong/v9/results/history.json)

</details>

使用支援 AppContainer 的 Windows 11 x64。用 `TIDE-V9-JUDGE.bat` 啟動獨立評委端，以 `VERIFY-V9.bat` 核對版本和 21 項測試。畫面沿用舊版，部分字樣可能仍顯示原版本。

**[V9 使用及建置](hong-kong/v9/README.md)** · [驗證報告](hong-kong/v9/RESULTS.md) · [公開成績](hong-kong/v9/results/) · [地圖來源](hong-kong/v6/docs/SOURCES.md)

## 虛擬城市版

![虛擬海港城市的日夜、區域掃描、爆管和沙井溢流](virtual-city/docs/media/tide.gif)

**同一場暴雨，試兩種處理方式。** 在海港城市指定一段雨水渠，讓 AI 從區域初查追到單井。把時間軸停在第 15 分鐘，比較維持原狀和疏通抽水後，同一個街口的積水有多深。

- **供水**　逐點設定漏水程度，沿地下掃描查看查證進度，再從街景放大框觀察噴水與漏水。
- **雨水渠**　調整雨量與多點堵塞，觀察沙井溢流、路面積水和交通反應。
- **街景**　切換時段、跟拍車輛或行人。城市、管網與天氣均為合成場景。

適用於 Windows 10 / 11 x64。用 `START-EN.bat` 可直接進入英文介面。

**[虛擬城市操作示範](virtual-city/README.md)** · [驗證方法](virtual-city/docs/VALIDATION.md) · [程式碼](virtual-city/)

## 倉庫導覽

| 入口 | 內容 |
| --- | --- |
| [`hong-kong/`](hong-kong/) | 香港版的下載、版本選擇和[資料來源](hong-kong/docs/SOURCES.md) |
| [`hong-kong/v9/`](hong-kong/v9/) | 香港版目前的診斷、推演、測試和[從原始碼建置的步驟](hong-kong/v9/README.md) |
| [`hong-kong/v6/`](hong-kong/v6/) | V6 基線、共用資料、[評委指南](hong-kong/v6/docs/CHALLENGE.md)和[水力驗證](hong-kong/v6/docs/DEVELOPMENT-CHECKS.md) |
| [`virtual-city/`](virtual-city/) | 獨立的 3D 城市、[前端](virtual-city/frontend/)、[實驗](virtual-city/experiments/)和[測試](virtual-city/tests/) |

[開發指南與新舊路徑對照](CONTRIBUTING.md) · [檢查倉庫結構](tools/check_layout.py)

<details>
<summary><strong>舊版本與研究資料</strong></summary>

- [香港版 V6](https://github.com/KevinQianjin/TIDE/releases/tag/hong-kong-v6.0.0) · [高雜訊評測](hong-kong/v6/docs/V6.md) · [互動報告](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/v6-results.html) · [中文 PDF](hong-kong/v6/docs/v6-evaluation-zh-HK.pdf)
- [香港版 V5](https://github.com/KevinQianjin/TIDE/releases/tag/autonomous-2026.12) · [自主選模](hong-kong/v6/docs/SELECTION.md) · [早期自適應模型](hong-kong/v6/docs/ADAPTIVE.md)
- [雙版本發佈](https://github.com/KevinQianjin/TIDE/releases/tag/editions-2026.12) · [香港版 V1–V3 封存](https://github.com/KevinQianjin/TIDE/releases/tag/archive-hk-v1-v3)

</details>

## 適用範圍

香港地圖與雨水渠幾何來自公開資料，供水走線為代理模型。兩版的故障、測站讀數和水力推演均屬合成模擬。即使使用真實降雨，結果也僅供研究及展示，不可用於防洪預警、施工定位或現場調度。V9 的 [SWMM 動力波對照](hong-kong/v9/RESULTS.md)中，84 組只有 14 組達到水量連續性誤差低於 0.1% 的門檻。

## 作者與來源

由 [CHEN Qianjin](https://github.com/KevinQianjin) 開發。世界模型工作源自 [BLACK BOX / MTTWorldModel](https://github.com/RioluMeltan/MTTWorldModel)，介面採用 [Liquid Glass](https://github.com/bilalgursen/liquid-glass)。[MIT](LICENSE) 涵蓋 TIDE 的原創程式及文件。第三方程式、素材和政府資料各自保留權利，詳見[虛擬城市授權](virtual-city/licenses/README.md)及[香港版授權](hong-kong/v6/licenses/README.md)。

© The Government of the Hong Kong Special Administrative Region. Data from the Lands Department, Drainage Services Department, Water Supplies Department, Home Affairs Department and Hong Kong Observatory via [DATA.GOV.HK](https://data.gov.hk/en/terms-and-conditions), the [Common Spatial Data Infrastructure (CSDI) Portal](https://portal.csdi.gov.hk/csdi-webpage/doc/TNC) and departmental sites. The Government and the respective providers retain the intellectual property rights in their data. Processing, interpretation and simulation are by TIDE. No government endorsement is implied.
