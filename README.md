# TIDE

**繁體中文** · [English](README.en.md)

在 3D 海港城市的地圖上設定漏水或堵塞，讓 AI 只憑感測讀數找出故障。拖動時間軸，看看現在疏通，半小時後街道能少積多少水。

![海港黃昏、區域掃描、三處漏水與修復複查](docs/media/inspection-zh.gif)

## 快速開始

**Windows x64** · [下載 ZIP](https://github.com/KevinQianjin/TIDE/archive/refs/heads/main.zip)

解壓後雙擊 **`START.bat`**，保留命令視窗。首次啟動會自動解壓內附套件，可離線運行。使用支援 WebGL 2 的 Chrome 或 Edge。如有獨立顯卡，可試用 `START-RTX.bat`。

| 預測水浸與疏通 | 海港與街道漫遊 |
| :---: | :---: |
| ![D10 的沙井溢流、積水預測與清渠後的街道](docs/media/storm-zh.gif) | ![黃昏渡輪、巴士車輪水花與撐傘的行人](docs/media/city.gif) |

## 試試圖中的場景

- **供水**　點選 `J03`、`J07`、`J11`，分別設為輕微、中等、嚴重，用水量設為 `112%`。按「開始 AI 檢查」，定位後點紅色標記看漏水特寫。
- **雨水渠**　全區降雨設為 `140 mm/h`，`D10` 堵塞設為 `82%`。檢查後比較疏通方案，按「疏通並複查」看街面變化。
- **漫遊**　按 `P` 跟拍巴士、渡輪或行人，按 `H` 隱藏介面。右上角時鐘可切換日夜。

TIDE 基於 [BLACK BOX](https://github.com/RioluMeltan/MTTWorldModel)。城市和感測資料均為合成模擬，請勿用於實際防洪預報。

[開發與驗證](docs/VALIDATION.md) · [MIT 授權](LICENSE) · [來源與致謝](licenses/README.md)
