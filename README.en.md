<h1 align="center">TIDE</h1>

<p align="center"><strong>A world model for urban water networks</strong><br>Where is the fault underground? How would fixing it now change the street in 30 minutes?</p>

<p align="center"><a href="README.md">繁體中文</a> · <strong>English</strong> · <a href="https://github.com/KevinQianjin/TIDE/releases/tag/hong-kong-v6.0.0">Downloads and release notes</a></p>

Place one or more hidden faults on the map. TIDE decides where to inspect from noisy measurements, commits to a diagnosis and simulates the effects of different interventions. Both editions cover water leaks, blocked storm drains, a 30-minute forecast and a check after treatment. **Each download runs independently.**

| What you want to try | Windows x64 download | Run after extracting |
| --- | --- | --- |
| Watch a burst main, street flooding and recovery | **[Virtual City · 83 MB](https://github.com/KevinQianjin/TIDE/releases/download/autonomous-2026.12/TIDE-Virtual-City-Windows-x64.zip)** | `virtual-city\START-EN.bat` |
| Set a blind challenge across Hong Kong's 18 districts | **[Hong Kong v6 · 513 MB](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/TIDE-Hong-Kong-v6-Windows-x64.zip)** | `TIDE-HK-v6\START.bat` |

Extract the entire ZIP, keep the console open and use Chrome or Edge with WebGL 2. Both editions offer English and Traditional Chinese and include data for an offline demo.

SHA-256 · [Hong Kong v6](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/SHA256SUMS.txt) · [Virtual City](https://github.com/KevinQianjin/TIDE/releases/download/autonomous-2026.12/SHA256SUMS.txt)

## 01　Virtual City

![Day and night in the harbour, district scans, a burst water main and an overflowing drain](virtual-city/docs/media/tide.gif)

**One storm, two outcomes.** Block a drain in a 3D harbour city. Follow the model from a district scan down to a single inspection point. Pause at minute 15 and compare water depth at the same corner with and without clearance and pumping.

- **Water supply** · Set the severity of each leak. Follow the underground scan and inspect a close-up of the burst at street level.
- **Storm drains** · Adjust rainfall and block several locations. Watch water spill through manholes, follow low ground and affect traffic.
- **Street view** · Change the time of day or follow a pedestrian or car. The city, networks and weather are synthetic.

Runs on Windows 10 or 11 x64. Use `START.bat` for Traditional Chinese.

**[Virtual City walkthrough](virtual-city/README.en.md)** · [Development and validation](virtual-city/docs/VALIDATION.md) · [Source](virtual-city/)

## 02　Hong Kong

![Victoria Harbour by day, Central by night, stormwater forecasting and leak localisation](hong-kong/docs/hong-kong.gif)

**Hong Kong v6 adapts the timing of each measurement to the signal.** Set the affected links and severity, then press **Standard inspection**. TIDE compares nearby readings to decide where to visit and when to repeat a check. Once the diagnosis locks, preview the next 30 minutes before revealing the answer. Apply a simulated intervention and run a fresh inspection.

| Synthetic trials with all stations responding | Standard noise · v6 | Double noise · v5 → v6 | Mean visits at double noise |
| --- | ---: | ---: | ---: |
| Supply | 4,095 / 4,096 | 92.31% → **99.49%** | 14.48 → 11.45 |
| Drains | 4,096 / 4,096 | 82.45% → **99.61%** | 14.81 → 11.75 |

Each network had 4,096 fresh incidents, repeated at each noise level. A miss, an extra link or an inconclusive verdict fails the case. At 1.5× noise, drains passed one fewer case than v5. **Coverage matters.** In a separate study across nine levels of partial coverage, TIDE recovered 63.13% of all supply faults and 48.26% of all drain faults. No case qualified for a full-network verdict.

[Download the bilingual interactive report](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/v6-results.html) · [Four-page PDF](hong-kong/docs/v6-evaluation-en.pdf) · [Training, comparisons and limits](hong-kong/docs/V6.en.md) · [Inspection view](hong-kong/docs/v6-active-en.png)

**Try a 37% response rate.** In the judge window, set faults on existing links in several districts. Open **No reply** to see the gaps. Compare the forecast with and without treatment before revealing which sites were actually checked.

- **Map** · Explore public building and terrain data in 3D across all 18 districts. Switch to 2D for precise route selection without changing areas.
- **Storm drains** · Use 135,248 links from public Drainage Services Department records. Select a Hong Kong Observatory rainfall input or set your own intensity and local rain cells.
- **Water supply** · Choose from 61,743 selectable links in a proxy network built from roads and waterworks locations. **The geography is real. The water main alignments are modelled.**
- **Blind judging** · A separate judge holds the answer and controls sensor availability and noise at 1×, 1.5× or 2×. A green check means all fault IDs match. A green shield also requires conclusive evidence before reveal. Export the receipt and replay the run independently.

Requires Windows 11 x64 with AppContainer support. A second window is enough for a demo. Use a separate trusted judge computer for independent evaluation.

**[Hong Kong walkthrough](hong-kong/README.en.md)** · [Judge guide](hong-kong/docs/CHALLENGE.en.md) · [Earlier baseline](hong-kong/docs/SELECTION.md) · [Map sources](hong-kong/docs/SOURCES.md) · [Source](hong-kong/)

## Scope and source setup

Both editions simulate faults, readings and outcomes. Even with observed rainfall, they are research demonstrations. Do not use the results for flood warnings, excavation or field dispatch. Each edition has its own test cases and inspection costs. In Hong Kong’s [independent SWMM comparison](hong-kong/docs/VALIDATION.md), 550 of 694 batches missed the 0.1% continuity error target. Fault localisation scores cannot establish the accuracy of flood depths.

From a Git checkout, launch inside `virtual-city` or `hong-kong`. On first use the Hong Kong launcher downloads the matching release ZIP, checks its SHA-256 digest and restores only the missing runtime and large data files. For an offline demonstration, download a complete Windows package above.

## Author and credits

Developed by [CHEN Qianjin](https://github.com/KevinQianjin). The world model builds on [BLACK BOX / MTTWorldModel](https://github.com/RioluMeltan/MTTWorldModel). The interface uses [Liquid Glass](https://github.com/bilalgursen/liquid-glass). The [MIT licence](LICENSE) covers original TIDE code and documentation. Third-party code, artwork and data retain their own terms. See the [Virtual City notices](virtual-city/licenses/README.md) and [Hong Kong notices](hong-kong/licenses/README.md).

© The Government of the Hong Kong Special Administrative Region. Data from the Lands Department, Drainage Services Department, Water Supplies Department, Home Affairs Department and Hong Kong Observatory via [DATA.GOV.HK](https://data.gov.hk/en/terms-and-conditions), the [Common Spatial Data Infrastructure (CSDI) Portal](https://portal.csdi.gov.hk/csdi-webpage/doc/TNC) and departmental sites. The Government and the respective providers retain the intellectual property rights in their data. Processing, interpretation and simulation are by TIDE. No government endorsement is implied.
