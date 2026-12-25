<h1 align="center">TIDE</h1>

<p align="center"><strong>An urban water network world model</strong><br>Find hidden faults in a 3D harbour city and forecast the next 30 minutes of flooding.</p>

<p align="center"><a href="README.md">繁體中文</a> · <strong>English</strong></p>

<p align="center"><img src="docs/media/tide.gif" alt="The harbour at dusk, a district scan, a burst pipe, an overflowing drain and the street after clearance"></p>

**[Download for Windows](https://github.com/KevinQianjin/TIDE/archive/refs/heads/main.zip)** · [Quick start](#quick-start) · [Flood case study](#one-storm-two-outcomes) · [How it works](#how-the-model-chooses-its-next-check) · [Benchmarks](#benchmarks)

**If a crew clears D10 now, how deep will the water be on this street in 15 minutes?**

TIDE is a local 3D simulator for water supply and storm drainage. You can run the same storm twice. Leave the drain alone in one forecast. In the other, clear it and deploy a pump. Stop the timeline at the same minute and compare the view from the same street corner.

You place leaks or blockages on the map. The AI uses noisy measurements to decide where to look next and when it has enough evidence to recommend an action. Once you approve the work, the simulator replays the hidden scenario to test the prediction. The city and readings are synthetic.

## Quick start

1. Extract the whole ZIP on Windows 10 or 11 x64. Run **`START-EN.bat`**. The first launch unpacks Python and its dependencies locally. The application works offline.
2. Leave the terminal open. Use Chrome or Edge with WebGL 2. If the browser does not open automatically, copy the local URL printed in the terminal.
3. Select **Supply** or **Drains**, place faults on the map and press **Start AI check** once. Pause at any time. Once the model locates a fault, select its marker for a street-level view.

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

D10 and D11 share a sensor. In this run, the district sweep assigned an **82.03% probability** to a blockage at D10. That number describes how likely a blockage is. The 82% you entered describes how much capacity it removes. After testing D10 directly, the model checked D11 to see whether the other branch could explain the shared reading.

### The street at minute 15

| No action | Clear + pump |
| :---: | :---: |
| ![Water covers the manhole at D10 in the untreated forecast](docs/media/hold.gif) | ![The same manhole is visible after clearance and pumping in the second forecast](docs/media/pump.gif) |
| Near D10 **20.0 cm** | Near D10 **0.0 cm** |
| Deepest point in the district 20.22 cm | Deepest point in the district 5.11 cm |

Both views come from the [forecast before dispatch](reports/flood-en.json). The manhole is visible again while water remains in other low spots. The table below compares the **district peak across the full 30 minutes**.

| Option | Peak | Cost | Decision |
| --- | ---: | ---: | --- |
| No action | 42.91 cm | 0 | Baseline |
| Jet flushing | 31.21 cm | 2 | Too unlikely to clear the blockage fully |
| Mechanical clearing | 34.60 cm | 5 | Eligible |
| **Clear + pump** | **31.83 cm** | **11** | **Recommended** |

Costs are in simulated units. Jet flushing starts sooner and has the lowest predicted peak. A single pass restores at most 65 percentage points of design capacity in this model, so the drain would likely remain restricted. The planner requires at least a 95% chance of fully clearing the targets. It then weighs depth, road impact, delay, cost and residual blockage. [See the four calculations](docs/examples/d10.json).

### Checking the prediction

Select **Clear & verify**. The simulator reruns the hidden scenario and independently rechecks all 12 inlets. The peak reached **31.87 cm**, about **0.04 cm** from the forecast. Replaying the same storm without intervention yielded **42.97 cm**.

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

Both diagnostic workflows run locally. Physics predicts what the instruments should read under each hypothesis. Measurements change the weight assigned to each hypothesis. Neither workflow requires a cloud AI key or model training. The original [learned surrogate](app/bbx/surrogate.py) remains part of the board experiments.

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

Across [128 paired tests](reports/service-boundary.json), changing the hidden scenario while keeping readings fixed produced zero differences in 1,152 comparisons before dispatch. This checks the tested channels and cases. [Bulk trials](experiments/service.py) run the same decision logic in process. The [isolation tests](experiments/service_boundary.py) run it in separate processes.

## Benchmarks

The [3,584 synthetic cases](reports/service.json) are grouped below. **Exact localization** requires the complete set of fault sites. Extra sites, missed sites and abstentions all count against the rate. Visits include the district sweep.

| Scenario | Exact | Unsure | Mean visits |
| --- | ---: | ---: | ---: |
| Supply, varied leak sizes | 1,023 / 1,024 (99.90%) | 0 | 3.03 |
| Wet, 35–100% blockage | 2,041 / 2,048 (99.66%) | 7 | 4.97 |
| Wet, 1–34% blockage | 129 / 256 (50.39%) | 12 | 6.00 |
| Dry, blocked | 128 / 128 | 0 | 5.88 |
| Wet, unobstructed | 128 / 128 | 0 | 3.06 |

**Mild blockages are the main weakness.** In 256 cases, the model returned 115 incorrect sets and abstained 12 times. These errors affect which sites receive service.

In the 2,048 main wet cases, adaptive checks cost **17.11** simulated units on average. Inspecting in random order under the same budget and stopping rules cost **36.21**. Choosing the next site from the evidence cut inspection costs by **52.75%**. In 800 cases the first local test was at an unobstructed inlet.

| 30-minute forecast | No action | Model-selected plan |
| --- | ---: | ---: |
| Mean absolute error in district peak depth | 0.375 cm | 0.295 cm |
| Overflow event F1 | 0.981 | 0.989 |

<details>
<summary>Metric definitions, rendering performance and reproduction</summary>

- **Overflow** is scored for 12 inlets over four windows bounded by minutes 0, 5, 10, 15 and 30. At least 10 litres of spill at one inlet in one window counts as an event. A predicted probability of 50% or more counts as positive. The maximum relative water balance error was `1.625 × 10⁻¹⁴`.
- **Rendering** used an RTX 5050 Laptop GPU, headless Chromium, a 1440 × 900 viewport and an adaptive drawing buffer. [Five scenes at the default browser clock](reports/rtx-scenes.json) each averaged 60 FPS. [A separate four-scene run with vsync disabled](reports/rtx-throughput.json) measured 34.81–45.55 FPS. The GIFs are edited and time-compressed.
- **Reproduction** with `VERIFY.bat` runs 308 Python tests and checks the original model report. `SERVICE.bat` repeats the isolation tests and 3,584 cases against the [trial records](reports/service.csv). The [1,000 original board worlds](app/docs/RESULTS.md) are a separate benchmark.

</details>

## Architecture

| Layer | Implementation |
| --- | --- |
| Interactive city | React, TypeScript, Three.js, [Liquid Glass](https://github.com/bilalgursen/liquid-glass) and the [street renderer](frontend/src/scene/) |
| Local service | Python, FastAPI and [scenario state](app/harbour/server.py) |
| Supply | [District meters](app/harbour/supply_zones.py) · [Fault inference](app/harbour/supply_inference.py) |
| Drains | [Paired inference](app/harbour/flood/blind.py) · [Surface flow](app/harbour/flood/terrain.py) · [Action selection](app/harbour/flood/maintenance.py) |

See the [development guide](docs/VALIDATION.md) to build from source. If the port is busy, run `START-EN.bat --port 0`. For a blank scene, check that hardware acceleration and WebGL 2 are enabled.

> **Scope** · The city, weather and instruments are synthetic. Street elevations are illustrative. Surface water does not feed pressure back into the pipes. The simulation is for research and demonstration only. Do not use it for operational flood warnings or engineering decisions.

**[CHEN Qianjin](https://github.com/KevinQianjin)** · [MIT license](LICENSE) · [Upstream projects, artwork and third-party licenses](licenses/README.md)
