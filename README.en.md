<h1 align="center">TIDE</h1>

<p align="center"><strong>A world model for urban water networks</strong><br>Hide a fault on the map, follow the AI's investigation and preview the next 30 minutes of flow.</p>

<p align="center"><a href="README.md">繁體中文</a> · <strong>English</strong> · <a href="https://github.com/KevinQianjin/TIDE/releases/tag/hong-kong-v9.0.0">V9 release notes</a> · <a href="https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v9.0.0/TIDE-Hong-Kong-v9-Results.html">Offline results</a></p>

## Download and run

| What to try | Windows x64 package | Open after extracting |
| --- | --- | --- |
| Set a blind challenge across Hong Kong's 18 districts using public drainage records | **[Hong Kong V9 · 523 MB](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v9.0.0/TIDE-Hong-Kong-v9-Windows-x64.zip)** | `TIDE-HK-v9\TIDE-V9.bat` |
| Watch a burst main, street flooding and recovery in a 3D harbour city | **[Virtual City · 83 MB](https://github.com/KevinQianjin/TIDE/releases/download/autonomous-2026.12/TIDE-Virtual-City-Windows-x64.zip)** | `virtual-city\START-EN.bat` |

Each edition runs independently in English or Traditional Chinese. Extract the entire ZIP to a short, writable path. Keep the console open and use Chrome or Edge with WebGL 2. V9 includes the maps, network data and Python runtime. No V6 installation is required.

**SHA-256** · [Hong Kong V9](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v9.0.0/SHA256SUMS.txt) · [Virtual City](https://github.com/KevinQianjin/TIDE/releases/download/autonomous-2026.12/SHA256SUMS.txt) · [All releases](https://github.com/KevinQianjin/TIDE/releases)

## Hong Kong V9

![Hong Kong by day and night, stormwater projections and leak localisation](hong-kong/v6/docs/hong-kong.gif)

**Can TIDE still find the same blockage when stations go silent?** Pick links in different districts in 2D, then switch to 3D to follow the investigation. The drainage network uses **135,248 links** from public records of the Hong Kong Drainage Services Department. The modelled supply network has 61,743 selectable links based on roads and public waterworks locations.

1. Set the severity of each fault in the judge window. For drains, use rainfall from the Hong Kong Observatory or start with a custom 90 mm/h storm.
2. Try full coverage, then 37% station availability. Seal the challenge and start the inspection. Open **No reply** to see coverage gaps. The observer receives the public model and permitted readings.
3. After TIDE commits to its diagnosis, view the 30-minute forecast before revealing the answers. Compare interventions, simulate a clearance or repair, then check the outcome with new measurements.

Once inspections end, V9 combines local measurements with hydraulic signals from the same component. **Severity error fell 24.1% at confirmed silent sites. Recovery at silent stations stayed at 8.56%.** Visits and cost were unchanged in every case.

| 3,456 paired drainage cases with partial outages | Reference | V9 |
| --- | ---: | ---: |
| Blockages recovered at silent stations | 782 / 9,138 | 782 / 9,138 |
| Recall across all blockages | 47.72% | 47.72% |
| Mean site visits | 11.068 | 11.068 |
| Severity MAE at confirmed silent sites | 0.6013 pp | **0.4565 pp** |

<details>
<summary><strong>How much did the full-network forecast improve?</strong></summary>

Only 544 cases contained a confirmed blockage at a silent station. Including missed blockages and fully silent areas, absolute spill error across the network fell **0.366% and 0.285%** at 90 and 180 mm/h. Within components containing a confirmed silent blockage, the reductions were 29.1% and 28.3%.

The set of detected links matched the answer in 1,264 cases. None also met the strict requirement for complete network verification. There were no false positives. All six detection metrics missed their first targets. The 61,744 historical regression cases passed separately and are excluded from the fresh results.

[Scoring and breakdowns](hong-kong/v9/RESULTS.en.md) · [Network effect](hong-kong/v9/results/network-effect.json) · [Historical regressions](hong-kong/v9/results/history.json)

</details>

Use Windows 11 x64 with AppContainer support. Open `TIDE-V9-JUDGE.bat` for an independent judge. Run `VERIFY-V9.bat` to identify the build and run 21 checks. Earlier version labels remain in parts of the interface.

**[V9 setup and source build](hong-kong/v9/README.en.md)** · [Validation](hong-kong/v9/RESULTS.en.md) · [Public results](hong-kong/v9/results/) · [Data sources](hong-kong/v6/docs/SOURCES.md)

## Virtual City

![Day and night in the harbour, district scans, a burst main and an overflowing drain](virtual-city/docs/media/tide.gif)

**One storm, two outcomes.** Block a drain in the harbour city and follow the investigation from a district survey to an individual inspection. Pause at minute 15. Compare the water depth at the same street corner with and without clearance and pumping.

- **Water supply** · Set the severity of individual leaks. Follow the underground scan and inspect a street-level close-up of a burst main.
- **Storm drains** · Adjust the rainfall and block several locations. Watch water spill through manholes, follow low ground and affect traffic.
- **Street view** · Change the time of day or follow a pedestrian or car. The city, networks and weather are synthetic.

Runs on Windows 10 or 11 x64. Use `START.bat` for Traditional Chinese.

**[Virtual City walkthrough](virtual-city/README.en.md)** · [Validation](virtual-city/docs/VALIDATION.md) · [Source](virtual-city/)

## Repository guide

| Entry | What it contains |
| --- | --- |
| [`hong-kong/`](hong-kong/README.en.md) | Choose a version, download the Windows app or check [data sources](hong-kong/docs/SOURCES.md) |
| [`hong-kong/v9/`](hong-kong/v9/) | The current Hong Kong observer, forecast code, tests and [source build instructions](hong-kong/v9/README.en.md) |
| [`hong-kong/v6/`](hong-kong/v6/README.en.md) | V6 baseline, shared assets, [judge guide](hong-kong/v6/docs/CHALLENGE.en.md) and [hydraulic checks](hong-kong/v6/docs/DEVELOPMENT-CHECKS.md) |
| [`virtual-city/`](virtual-city/) | Standalone 3D city, [front end](virtual-city/frontend/), [experiments](virtual-city/experiments/) and [tests](virtual-city/tests/) |

[Contributing and path changes](CONTRIBUTING.md) · [Repository checks](tools/check_layout.py)

<details>
<summary><strong>Earlier releases and research</strong></summary>

- [Hong Kong V6](https://github.com/KevinQianjin/TIDE/releases/tag/hong-kong-v6.0.0) · [High-noise evaluation](hong-kong/v6/docs/V6.en.md) · [Interactive report](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/v6-results.html) · [English PDF](hong-kong/v6/docs/v6-evaluation-en.pdf)
- [Hong Kong V5](https://github.com/KevinQianjin/TIDE/releases/tag/autonomous-2026.12) · [Model selection](hong-kong/v6/docs/SELECTION.en.md) · [Early adaptive model](hong-kong/v6/docs/ADAPTIVE.md)
- [Dual-edition release](https://github.com/KevinQianjin/TIDE/releases/tag/editions-2026.12) · [Hong Kong V1–V3 archive](https://github.com/KevinQianjin/TIDE/releases/tag/archive-hk-v1-v3)

</details>

## Scope

Hong Kong map and drainage geometry use public data. Water supply routes are modelled. Both editions simulate faults, sensor readings and flows. Even with observed rainfall, these results are for research and demonstrations only. Do not use them for flood warnings, excavation or field dispatch. In the V9 [SWMM dynamic-wave comparison](hong-kong/v9/RESULTS.en.md), only 14 of 84 runs met the continuity error threshold below 0.1%.

## Author and credits

Developed by [CHEN Qianjin](https://github.com/KevinQianjin). The world model builds on [BLACK BOX / MTTWorldModel](https://github.com/RioluMeltan/MTTWorldModel). The interface uses [Liquid Glass](https://github.com/bilalgursen/liquid-glass). The [MIT licence](LICENSE) covers original TIDE code and documentation. Third-party code, artwork and data retain their own terms. See the [Virtual City notices](virtual-city/licenses/README.md) and [Hong Kong notices](hong-kong/v6/licenses/README.md).

© The Government of the Hong Kong Special Administrative Region. Data from the Lands Department, Drainage Services Department, Water Supplies Department, Home Affairs Department and Hong Kong Observatory via [DATA.GOV.HK](https://data.gov.hk/en/terms-and-conditions), the [Common Spatial Data Infrastructure (CSDI) Portal](https://portal.csdi.gov.hk/csdi-webpage/doc/TNC) and departmental sites. The Government and the respective providers retain the intellectual property rights in their data. Processing, interpretation and simulation are by TIDE. No government endorsement is implied.
