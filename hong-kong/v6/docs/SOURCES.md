# 資料出處與建模假設 · Sources and assumptions

[中文](../README.md) · [English](../README.en.md) · [Districts](DISTRICTS.md) · [Validation](ADAPTIVE.md) · [Historical baseline](VALIDATION.md)

此版以公開地圖為地理基礎。實際水力資料未經現場校準。位置、幾何、供水接駁、感測器及故障各有不同證據來源，請按下表解讀。

The app combines public geography with synthetic operation. A recorded location establishes a map reference. It does not verify the service status, routing or pressure of a buried main.

| 資料 Data | 用途 Interpretation |
|---|---|
| [民政事務總署 18 區界線 / HAD boundaries](https://www.had.gov.hk/psi/hong-kong-administrative-boundaries/hksar_18_district_boundary.json) | 香港境內選點、區名及統計。District names, point validation and inventory. Maritime areas are included. |
| [地政總署 iB5000](https://data.gov.hk/en-data/dataset/hk-landsd-openmap-development-hkms-digital-b5k) · [圖幅清單 / sheet catalogue](../data/raw/sheets.json) | 匯入 193 幅，保留各自修訂日期。One offline pyramid at zoom 8–16, including 164,653 imported building features. Some buildings span sheet boundaries. Greater zoom uses overzoomed vectors. |
| [地政總署道路中線 / Road Centre Line](https://portal.csdi.gov.hk/csdi-webpage/file-api?dataset_id=landsd_rcd_1637310758814_80061&format=geojson&layer_name=RoadCentreLine) · [5 m terrain](https://data.gov.hk/en-data/dataset/hk-landsd-openmap-5m-grid-dtm) | 街道、搜尋、地形明暗、渠道地表交換及供水走線假設。Roads are corridors for the supply proxy. Terrain drives the surface solver and relief. Source and model grids have different meanings. |
| [渠務署渠圖記錄 / DSD drainage records](https://data.gov.hk/en-data/dataset/hk-dsd-dsd_psi_1-drainage-record) | 公開雨水管、多管、暗渠、明渠及點位索引。Storm outlets and separate components are retained. Underground records may be incomplete or inconsistent. The foul sewer system is outside this demonstration. |
| [水務署設施 / WSD waterworks](https://data.gov.hk/en-data/dataset/hk-wsd-wsd7-list-of-waterworks-installations) · [2025 GeoJSON](https://www.wsd.gov.hk/datagovhk/en-data/list_of_waterworks_installations_2025.geojson) | 592 records. 179 fresh water service reservoir locations anchor the proxy. A further 397 facilities are references. Six depots, four enquiry centres and six offices are omitted. The locally assigned SR and WSD labels are lookup keys. |
| [水管記錄圖存取條件 / Water mains record plans](https://www.hkmapmeta.gov.hk/mcs/home/web/data/others/wsd_wmrp.html) · [東成里圖 3 / Tung Shing Lei](https://www.devb.gov.hk/filemanager/en/content_2428/LSPS002_Appendix%20H_WSIA.pdf#page=14) | 本版沒有全港地下供水管實測圖。The app has no territory-wide as-built water-main survey. Fourteen schematic links were interpreted from the public plan. Three are marked for proposed retirement. The publication links to the [DEVB report](https://www.devb.gov.hk/filemanager/en/content_2428/LSPS002_Appendix%20H_WSIA.pdf#page=14). The included [location guide](../web/plan-guide.png) is drawn from model links. The external report and its scanned figure are excluded. |
| [天文台雨量網格 / HKO gridded nowcasts](https://data.gov.hk/en-data/dataset/hk-hko-rss-gridded-rainfall-nowcast-in-hong-kong) · [雨量站 / gauges](https://data.weather.gov.hk/weatherAPI/opendata/hourlyRainfall.php?lang=en) | Five stored bulletins and one observation snapshot. Each forecast provides 1,160 cells for the first 30 minutes. The accumulation is doubled to obtain an hourly rate. Past-hour gauges use their recorded value. Samples are interpolated with four nearest valid locations and capped at 220 mm/h. |

![水務設施查閱示例。High Island Reservoir shown in the English mobile layout.](reservoir.png)

## 立體地圖 · 3D geography

地政總署 [Building 建築物資料](https://portal.csdi.gov.hk/csdi-webpage/dataset/landsd_rcd_1637211194312_35158)經 [CSDI](https://portal.csdi.gov.hk/csdi-webpage/metadata/landsd_rcd_1637211194312_35158/html) 取得。此立體圖層與舊底圖的建築清單分開統計。原始幾何轉為離線圖磚，遠景只顯示較高建築。235,872 項有可用高度差，105,844 項只保留平面輪廓。建築外觀、燈光和陰影是示意效果。三維顯示不會改變出題管段、觀測值或評分。

The Lands Department Building layer has 341,716 unique records in this snapshot. Where the finite difference between top and base heights is positive, the renderer uses that difference rounded to 0.1 m. Otherwise it retains a footprint. The 11,206 supported structures are a subset identified by a containment and base-height test. They are not additional buildings. The map samples the 5 m HK1980 terrain model into separate visual tiles. The drainage surface grid remains at 5 m. Rendered terrain, façades, shadows and light are illustrative.

The [scene manifest](../reports/adaptive/scene.json) records the input URL, archived source SHA-256, terrain digest, counts by zoom and output digests. The [browser checks](../reports/adaptive/scene-check.json) cover 3D and plan views. [Atlas builder](../tools/scene_atlas.py) · [Cast shadows](../tools/cast_light.py) · [Offline consistency](../tools/scene_verify.py)

## 地圖與讀數 · Map interpretation

- 水務署的 [GeoJSON](../data/raw/waterworks-2025.geojson) 和 [JSON](https://www.wsd.gov.hk/datagovhk/en-data/list_of_waterworks_installations_2025.json) 清單有 18 個中文名稱含缺字。依地政總署地名建立了 16 個顯示別名，餘下兩個 San Shek Wan 設施沿用英文。原檔未改動。The derived layer records `labelSource`. Search aliases never change the official file, coordinates or capacities. MCM is displayed in m³, MLD in million litres per day.
- 既有元朗 50 幅 iB1000 詳圖另有 1,496 個消防栓記號。Only the enhanced Yuen Long footprint includes hydrants. Their presence is contextual and cannot verify nearby pipe alignments.
- 伺服器使用 HK1980 公尺座標與 WGS84 經緯度。The working projection uses a local cubic approximation. Its fit error is a conversion check, separate from the accuracy of government survey points. A 256 m spatial index expands until it can prove the nearest segment by distance. Every selected location uses a distinct host.
- 現行出題只可使用已有線段。點選時會對齊所選管段，不會從空白位置建立支管。Current challenges snap to existing routes with a 12 m maximum ground offset. The earlier stress set included off-network points and hypothetical laterals over 24 km. Those cases are historical tests.
- 天文台快照的日期和時間依香港時間。Stored grid issues include 2023-09-08, 2025-07-18, 2025-08-05 and 2026-12-26. Thirty-five of the 36 stored gauge locations have valid readings. Live retrieval is optional and sends no simulation coordinates. A new grid must be complete. A failed refresh keeps the stored bulletins available.

## 工程限制 · Hydraulic scope

**雨水渠。** 渠網每 2 秒交換流量及庫容，地表每 10 秒接收溢流，先計 180 秒，再展示 0–30 分鐘。基礎集水面積為 156.706 km²，收集入口附近 62 米內的有效地面。降雨不會直接鋪滿全港地表。局部支管重新分配附近地格，避免重複計算。

**Drainage.** The fast solver uses bounded storage, capacity and transit time. Overflow enters a conservative 5 m grid. It moves over four faces, respects the model masks and records boundary export, infiltration, thin films and pumping. Catchments near added laterals are reassigned once per cell. Water in the 3-minute warm-up contributes to cumulative volumes. The UI counts wet area at 1 cm or deeper and affected road surface at 5 cm or deeper. The display aggregates cells at overview zoom. Isolated pits can generate large local maxima. Tide, coastal surge, full river hydraulics, soil calibration, two-way street-to-sewer exchange and measured rainfall-runoff calibration are outside this approximation.

**供水。** 179 個配水庫位置只用作模擬水源，服務支管、水頭、閥門狀態及需求均非實測。按街道建成的網絡假設有 787 條接駁管。沿海跨水及遠端地點需特別留意模型假設。

**Supply.** EPANET uses 31 pressure-driven demand solves plus intervention state changes. The reference supply head is synthetic. Node terrain is clipped to 0–32 m as a simplified pressure-zone assumption. The stored field `pressureZones` counts elevations above the cap. It does not count real service zones. Fourteen model connections cross water masks. The low-pressure indicator uses 15 m head. Intervention costs are relative units. Pump selection, crew delays and effectiveness are scenario rules.

## 本機資料 · Local data

[來源清單 / Source ledger](../data/sources.csv) records 273 entries with source URLs or a derivation description, dates when available, byte counts and SHA-256 digests. The portable package contains the derived maps, solver grids, reports, source index, a model-based location guide and selected public data. Bulk GIS archives and build caches stay in the development workspace. Building from raw data additionally requires the original GIS inputs, a GIS Python environment and the original Yuen Long detail snapshot. These are unnecessary for running the app or its numerical tests.

## 資料權利 · Data rights

© The Government of the Hong Kong Special Administrative Region. Data from the Lands Department, Drainage Services Department, Water Supplies Department, Home Affairs Department and Hong Kong Observatory via [DATA.GOV.HK](https://data.gov.hk/en/terms-and-conditions), the [Common Spatial Data Infrastructure (CSDI) Portal](https://portal.csdi.gov.hk/csdi-webpage/doc/TNC) and departmental sites. The Government and the respective providers retain the intellectual property rights in their data. Processing, interpretation and simulation are by TIDE. No government endorsement is implied.

香港特別行政區政府及相關供應者保留資料的知識產權。原始地圖、地理記錄和氣象資料依各來源條款使用。TIDE 的 MIT 授權只涵蓋本專案原創程式及文件。發展局報告請循官方連結查閱。[發展局重要告示 / DEVB notices](https://www.devb.gov.hk/en/important/index.html) · [Software notices](../licenses/README.md)
