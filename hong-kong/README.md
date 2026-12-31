# TIDE 香港實景版

**繁體中文** · [English](README.en.md) · [兩版比較](../README.md) · [資料來源](docs/SOURCES.md)

**[下載 V9 完整版 · Windows x64 · 523 MB](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v9.0.0/TIDE-Hong-Kong-v9-Windows-x64.zip)**　[發佈說明](https://github.com/KevinQianjin/TIDE/releases/tag/hong-kong-v9.0.0) · [SHA-256](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v9.0.0/SHA256SUMS.txt)

把整個 ZIP 解壓到可寫入的短路徑，雙擊 `TIDE-HK-v9\TIDE-V9.bat`。完整版內含地圖、資料和執行環境，毋須另裝 V6。請使用支援 AppContainer 的 Windows 11 x64 和可用 WebGL 2 的瀏覽器。

![由維港到中環，查看地下渠網、積水預測和供水定位](v6/docs/hong-kong.gif)

## 第一次試用

1. 開啟 `TIDE-V9-JUDGE.bat`，在地圖上挑選幾段雨水渠，分別設定堵塞程度、降雨和測站可用率。
2. 封存題目，觀察 AI 如何選擇檢查位置。答案鎖定後，先看未來 30 分鐘的積水推演，再揭曉及複查。
3. 用 `VERIFY-V9.bat` 核對版本及 21 項離線測試。介面沿用舊版，部分字樣仍會顯示 V6。

## 版本與開發

| 目標 | 入口 |
| --- | --- |
| 查閱 V9 的失聯管段估算與溢流推演 | [V9 原始碼及建置](v9/README.md) · [評測方法](v9/RESULTS.md) · [公開數據](v9/results/) |
| 重現 V6 的供水及雨水渠基線 | [V6 原始碼](v6/README.md) · [評委指南](v6/docs/CHALLENGE.md) · [歷史發佈](https://github.com/KevinQianjin/TIDE/releases/tag/hong-kong-v6.0.0) |
| 檢查水力模型 | [解析水量與輸入對照](v6/docs/DEVELOPMENT-CHECKS.md) · [固定入流對照](v6/docs/CONSTANT-CONTROLS.md) |
| 核對地圖及資料權利 | [資料清單](v6/data/sources.csv) · [模型假設](v6/docs/SOURCES.md) · [授權](v6/licenses/README.md) |

從原始碼建置 V9 時，請按 [建置指南](v9/README.md) 備妥 V6 原裝 ZIP，毋須解壓。直接執行 `v6\START.bat` 會開啟 V6。

V9 改善了已確診失聯堵塞的程度估計，失聯找回率仍為 **8.56%**。[查看完整結果及限制](v9/RESULTS.md)。香港地圖和雨水渠幾何取自公開資料，供水走線為推算。所有故障、測站讀數與水力結果均為合成模擬，只供研究及展示。
