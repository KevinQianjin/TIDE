<h1 align="center">TIDE · Virtual City</h1>

<p align="center"><strong>An urban water network world model</strong><br>Find hidden faults in a 3D harbour city and forecast the next 30 minutes of flooding.</p>

<p align="center"><a href="README.md">繁體中文</a> · <strong>English</strong></p>

[Run an experiment](experiments/README.md) · [Browse reports](reports/README.md) · [Developer guide](docs/VALIDATION.md)

<p align="center"><img src="docs/media/tide.gif" alt="The harbour at dusk, a district scan, a burst pipe, an overflowing drain and the street after clearance"></p>

**[Download for Windows](https://github.com/KevinQianjin/TIDE/releases/download/autonomous-2026.12/TIDE-Virtual-City-Windows-x64.zip)** · [Quick start](#quick-start) · [Flood case study](#one-storm-two-outcomes) · [How it works](#how-the-model-chooses-its-next-check) · [Benchmarks](#benchmarks)

**If a crew clears D10 now, how deep will the water be on this street in 15 minutes?**

TIDE is a local 3D simulator for water supply and storm drainage. You can run the same storm twice. Leave the drain alone in one forecast. In the other, clear it and deploy a pump. Stop the timeline at the same minute and compare the view from the same street corner.

You place leaks or blockages on the map. The AI uses noisy measurements to decide where to look next and when it has enough evidence to recommend an action. Once you approve the work, the simulator replays the hidden scenario to test the prediction. The city and readings are synthetic.

**Drains now use full verification by default.** The model located every blockage in 19,998 of 20,000 synthetic mild blockage cases. Mean checks fell from 13.04 to 5.46. [Compare both networks by fault count](#benchmarks)

## Quick start

Run commands from the `virtual-city` folder. [Compare both editions](../README.en.md) · [Hong Kong edition](../hong-kong/README.en.md)

1. Extract the whole ZIP on Windows 10 or 11 x64. Open the `virtual-city` folder and run **`START-EN.bat`**. The first launch unpacks Python and its dependencies locally. The application works offline.
2. Leave the terminal open. Use Chrome or Edge with WebGL 2. If the browser does not open automatically, copy the local URL printed in the terminal.
3. Select **Supply** or **Drains**, place faults on the map and press **Start AI check** once. Pause at any time. Once the model locates a fault, select its marker for a street-level view.

If the page says the connection was refused, follow the [local startup help](docs/STARTUP.md).

| Task | Control |
| --- | --- |
| Traditional Chinese | Run `START.bat` or switch languages at the top right |
| Request a high-performance GPU | Run `START-RTX.bat --lang en`. Check the actual adapter with `START-RTX.bat --check --port 0` |
| Change views | `1` City, `2` Supply, `3` Drains, `0` Overview |
| Explore | Press `P` in the city and choose a subject to follow. Press `H` to hide controls. Use `W A S D` to walk in Street view |
| Stop the server | Press `Ctrl+C` in the terminal |

## A day on the harbour

| From dawn to night | From the ferry to the street |
| :---: | :---: |
| ![The same pier from first light to night as a ferry passes the observation wheel](docs/media/daylight.gif) | ![A ferry, a bus kicking up spray and a pedestrian carrying an umbrella](docs/media/city.gif) |

The clock follows your device by default. Select it to set a time. Try a ferry at dusk, then follow a bus in the rain. Tyre spray changes with speed and water depth. Flooded streets can slow traffic, cause queues or force detours. **Showers in Explore only change the city weather.** Set rainfall and storm locations separately in Drains.

## Finding leaks in the supply network

In **Supply**, set `J03` to Small, `J07` to Medium and `J11` to Large. Set demand to `112%`.

<p align="center"><img src="docs/media/inspection-en.gif" alt="Seven shared meter readings, an underground inspection, the jet at J11 and the repair check"></p>

**Can the model find a leak without visiting it?** A leak changes pressure and flow elsewhere in the network. The first stop at `J06` returns seven shared flow measurements, plus pressure, pipe flow and the pressure change during a valve test. The model then chooses stations where competing explanations predict different readings.

In [this run](reports/service-en.json), the model visited **J06, J08 and J12** and located leaks at **J03, J07 and J11**. Select **Fix & verify** to repair only the selected sites and collect three fresh pairs of readings. Supply inflow fell from **32.38 to 19.11 L/s** in this run. No leak flow remained.

## One storm, two outcomes

In **Drains**, set **All areas** to **140 mm/h** and block `D10` by **82%**. Run the check, drag the timeline and switch between **No action** and **After**.

<p align="center"><img src="docs/media/storm-en.gif" alt="Overflow at D10, a forecast scrub and the street after clearance"></p>

### Why check D11 as well?

D10 and D11 share a meter. After six seconds, the simulator increases the water feed on one branch. The different responses help the model narrow down the fault. In this replay it identified D10 as the likely site, then tested D10 and checked D11 as a reference. The 82% setting describes the capacity lost at D10.

### The street at minute 15

| No action | Clear + pump |
| :---: | :---: |
| ![Water covers the manhole at D10 in the untreated forecast](docs/media/hold.gif) | ![The same manhole is visible after clearance and pumping in the second forecast](docs/media/pump.gif) |
| Near D10 **19.9 cm** | Near D10 **0.0 cm** |
| Deepest point in the district 20.16 cm | Deepest point in the district 5.11 cm |

The GIFs come from an [earlier recording](reports/flood-en.json). The figures come from a [fixed-seed replay with full verification](docs/examples/d10.json). Local depth is the mean of the four cells around D10. Water remains in other low spots even after the manhole is clear. The next table compares the **district peak across all 30 minutes**.

| Option | Peak | Cost | Decision |
| --- | ---: | ---: | --- |
| No action | 42.78 cm | 0 | Baseline |
| Jet flushing | 31.10 cm | 2 | Too unlikely to clear the blockage fully |
| Mechanical clearing | 34.48 cm | 5 | Eligible |
| **Clear + pump** | **31.72 cm** | **11** | **Recommended** |

Costs are in simulated units. Jet flushing starts sooner and has the lowest predicted peak. A single pass restores at most 65 percentage points of design capacity in this model, so the drain would likely remain restricted. The planner requires at least a 95% chance of fully clearing the targets. It then weighs depth, road impact, delay, cost and residual blockage. [See the four calculations](docs/examples/d10.json).

### Checking the prediction

Select **Clear & verify**. The simulator reruns the hidden scenario and independently rechecks all 12 inlets. The peak reached **31.87 cm**, about **0.16 cm** from the forecast. Replaying the same storm without intervention yielded **42.97 cm**.

<p align="center"><img src="docs/media/verification-en.gif" alt="Switching between the streets before and after clearance, then opening the verification record"></p>

<details>
<summary>Replay this case or try several rain cells and blockages</summary>

Interactive runs draw fresh sensor noise. To reproduce this example, run the following from the project root after first launch. The [example script](docs/examples/d10.py) fixes the instrument seed at `26` and uses the same isolated decision process as the interactive application.

```powershell
.\runtime\python\python.exe -I -B -X utf8 docs\examples\d10.py
```

For a harder case, set rain at D02, D07 and D12 to 124, 95 and 147 mm/h respectively. Block only D02 and D07 by 82% and 73%. Does the model wrongly flag D12, where the rain is heaviest? [This two-site run](reports/service-en.json) selected mechanical clearing.

</details>

## How the model chooses its next check

TIDE builds on [BLACK BOX / MTTWorldModel](https://github.com/RioluMeltan/MTTWorldModel), which uses active experiments to infer hidden physical rules. The two water networks share its [Bayesian update](app/bbx/belief.py). Each network has its own physics and instruments.

```mermaid
flowchart TD
    W["Hidden city scenario"] --> S["Noisy sensor readings"]
    S --> B["Update fault probabilities"]
    B -->|More evidence needed| Q["Choose the next inspection"]
    Q --> S
    B -->|Enough evidence| P["Predict pressure or flooding and propose an action"]
    B -->|Conflicting evidence or no budget| U["Report uncertainty"]
    P --> A["Operator confirms the plan"]
    A --> V["Simulate work and recheck"]
    W -.->|Replay for verification| V
```

Both diagnostic workflows run locally. Physics predicts what the instruments should read under each hypothesis. Measurements change the weight assigned to each hypothesis. The [calibration parameters](app/harbour/flood/precision.json) ship with TIDE. Both workflows run without retraining or a cloud API key. The original [learned surrogate](app/bbx/surrogate.py) remains part of the board experiments.

| Step | Supply | Drains |
| --- | --- | --- |
| District sweep | 7 shared flows and 3 local readings | 12 rain gauges sampled 3 times, 3 trunk readings and 6 paired tests sampled 3 times, giving 57 values |
| Next inspection | Rank stations by expected information gain per unit cost | Weigh information gain, suspected sites, control measurements and cost |
| Prediction | Solve for pressure, flow and valve response | Start each plan from the same state and simulate drainage, overflow and water moving across the street |

The [supply solver](app/harbour/hydraulics.py) balances flow and pressure loss across the network. The [drainage solver](app/harbour/flood/hydro.py) advances one second at a time. Only manhole overflow enters the 84 × 64 surface grid. Every five seconds, terrain and water levels determine how water spreads around buildings and raised pavements.

### What can the AI see?

Each interactive job starts a separate decision process. It requests the first survey before it receives any measurements. A [numeric channel](app/harbour/channel.py) carries sensor responses.

| Available to the decision process | Held by the simulator |
| --- | --- |
| Public network, physics, sensor noise and costs | Your map selections, fault severity and actual demand |
| Measurements so far, inspection history and estimates | Rain cell coordinates, configured intensity, random seed and answer key |

In 64 pairs each for [supply](reports/service-boundary.json) and [full verification on drains](reports/economy-boundary.json), the simulator changed hidden scenarios while replaying identical readings. All 448 supply and 624 drainage comparisons matched before dispatch. This checks the scenarios and channels exercised in these tests.

## Benchmarks

The [1,024 supply cases](reports/service.csv) cover 14 possible leak sites and three leak sizes. The [20,000 drainage cases](reports/economy-holdout.json) use the default **full verification** policy with 1–34% capacity loss at each blocked site. Both synthetic blind evaluations group cases by the actual number of faults.

| Simultaneous faults | Supply exact matches | Mean checks | Drainage exact matches | Mean checks |
| --- | ---: | ---: | ---: | ---: |
| 1 | 256 / 256 (100%) | 2.13 | 4,999 / 5,000 (99.98%) | 3.03 |
| 2 | 256 / 256 (100%) | 2.68 | 5,000 / 5,000 (100%) | 4.02 |
| 3 | 256 / 256 (100%) | 2.90 | 4,999 / 5,000 (99.98%) | 5.01 |
| 4 or more | 255 / 256 (99.61%) | 4.39 | 5,000 / 5,000 (100%) | 9.80 |
| **Overall** | **1,023 / 1,024 (99.90%)** | **3.03** | **19,998 / 20,000 (99.99%)** | **5.46** |

**An exact match** requires the full set of fault locations. Extra sites, missed sites and unresolved cases all count as failures. Checks include the district sweep, controls and repeated readings. Post-repair verification is separate. The last group covers 4–14 supply leaks and 4–12 blocked drains. The only supply error occurred when all 14 sites leaked.

**Why do drains need more checks?** Pressure and flow at one station can reveal leaks elsewhere. Drainage requires a local test at every proposed work site and a clear inlet as a reference whenever one exists. One blockage usually takes three checks. The model surveys the district, tests the suspected inlet and checks its neighbour.

<details>
<summary>How the mean fell from 13.04 to 5.46 drainage checks</summary>

On the same 20,000 cases, the previous policy visited all 12 inlets in 18,996 cases. Full verification did so in 1,077. Changing inference and site selection alone still took 12.84 checks on average. Most of the improvement came from [timing the water feed](app/harbour/flood/manifold.py) to distinguish the two branches of each shared meter. The model requires 95% confidence in the full set and at most 0.5% estimated risk of omitting a blockage. Under the local confirmation rules, getting every case right in this sample would require at least 5.45 checks on average.

An experimental budget policy averaged 4.94 checks and reached 94.565% exact matches. It stopped early with 1,085 unresolved cases, all involving 9–12 blockages. Full verification remains the default to preserve coverage of these cases.

In a [source preview](docs/RENDERER-STARTUP.md#drain-strategies), open **… → Drain strategies** and choose **Explore 4–12 clogs**. Switch between average visits, exact sets and unresolved cases. After a drain recheck, **Compare drain strategies** in the inspection details opens the group with the same number of clogged inlets.

The simulation assumes synchronized feed equipment is already installed. The reported costs exclude installation and energy. In a separate stress test, adding a persistent feed error with a standard deviation of 0.25% reduced full verification to 465 correct cases out of 1,024.

[Validation report in Chinese](reports/economy-validation.md) · [Trial records](reports/economy-holdout.csv) · [Instrument sensitivity](reports/economy-controls.json)

</details>

<details>
<summary>30-minute forecasts, rendering performance and reproduction</summary>

Full verification located all faults in the [original 256 mild blockage cases](reports/economy-service.json), averaging 5.45 checks. The forecast metrics below come from those 256 end-to-end simulations.

In the [source preview](docs/RENDERER-STARTUP.md#drain-strategies), choose **… → Drain strategies → Repair outcomes** to compare clearance, visits and peak water depth on those same cases. The limited policy waited in 15 cases. All 15 rechecks correctly reported that clogs remained.

Choose **Storms** and drag across the chart to compare the strategies on one storm at a time. Try the last two cases with **Waits only** checked. Both recorded zero peak water depth even though the limited policy left inlets clogged.

| 30-minute forecast | No action | Model-selected plan |
| --- | ---: | ---: |
| Mean absolute error in district peak depth | 0.132 cm | 0.117 cm |
| Overflow event F1 | 0.989 | 0.986 |

- **Overflow** is scored for 12 inlets over four windows bounded by minutes 0, 5, 10, 15 and 30. At least 10 litres of spill at one inlet in one window counts as an event. A probability of 50% or more counts as a positive forecast.
- **Rendering** used an RTX 5050 Laptop GPU, headless Chromium, a 1440 × 900 viewport and an adaptive drawing buffer. [Five scenes at the default browser clock](reports/rtx-scenes.json) each averaged 60 FPS. [A separate four-scene run with vsync disabled](reports/rtx-throughput.json) measured 34.81–45.55 FPS. The GIFs are edited and time-compressed.
- **Reproduction** with `VERIFY.bat` runs Python tests and checks the original model report. `experiments\SERVICE.bat` replays the [supply and previous drainage benchmarks](reports/service.csv). See the [validation guide](docs/VALIDATION.md) to replay full verification. The [1,000 original board worlds](app/docs/RESULTS.md) are a separate benchmark.

</details>

## Architecture

| Layer | Implementation |
| --- | --- |
| Interactive city | React, TypeScript, Three.js, [Liquid Glass](https://github.com/bilalgursen/liquid-glass) and the [street renderer](frontend/src/scene/) |
| Local service | Python, FastAPI and [scenario state](app/harbour/server.py) |
| Supply | [District meters](app/harbour/supply_zones.py) · [Fault inference](app/harbour/supply_inference.py) |
| Drains | [Full verification](app/harbour/flood/economy.py) · [Paired inference](app/harbour/flood/blind.py) · [Surface flow](app/harbour/flood/terrain.py) · [Action selection](app/harbour/flood/maintenance.py) |

See the [development guide](docs/VALIDATION.md) to build from source. If the port is busy, run `START-EN.bat --port 0`. For a blank scene, check that hardware acceleration and WebGL 2 are enabled.

> **Scope** · The city, weather and instruments are synthetic. Street elevations are illustrative. Surface water does not feed pressure back into the pipes. The simulation is for research and demonstration only. Do not use it for operational flood warnings or engineering decisions.

**[CHEN Qianjin](https://github.com/KevinQianjin)** · [MIT license](LICENSE) · [Upstream projects, artwork and third-party licenses](licenses/README.md)
