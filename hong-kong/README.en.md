<h1 align="center">TIDE · Hong Kong</h1>

<p align="center"><strong>One blind challenge across 18 districts</strong><br>The judge holds the answer. The observer identifies faults and previews the next 30 minutes.</p>

<p align="center"><a href="README.md">繁體中文</a> · <strong>English</strong></p>

![Victoria Harbour by day, Central by night, a flood preview and a leak close-up](docs/hong-kong.gif)

**[Download Hong Kong · Windows x64](https://github.com/KevinQianjin/TIDE/releases/download/autonomous-2026.12/TIDE-Hong-Kong-Windows-x64.zip)** · [Judge guide](docs/CHALLENGE.en.md) · [Model selection and results](docs/SELECTION.en.md) · [Map sources](docs/SOURCES.md) · [Virtual City](https://github.com/KevinQianjin/TIDE/blob/main/virtual-city/README.en.md)

**Can the observer find every leak and still lack enough evidence?** Set availability to 99%. Once the diagnosis is locked, select **No reply** to see which links lack readings. Ask the judge to reveal the answer. Compare the locations it found with the evidence it had to rule out other faults.

The map combines public terrain, buildings and storm drain records. **The supply network is a proxy. Faults and readings are simulated.** Right-drag or use two fingers to tilt and rotate. Choose **2D** for precise selection from above and **3D** for context. The close-up keeps a top-down view of the selected route.

## Run a challenge

1. Extract the complete Windows 11 x64 package to a short writable path. Open **TIDE-AI** and run [START.bat](START.bat). Keep the console open. The default is [localhost on port 8900](http://127.0.0.1:8900/). If occupied, use the address printed in the console.
2. Select **Storm drains** or **Water supply** and create a challenge. Use the second window for a quick demo. For independent judging, use the [separate workstation procedure](docs/CHALLENGE.en.md).
3. In the judge window, select existing routes on the map. Drag a pin to change its location and set its severity from 1 to 100%. You can search by street or link ID, load an example, or run a clean case. Up to 96 sites can span all 18 districts.
4. Choose water demand, or set rainfall from an HKO bulletin or a manual field of 0–220 mm/h with up to 32 rain cells. Sensor availability and measurement noise are independent. Start at 100% and 1×.
5. The judge selects **Seal answer**. Select **Standard inspection** on the display. Pause at any point. Review the locked diagnosis and preview flooding, leakage and intervention options. After the judge reveals the answer and the readings pass verification, apply a simulated intervention and recheck. Stop the console with Ctrl+C.

![Stormwater forecast, local evidence and the original map before reveal](docs/forecast-before.png)

## Try a round with missing sensors

Set availability to **37%** and noise to **1.5×**. Press **Standard inspection** again. The judge keeps the settings private. The observer estimates signal quality from the replies and chooses a strategy for each connected group of links. The panel explains the current choice. Open **Evidence trail** to inspect earlier decisions.

![Storm drain investigation showing responding stations, network reach and estimated noise](docs/model-selection-en.png)

- **Responding** measures the share of stations that sent data. **Network reach** counts their links and immediate neighbours. The two percentages can differ sharply.
- When a station is silent, pressure, flow or water levels nearby can guide a mobile team. The graph model helps choose the next stop. Every reported fault still requires an independent reading at that link.
- At the same 37% availability, a large contiguous outage can leave a site with no useful witness. Select **No reply** to inspect the gaps.

## Hong Kong v5 results

These are synthetic trials conducted after the models were frozen. **Strict success** requires the exact set of faults and sufficient evidence before reveal. The same 512 cases per network ran at three noise levels. A separate study measured **fault recall** across nine partial response levels, with 1,728 cases per network.

| Condition | Supply | Storm drains |
| --- | ---: | ---: |
| All responding, 1× strict | 512 / 512 · 100.00% | 511 / 512 · 99.80% |
| All responding, 1.5× strict | 510 / 512 · 99.61% | 507 / 512 · 99.02% |
| All responding, 2× strict | 464 / 512 · 90.63% | 412 / 512 · 80.47% |
| Partial coverage, fault recall | 4,919 / 7,992 · 61.55% | 3,761 / 7,992 · 47.06% |
| Of which, recovered at silent stations | 1,428 / 4,501 | 301 / 4,532 |

With partial coverage, neither network produced a false alert. Every case retained unresolved areas, so strict success was zero. Weak faults at silent stations were particularly difficult. At 1–4% severity, the observer recovered 44 of 452 leaks and 0 of 433 blockages there. Fixed Hybrid had similar overall fault recall to automatic selection.

**What if exactly half the stations respond?** In another 128 cases per network, scattered outages gave 96.79% fault recall on supply and 63.34% on drains. Clustering the same number of outages reduced recall to 56.25% and 51.01%. Each pair had identical faults and severities.

<details>
<summary>Compare fault recall by station response for the previous release and v5</summary>

![Point recall for supply and drainage at nine partial response levels](docs/response-recall.svg)

Each network has 192 cases per response level, half scattered and half clustered. The two versions saw the same cases. The extra measurements in v5 increased total cost. The 128-case comparison above used a separate set of paired worlds.

</details>

[Breakdowns, costs and training](docs/SELECTION.en.md) · [Verify the release](tools/verify.py) · [Retrain in an independent copy](tools/retrain.py) · [Sample decision log](docs/model-report.png)

## Understand the verdict

| Display | Meaning |
| --- | --- |
| Diagnosis locked | Evidence is fixed. A short explanation identifies unobserved links, unresolved repeat checks or unmet risk thresholds when relevant. |
| Green check, All faults found | After reveal, every fault ID matches, with no misses or false alarms. The observer could still have lacked enough evidence for a network-wide conclusion. |
| Green shield, Exact match | The complete set matches and the observer reached a conclusive result before reveal. This is the strict success criterion. |
| Missed or extra sites | Inspect each location. Misses belonging to offline stations are identified separately. |
| No readings | With 0% availability the observer abstains. There is no hydraulic forecast. |

[Before reveal](docs/coverage-lock.png) · [After reveal, same case](docs/coverage-result.png)

![Leak close-up at Sha Tin Station Circuit and the locked diagnosis](docs/supply-closeup.png)

## Data boundaries

The drainage geometry uses 135,248 public DSD links. Water supply is a road-based proxy with waterworks anchors. Of 62,709 model links, 61,743 are selectable. Territory-wide as-built water main coordinates are unavailable. See [district coverage](docs/DISTRICTS.md) and the [source catalogue](data/sources.csv).

Faults, instruments, inundation, pressure, intervention effects and crew travel are synthetic. Even with HKO rainfall input, this is a research demonstration. Do not rely on its output for flood warnings, excavation or real dispatch decisions.

The package includes Python, hydraulic solvers, maps and the bilingual light/dark interface. Windows must allow temporary AppContainer profiles. Running the demonstration requires no RTX card. Training, browser acceptance and rebuilding use separate development dependencies. Opened records are stored locally in `records`. Exported evidence includes the revealed problem.

[Version 4 baseline](docs/ADAPTIVE.md) · [Historical validation](docs/VALIDATION.md) · [Licences](licenses/) · [繁體中文評委指南](docs/CHALLENGE.md)

## Maps and offline use

[Harbour by day](docs/hong-kong-3d.png) · [Central at night](docs/hong-kong-night.png) · [No reply](docs/quiet-station.png) · [Phone](docs/mobile-station.png)

The Windows download includes the runtime, maps and stored rainfall snapshots. Refreshing HKO weather uses the network. From a Git checkout, run `START.bat` inside `hong-kong`. On first use it downloads the matching ZIP from GitHub, checks its digest and restores the large data files and runtime. For offline setup, place the complete `TIDE-Hong-Kong-Windows-x64.zip` in that directory before launching. Building the geography from scratch requires [additional inputs and tools](docs/SOURCES.md).

[CHEN Qianjin](https://github.com/KevinQianjin) · [TIDE licence](licenses/TIDE.txt) · [Third-party notices](licenses/README.md) · [Compare editions](https://github.com/KevinQianjin/TIDE/blob/main/README.en.md)

© The Government of the Hong Kong Special Administrative Region. Data from the Lands Department, Drainage Services Department, Water Supplies Department, Home Affairs Department and Hong Kong Observatory via [DATA.GOV.HK](https://data.gov.hk/en/terms-and-conditions), the [Common Spatial Data Infrastructure (CSDI) Portal](https://portal.csdi.gov.hk/csdi-webpage/doc/TNC) and departmental sites. The Government and the respective providers retain the intellectual property rights in their data. Processing, interpretation and simulation are by TIDE. No government endorsement is implied.
