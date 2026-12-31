<h1 align="center">TIDE · Hong Kong v6</h1>

<p align="center"><strong>Set a blind water-network challenge across Hong Kong</strong><br>Keep the answer private. Watch the AI inspect the network, forecast the next 30 minutes and check the effect of a repair.</p>

<p align="center"><a href="README.md">繁體中文</a> · <strong>English</strong></p>

![Storm drains and water supply, from Victoria Harbour to Central](docs/hong-kong.gif)

**[Start](START.bat)**　·　[Judge guide](docs/CHALLENGE.en.md)　·　[Results](docs/v6-results.html#en)　·　[Four-page PDF](docs/v6-evaluation-en.pdf)　·　[Evaluation](docs/V6.en.md)　·　[Map sources](docs/SOURCES.md)

Three pipes have a fault. The AI has found two. Should it send a crew to look for another one? Follow the search on a single map and inspect the evidence behind each visit. At the start, only the judge knows how many faults to look for.

The map covers all 18 districts. The storm-drain network follows **135,248 public links** from the Drainage Services Department. Water supply uses a road and water-facility proxy with 62,709 links, of which 61,743 accept challenges. Faults, instrument readings and flows are simulated. Select links in 2D or inspect terrain and buildings in 3D.

**[Download Hong Kong v6 for Windows](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/TIDE-Hong-Kong-v6-Windows-x64.zip)** · [Download interactive report](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/v6-results.html) · [SHA-256](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/SHA256SUMS.txt)

A Git checkout restores missing runtime and map files from the verified release on first launch. For offline setup, put the ZIP next to `GET-ASSETS.cmd` and run the launcher again. Open the interactive HTML in a browser after downloading.

## First run

1. Extract the full ZIP into a short, writable folder on Windows 11 x64. Open `TIDE-HK-v6`, double-click **[START.bat](START.bat)** and keep the console open. The display normally opens on [port 8906](http://127.0.0.1:8906/). If the port is busy, use the URL printed in the console. Maps, models and runtime are included. The application runs without an RTX GPU.
2. Select **Storm drains** or **Water supply**, then **Create challenge**. For a local demo select **Open judge window**. For independent judging, use two computers as described in the [judge guide](docs/CHALLENGE.en.md).
3. On the judge map select 0–96 existing links across districts. Set a separate position and severity for each. Try drains `SWD4061772` at 27% and `SWD7061807` at 3%, 90 mm/h rain, 100% station availability and 1× noise. Water supply supports demand changes. Drains support local rain cells and Hong Kong Observatory snapshots.
4. Select **Seal & start inspection**. Keep the judge window open. The display starts automatically and the AI chooses how to sample and where to visit. Pause, speed up or replay the search. Click a link ID for a close-up.
5. After the lock, preview the leak or flood forecast. The judge saves a receipt before revealing the answer. Once the case passes verification, apply the simulated recommendation and run a fresh blind check. Press Ctrl+C in the console to stop.

![Current inspection, confirmed faults and the next action](docs/v6-active-en.png)

## Try an outage and high noise

Set availability to **37%** and noise to **1.5×**. Select **No reply** to see the gaps. The AI uses hydraulic responses at nearby stations to rank extra visits. A positive diagnosis still requires direct evidence from the link itself. If a whole region is silent, the AI may be unable to narrow the search. At 0% availability it reports no sites and produces no flow forecast.

Next try **100% availability and 2× noise**. The controller can adjust when it samples. Each visit still buys three level measurements. Open **Inspection evidence** to follow its decisions. You can return to the original forecast after the reveal.

![Forecast and actions on the left, inspection evidence on the right before reveal](docs/v6-forecast-en.png)

## Paired v5 and v6 results

Each network has **4,096 fresh cases with full coverage**. Each case has 0, 1, 2, 3, 4, 6, 9 or 12 faults. The same cases run at three noise levels. A strict pass requires the complete set of links, no false positives and enough evidence to conclude before reveal. Empty cases require a correct all-clear. Extra sites count incorrect links. Mean visits include repeats.

<!-- six:results -->

| Condition | v5 | v6 Exact passes | Mean visits · v5 → v6 | v6 Extra sites |
| --- | ---: | ---: | ---: | ---: |
| Supply · 1× | 99.95% | 4,095/4,096 · 99.98% | 6.77 → 6.75 | 0 |
| Supply · 1.5× | 99.61% | 4,093/4,096 · 99.93% | 11.10 → 9.66 | 0 |
| Supply · 2× | 92.31% | 4,075/4,096 · 99.49% | 14.48 → 11.45 | 0 |
| Drains · 1× | 99.95% | 4,096/4,096 · 100.00% | 6.83 → 6.81 | 0 |
| Drains · 1.5× | 99.80% | 4,087/4,096 · 99.78% | 11.84 → 10.20 | 0 |
| Drains · 2× | 82.45% | 4,080/4,096 · 99.61% | 14.81 → 11.75 | 0 |

### Partial coverage, scored by fault

| Network | v6 All-site recall | v5 Recovered in gaps | v6 Recovered in gaps | Mean extra visits · v5 → v6 |
| --- | ---: | ---: | ---: | ---: |
| Supply | 5,045/7,992 · 63.13% | 1,426/4,526 · 31.51% | 1,579/4,526 · 34.89% | 2.95 → 4.81 |
| Drains | 3,857/7,992 · 48.26% | 289/4,534 · 6.37% | 399/4,534 · 8.80% | 7.07 → 1.05 |

<!-- /six:results -->

A separate set of 1,728 partial-coverage cases per network covers nine availability levels and two outage layouts. Every partial case scores zero for strict completion. The green **All faults found** check means the locations matched at reveal. Only the **Exact match** shield counts as a strict pass.

**The separate 96-fault check** used full coverage at 1× and 2×. Both networks passed 8/8 at 1×. At 2× each found 767/768 sites but reached the 204-action limit in every case, scoring 0/8 strict passes.

Open [v6-results.html](docs/v6-results.html#en) locally to compare noise, incident count, weakest fault and equal caps on extra visits. Expand **Action outcomes** and switch between 100% and 37% response to compare recommendations, costs, forecasts and simulated outcomes for the same incident. Select **Higher loss** or **More overflow** to inspect a mistake or trade-off. See the [evaluation](docs/V6.en.md) for original v5 cases, 96 simultaneous faults, costs, failures and confidence intervals.

## Verification and limits

- **[VERIFY.bat](VERIFY.bat)** checks local files, restores the original baseline and recomputes scores from the v6 ledgers. It uses a disposable copy in `.run`. To check an individual challenge, use the judge's own saved receipt and that challenge's export.
- Windows must support temporary AppContainer profiles. The judge retains the private settings and answer until reveal. The solver receives the public network, instrument specification, models and integer readings. Some conditions can be inferred from the response count and signal variation.
- Archived rainfall works offline. Updating Hong Kong Observatory data requires a connection. Revealed cases are stored locally in `records` and in their exports.
- **Research demonstration only.** The project does not have as-built water main positions, field telemetry or verified incident labels. Even when using recorded rainfall, these estimates cannot support operational flood warnings, excavation or dispatch.

[Districts](docs/DISTRICTS.md) · [Data inventory](data/sources.csv) · [v5 baseline](docs/SELECTION.en.md) · [v4 baseline](docs/ADAPTIVE.md) · [Earlier validation](docs/VALIDATION.md)

[CHEN Qianjin](https://github.com/KevinQianjin) · [TIDE licence](licenses/TIDE.txt) · [Third-party notices](licenses/README.md)

© The Government of the Hong Kong Special Administrative Region. Data from the Lands Department, Drainage Services Department, Water Supplies Department, Home Affairs Department and Hong Kong Observatory via [DATA.GOV.HK](https://data.gov.hk/en/terms-and-conditions), the [Common Spatial Data Infrastructure (CSDI) Portal](https://portal.csdi.gov.hk/csdi-webpage/doc/TNC) and departmental sites. The Government and the respective providers retain the intellectual property rights in their data. Processing, interpretation and simulation are by TIDE. No government endorsement is implied.
