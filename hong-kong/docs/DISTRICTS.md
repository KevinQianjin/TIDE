# 香港 18 區 · District coverage

[中文](../README.md) · [English](../README.en.md) · [驗證 / Validation](VALIDATION.md)

搜尋區名會將地圖移到表列的示範落點。按「＋」可以在同一輪加入來自不同區的異常點。這些座標是選定的操作示例，不代表行政中心、故障或感測站。各區數量按管段代表位置歸類，區界不會切斷水流。

Search by district name and use **+** to place a fault at the example location below. Each point was checked against its district polygon. Link counts describe an inventory by representative position. The boundaries do not split the hydraulic models.

| 區 District | 供水模型 Supply | 雨水渠 Drainage | 示例緯度、經度 Lat, lon | 供水示例 ID | 渠段示例 ID |
|---|---:|---:|---|---|---|
| 中西區 Central and Western | 2,761 | 12,962 | 22.28132, 114.15824 | W31310 | SWD7045125 |
| 灣仔區 Wan Chai | 1,896 | 8,304 | 22.27898, 114.17310 | W31919 | SWD7017867 |
| 東區 Eastern | 1,780 | 7,067 | 22.28551, 114.21836 | W30214 | SWD7049374 |
| 南區 Southern | 2,714 | 5,263 | 22.25141, 114.15509 | W35813 | SWD7042914 |
| 油尖旺區 Yau Tsim Mong | 2,239 | 9,751 | 22.32010, 114.17149 | W24671 | SWD4012814 |
| 深水埗區 Sham Shui Po | 2,029 | 7,234 | 22.32918, 114.16144 | W22701 | SMD4006562 |
| 九龍城區 Kowloon City | 2,338 | 8,292 | 22.32961, 114.18946 | W22767 | SWD4041700 |
| 黃大仙區 Wong Tai Sin | 1,250 | 3,396 | 22.34178, 114.19407 | W20541 | SWD4093904 |
| 觀塘區 Kwun Tong | 2,331 | 7,506 | 22.31133, 114.22241 | W26578 | SWD4116380 |
| 荃灣區 Tsuen Wan | 2,578 | 5,237 | 22.37444, 114.10724 | W15827 | SWD4104346 |
| 屯門區 Tuen Mun | 4,495 | 7,727 | 22.39381, 113.97523 | W12887 | SWD1026545 |
| 元朗區 Yuen Long | 9,397 | 13,995 | 22.44480, 114.02870 | W07384 | SWD1031267 |
| 北區 North | 5,509 | 10,504 | 22.50439, 114.12702 | W01780 | SWD1001730 |
| 大埔區 Tai Po | 4,297 | 5,969 | 22.45020, 114.16541 | W06603 | SHP1003300 |
| 西貢區 Sai Kung | 4,485 | 4,742 | 22.38215, 114.27352 | W14331 | SBP4009140 |
| 沙田區 Sha Tin | 4,632 | 7,112 | 22.38199, 114.18939 | W14341 | SWD4056980 |
| 葵青區 Kwai Tsing | 2,622 | 6,071 | 22.36268, 114.12854 | W18068 | SWD4028425 |
| 離島區 Islands | 5,356 | 4,116 | 22.28873, 113.94081 | W29503 | SMD7006800 |
| **全港 Hong Kong** | **62,709** | **135,248** | | | |

![全港 18 區同輪堵塞查證後的 30 分鐘模擬。18 simultaneous blockages with the forecast at +30 minutes.](drain-forecast.png)

本例每區各設一點，AI 依證據決定到場次序。藍紫色顯示已模擬的地面積水。縮小時會合併像素，放大及點圖可看單一位置。可按左側數量展開清單，再移至個別位置。地圖不顯示真實即時事故。

In this browser run each district contributed one site. The observer chose its next visit from the measurements. Blue and violet represent simulated surface water. The overview combines pixels. Zoom in for local readings or use the site count to navigate a dense cluster.

![沙田街道資料與管段讀數。Street-level simulated readings in Sha Tin.](drain-inspection.png)

## 密集標記 · Grouped pins

同一輪在 18 區各放一點，再在元朗福康街附近約 100 米範圍內放 78 點。全港視圖會顯示 **×79**，代表原本的元朗點和附近的 78 點。按標記會放大。每點仍有自己的管段、程度和檢查結果。縮放只影響顯示，沒有分區切換。

The **×79** marker includes the original Yuen Long example and 78 more locations within about 100 m. The other 17 districts remain visible. A single click zooms into the group. Its members keep separate link IDs, severities and evidence in the same run.

![全港 96 點及元朗的 79 點群組。96 pins with a single group over Yuen Long.](dense-hong-kong.png)

![福康街附近兩列密集點。The same pins split into smaller groups at street level.](dense-street.png)

點位十分接近時，放大後再按數量，可單獨查看、修改或移除。按左側的異常點總數可查看完整清單。點選某個異常點時會突出其假設支管，避免在密集區同時繪出大量接駁線。

For very close sites, press a count again at high zoom to edit a member. The mobile example below uses two groups of seven pins. The main count always opens the full list. Select a pin to inspect its assumed lateral.

![手機顯示一組七個標記，各自有獨立程度。Mobile list of seven nearby pins.](group-list.png)

[各落點及距離原始結果 / Machine-readable spatial checks](../reports/city/coverage.json)
