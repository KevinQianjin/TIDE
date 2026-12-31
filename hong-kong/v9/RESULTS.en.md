# TIDE HK V9 | Validation report

[Usage](README.en.md) · [繁體中文](RESULTS.md) · [Registered protocol](results/locked.json) · [Fresh totals](results/fresh.json)

**Decision.** Keep the V7 acquisition sequence and the V8-M position estimator. Use the joint posterior median to forecast severity on already confirmed links with a silent station. This conditional estimator passed its independent gate. Recovery did not increase. All six primary metrics fell short of their first targets. All reported tests use synthetic worlds.

## What the scores mean

- **Silent recovery** uses all true blockages at nonresponding stations as its denominator. A shortlist, an unconfirmed hypothesis and an uncertain finding earn no credit. **All-site recall** uses every true blockage.
- **Location set match** requires every link to agree in one world. One extra or missing link fails. There were 432 empty cases. Restricting to the 3,024 cases with blockages gives 832 matches (27.51%).
- **Strict success** additionally requires valid readings and a final status of located or clear. All worlds in this cohort had partial outages. Of 3,456 decisions, 2,131 were partial and 1,325 uncertain. Strict success remains **0 / 3,456**.
- **Visits** count the original `visits` field. There were 38,251 site visits (11.068 per world), including 20,877 mobile checks on silent links (6.041 per world). The separate `actions` metric includes automated survey commands. Reference and V9 have identical per-world actions, order, clocks, channels, readings, simulated time and charges. All three stimuli are unchanged. There is no added energy or borrowing across worlds.

## Original goals and independent results

| Endpoint | Count | V9 | 95% interval | Original tiers |
|---|---:|---:|---:|---:|
| Silent-site recovery | 782 / 9,138 | 8.56% | 7.84% – 9.27% | 12 / 15 / 20% |
| All-site recall | 7,627 / 15,984 | 47.72% | 46.11% – 49.35% | 50 / 52 / 55% |
| Scattered outages | 757 / 4,549 | 16.64% | 15.39% – 17.92% | 23 / 28 / 35% |
| Clustered outages | 25 / 4,589 | 0.54% | 0.34% – 0.76% | 1 / 2 / 5% |
| Silent sites at 1–9% severity | 6 / 1,368 | 0.44% | 0.14% – 0.82% | 1 / 3 / 5% |
| Location set match | 1,264 / 3,456 | 36.57% | 34.95% – 38.18% | 39 / 42 / 45% |

Percentile intervals use 4,096 draws of complete paired worlds, keeping all simultaneous faults together. They describe variation within the synthetic design. Observing zero false positives does not guarantee zero risk.

The observer confirmed 6,845 of 6,846 blockages at responding stations. Holding that result constant, joint attainment of the silent recovery and all-site recall tiers requires **1,147, 1,467 and 1,947** silent confirmations. Shortfalls are **365, 685 and 1,165**. [Target counts and group totals](results/findings.json)

### Number of faults

| Faults | Cases | Silent recovery | Recall | Set matches | Mean visits |
|---|---:|---:|---:|---:|---:|
| 0 | 432 | — | — | 432 (100.00%) | 8.26 |
| 1 | 432 | 10 / 232 (4.31%) | 48.61% | 210 (48.61%) | 8.24 |
| 2 | 432 | 42 / 495 (8.48%) | 47.57% | 146 (33.80%) | 8.86 |
| 3 | 432 | 72 / 750 (9.60%) | 47.69% | 120 (27.78%) | 9.62 |
| 4+ | 1,728 | 658 / 7,661 (8.59%) | 47.70% | 356 (20.60%) | 13.39 |

### Station availability

| Available | Cases | Silent recovery | Recall | Set matches | Mean visits |
|---|---:|---:|---:|---:|---:|
| 1% | 384 | 14 / 1,757 (0.80%) | 1.86% | 49 (12.76%) | 4.57 |
| 5% | 384 | 68 / 1,691 (4.02%) | 8.61% | 56 (14.58%) | 8.46 |
| 10% | 384 | 118 / 1,591 (7.42%) | 17.06% | 58 (15.10%) | 11.14 |
| 20% | 384 | 148 / 1,416 (10.45%) | 28.60% | 66 (17.19%) | 12.84 |
| 37% | 384 | 148 / 1,141 (12.97%) | 44.09% | 83 (21.61%) | 13.96 |
| 50% | 384 | 144 / 886 (16.25%) | 58.16% | 107 (27.86%) | 13.94 |
| 75% | 384 | 82 / 459 (17.86%) | 78.77% | 187 (48.70%) | 13.27 |
| 90% | 384 | 55 / 175 (31.43%) | 93.24% | 290 (75.52%) | 11.60 |
| 99% | 384 | 5 / 22 (22.73%) | 99.04% | 368 (95.83%) | 9.83 |

At 99% availability there were only 22 silent blockages. One additional recovery changes that row by 4.55 percentage points. Recall uses a different denominator.

### Instrument noise

| Noise | Cases | Silent recovery | Recall | Set matches | Mean visits |
|---|---:|---:|---:|---:|---:|
| 1× | 1,152 | 309 / 3,045 (10.15%) | 48.65% | 432 (37.50%) | 9.37 |
| 1.5× | 1,152 | 249 / 3,047 (8.17%) | 47.48% | 421 (36.55%) | 10.83 |
| 2× | 1,152 | 224 / 3,046 (7.35%) | 47.02% | 411 (35.68%) | 13.01 |

## Feasibility before scaling

**1 · Topology.** Rebuilding connectivity from the endpoints yields 16,918 components, 135,248 links and 67,624 synthetic stations. There are 6,584 single-link components and 7,436 components with just one station. Of 817 reused labels, 794 span multiple components. Another 56 close pairs within 0.35 m lack an identifier on at least one end. Even pooling all of them would add just 1.46 percentage points of structural exposure for uniform link sampling under scattered loss. We made no connections. [Topology](results/topology.json) · [Label sensitivity](results/gaps.json)

**2 · Observability.** When two configurations induce identical distributions for all permitted measurements, those readings cannot distinguish them. This statement concerns only those measurement channels. For 6,040 of 9,138 silent blockages, the entire component was unresponsive. The observer recovered 782 of the remaining 3,098. Under clustered loss, 4,478 of 4,589 silent blockages had no same-component responder. Even perfect selection and perfect proof could yield at most 52 (1.13%) on these clustered cases under the original per-world allowances, protected prefix and same-component constraint. Different observation designs can have different ceilings. [Historical envelopes](results/ledger.json) · [Fresh coverage](results/findings.json)

**3 · Distinguishability.** The [public response table](results/operator.json) covers 12,661,540 source–receiver relations. The analysis removes repeated delayed epochs, whitens the remaining signal for instrument grade and temporal correlation, and measures the closest response from either health or any other single restriction of continuous strength. Under this operator, severity changes a single link's signature by a monotone scalar. A clipped projection finds the strongest rival. This is a design metric.

- Across 144 small components and three noise levels, we enumerated 2,703 choices. Energy ranking separated 2,780 hypotheses, maximizing detection separated 3,052 and optimizing location discrimination separated 3,110. Methods used the same half-station budget, rounded up. All channels would separate 3,371. [Exact subset comparison](results/contrast.json)
- The citywide nominal study used 18 public synthetic layouts, 1,387,644 silent locations and 47,891,918 ordered comparisons. At 9% severity and standard noise, about 0.84% cleared the nominal location margin. This calculation assumes one fault and omits gain drift. It does not measure recall. [Separation study](results/atlas.json)

**4 · Acquisition.** The advisory utility combines the hydraulic posterior with a model-based lower bound on passing one mobile check. Consider replacing only a residual visit that the public hard limit guarantees is the last. Perfect choices and confirmations could add at most 161 recoveries, yielding 943 against a joint minimum of 1,147. Post-lock first-choice hits rose from 2 to 4 when no further check was authorized. No dispatch change qualified. [Decision screen](results/action-fresh.json) · [Numerical checks](results/math.json)

**5 · Independent observation studies.** An idealized assignment with a separate failure domain for every link within its component gives about 6.19 percentage points of structural headroom under scattered outages. Relabelling pairs with a fixed per-link response mask gives zero. In a one-pass, 100 m exchange study, keeping every lead no longer than before yielded 0.0211 points. Keeping the combined and maximum spans bounded yielded 0.0483 points. Some clustered orientations worsened. [Layout study](results/resilience.json)

Reversing all three stimulus signs in selected components preserved endpoints, magnitudes, energy, nominal mechanical work and measurement count. Across 24,977,592 location, severity and noise combinations, the original design separated 679,823. Nominal public sign choice separated 682,871, a gain of just 0.0122 percentage points. Even choosing separately for each hypothesis gained only 0.0642 points. This intervention never ran in a scored world. [Polarity study](results/polarity.json)

## What passed its gate

The [registered design](results/locked.json) separates the original confirmation and resource criteria from a secondary forecast decision. That decision concerns severity only on silent links that already passed the original proof. An [independent draw](results/fresh-commitment.json) followed qualification.

| Stage | Worlds | Silent recovery | Reference MAE | Joint median MAE | 95% interval for change |
|---|---:|---:|---:|---:|---:|
| P3 | 54 | 13 / 141 | 0.5008 | 0.4615 | -0.3957 … 0.1906 |
| P4 | 216 | 66 / 589 | 0.5679 | 0.3788 | -0.3259 … -0.0619 |
| P5 | 432 | 120 / 1,188 | 0.5963 | 0.4917 | -0.1950 … -0.0143 |
| P6 | 3,456 | 782 / 9,138 | 0.6013 | 0.4565 | -0.1782 … -0.1135 |

P3 through P5 are cumulative. P6 uses 3,456 distinct worlds, 64 per availability, outage pattern and noise cell. MAEs are percentage points of restricted capacity. The change is V9 minus reference. The upper endpoint of its paired 95% interval had to be below zero.

The [estimator](app/nine_evidence.py) combines the existing local posterior with the field likelihood on a 1–100% grid. It accounts for other confirmed restrictions, duplicate epochs and shared calibration drift. Disjoint evidence intervals, negligible field information or a median outside the original local range cause a fallback to the local median. The field contributed to 745 of 782 estimates. The rounded original mean scored 0.5396 MAE, the local median 0.5371 and the joint median 0.4565. The paired difference vs the local median was between −0.1142 and −0.0476 at 95%. Rounding alone does not explain the gain.

On the integer severity grid the original estimate rounded to the correct level in 416 / 782 cases (53.20%). V9 returned the correct level in 467 / 782 (59.72%), a gain of 6.52 percentage points. These 51 additional correct levels refer to the same confirmed sites.

The first three screens used 432 worlds and 1,585 summed worker seconds. The 3,456 independent pairs used another 17,463 worker seconds, about 4.85 worker-hours. Concurrent workers are counted separately. These figures exclude regressions, physics checks and packaging, so they do not measure elapsed delivery time.

### Sensitivity by noise and severity

These [additional subgroups](results/variation-fresh.json) are descriptive and were calculated after opening. Each group conditions on existing confirmations. The model and acceptance rules remained fixed. The 782 estimates also had an RMSE of 0.8088 for the original and 0.7594 for V9.

| Subgroup | Confirmed | Original MAE | V9 MAE | Change |
|---|---:|---:|---:|---:|
| Noise 1× | 309 | 0.4011 | 0.2557 | -0.1455 |
| Noise 1.5× | 249 | 0.6197 | 0.4940 | -0.1257 |
| Noise 2× | 224 | 0.8571 | 0.6920 | -0.1652 |
| Severity 1–9% | 6 | 0.0967 | 0.1667 | 0.0700 |
| Severity 10–34% | 133 | 0.3708 | 0.2632 | -0.1077 |
| Severity 35–69% | 291 | 0.5618 | 0.4330 | -0.1288 |
| Severity 70–100% | 352 | 0.7297 | 0.5540 | -0.1757 |

The mean absolute error rose for the six confirmed mild restrictions. Only 6 of 1,368 silent sites in this band were recovered. There is no evidence here of an improvement in mild-blockage detection or severity estimation.

### 30-minute hydraulic sensitivity

Hold locations, initial conditions, routing and two fixed rains constant. Compute both forecasts from locked estimates before instantiating the answer for grading. Include the entire components containing a confirmed silent link in 544 worlds, retaining other missed blockages in the reference. Discharge MAE covers 31 minute stamps per confirmed silent link. For spill volume we sum the absolute error at each junction and 10-second bin and average by eligible world.

| Rain | Flow MAE, m³/s | Absolute spill error, m³ | Spill better / worse / equal |
|---|---:|---:|---:|
| 90 mm/h | 0.001752 → 0.001269 | 5.127 → 3.635 | 197 / 74 / 273 |
| 180 mm/h | 0.003182 → 0.002258 | 10.981 → 7.875 | 262 / 92 / 190 |

This [secondary comparison](results/impact.json) uses the same routing model on both sides. It does not validate street extent, operational weather forecasts or flood prevention in Hong Kong. [Registered method](results/impact-plan.json)

### Network-wide effect

This [post-opening check](results/network-effect.json) includes all 3,456 worlds and 15,984 blockages, including completely silent components, missed restrictions and 432 worlds without any blockage. Only 544 worlds (15.74%) had a confirmed blockage at a silent station. Predictions were identical in the other 2,912. The relative improvement is much smaller across the whole network.

| Rain | Absolute spill error per world, m³ | Reduction | Paired 95% interval for change, m³ | Better / worse / equal |
|---|---:|---:|---:|---:|
| 90 mm/h | 64.2035 → 63.9685 | 0.366% | −0.4036 to −0.0846 | 197 / 74 / 3,185 |
| 180 mm/h | 171.5421 → 171.0532 | 0.285% | −0.7727 to −0.2466 | 262 / 92 / 3,102 |

The [checker](Check-Network.py) starts with a full no-fault projection, then routes each set of locked estimates. The referee separately computes reference flows in every affected component. Both error totals include unchanged regions. Subtracting only after adding large common errors affected the sign of tiny changes in 3 and 6 cases respectively through rounding. We calculate paired changes inside the affected components first and check that the remaining projections are identical in each case. This exploratory check has no role in the original decision.

### Independent solver limits

EPA SWMM 5.2.4 ran on seven complete components meeting geometry criteria, two rainfall rates and six restriction patterns, including simultaneous restrictions. Each run used three minutes of warm-up and a 30-minute observation period. Only 14 of 84 original dynamic-wave tests passed absolute continuity error < 0.1%. The separate storage model passed 84 of 84. Explicit 1.35 m² shaft storage in a separate dynamic-wave sensitivity study passed 23 of 84, with worst error increasing to 8.36%. Shorter time steps also failed to stabilize the original results. We report all models separately. These tests cannot establish field accuracy.

[Original dynamic wave](results/wave.json) · [Step sensitivity](results/routing.json) · [84-case checks](results/flows.json) · [Shaft sensitivity](results/shafts.json) · [EPA node equations](https://github.com/USEPA/Stormwater-Management-Model/blob/develop/src/solver/node.c) · [EPA dynamic wave](https://github.com/USEPA/Stormwater-Management-Model/blob/develop/src/solver/dynwave.c)

## Isolation and regression

Only the public models and allowed measurements enter inference. Each batch checks Windows AppContainer status, a one-process job, blocked network, external file and write access, clean exit and profile removal. The judge keeps the challenge, answer, fault count, availability, noise and outage settings. Two valid signed challenges reproduced all 372 frames. One additional challenge supplied readings inconsistent with its sealed setup and failed at opening. Identical measurements under different seals produced identical decisions and forecasts before opening.

The development copy passed all 118 inherited tests and 21 additional ones. The clean build passed seven controls, 41 tamper checks and two hidden-world pairs. [Verification](results/checks.json) · [Protected files](results/protected.json) · [Tamper checks](results/negative-controls.json)

After regrading the [archive](results/archive.json) under the original rules, we [reran 61,744 cases](results/history.json) in V9. These comprised 36,120 drainage and 25,624 supply cases. Every original proof, detection and inspection count matched, with zero false positives. A separate Windows installation also passed a new 54-case screening run. Neither cohort contributes to P6.

Among 15,112 partial-outage drainage cases, severity MAE on 3,897 confirmed silent blockages fell 21.7%, from 0.6289 to 0.4924 percentage points. Only 24 confirmed silent sites were in the 1–9% band, where MAE rose from 0.0617 to 0.0833. These [historical subgroups](results/variation-historical.json) describe reused cases and cannot establish independent performance.

## Replication

Run inside an installation built with [Build-V9.ps1](Build-V9.ps1). Start with `pilot`. Continue in the same installation, one study at a time.

```powershell
$py = '.\runtime\python\python.exe'
& $py -I -B -X utf8 -u tools\nine_reproduce.py --through pilot
& $py -I -B -X utf8 -u tools\nine_reproduce.py --through qualification --workers 2
& $py -I -B -X utf8 -u tools\nine_reproduce.py --through fresh --workers 2
```

Replication commits its own private draws, retains finished batches and stops at a failed gate. Counts will vary with sampling. The OS must permit creation and removal of temporary AppContainer profiles. Review `reports\v9` and keep `evidence\v9` private. The 61,744 historical worlds require the original private archive. For an opened challenge, the full `REPLAY-V9.bat` reconstructs each available drainage forecast. The smaller evidence archive verifies signatures, summaries and recorded frame hashes without rebuilding the map simulation.

To repeat the all-network check after your own complete P6 run, execute `& $py -I -B -X utf8 -u ..\Check-Network.py` in the same directory when using the default installation location. The check requires the original private batches and `impact.json` from that run. Scoring occurs after opening and cannot inform the observer.
