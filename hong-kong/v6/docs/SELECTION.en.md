# How TIDE investigates a silent pipe

[繁體中文](SELECTION.md) · [Hong Kong guide](../README.en.md) · [Judge guide](CHALLENGE.en.md) · [Version 4 results](ADAPTIVE.md)

A station can go silent while several nearby gauges still react to the same fault. Hong Kong v5 asks which instruments could see that reaction, then decides whether to send a crew. **Graph scores order the visits. Every reported fault still needs an independent measurement on that link.**

![Standard inspection showing measurement quality and the local choice of strategy](model-selection-en.png)

## Reading the results

- **Fault recall** counts correctly identified links out of all actual faults. We count false positives separately.
- **Recovery at silent stations** uses only faults whose station did not reply to the initial scan. Each recovered link required a paid mobile inspection.
- **Set match** means every link ID agrees, with no extras or omissions. A blank answer matches a case with zero faults.
- **Strict success** also requires valid readings and a conclusive diagnosis before the reveal. An unobserved area prevents a network-wide all-clear, even on a set match.
- **Mean visits** counts every visit and repeat. Surveys, reverse measurements, pulses and hydraulic channels are billed separately from site visits. Costs and durations use simulated units.

## Results after freezing the models

**With strong noise, the new policy made fewer visits and completed more strict checks.** At 2× noise with all stations responding, mean visits fell from 27.22 to 14.47 for supply and from 67.82 to 14.91 for drains. Extra pulses still cost money in the simulation. Mean total cost changed by less than 0.03% for each network. Under partial coverage, field readings recovered some faults at silent stations. Automatic selection and a fixed ensemble had similar recall.

The [protocol and seeds](../reports/selection/protocol.json) were fixed before the new comparisons. Across four studies we generated **5,520 independent synthetic worlds**, 7,856 scenario conditions and 29,920 strategy runs. Some worlds appear under more than one noise setting or outage pattern. Paired uses the earlier paired instrument and direct checks. The four newer strategies share supplemental equipment, identical remote packets, prices, per-site visit limits and total action budgets. The noise draw is indexed by site and visit ordinal, so changing the route cannot redraw the noise for a particular visit.

### Every station responding

For each network, 512 independent cases were repeated under 1×, 1.5× and 2× noise. Inconclusive cases count as failures at every level. Each 95% Wilson interval describes Auto's strict success within a single setting. The three repeats share the same hidden worlds.

| Network and noise | Paired strict | Auto strict | 95% interval | False links | Visits | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supply 1× | 512 / 512 · 100.00% | **512 / 512 · 100.00%** | 99.26%–100.00% | 0 | 6.79 | 126,908.7 |
| Supply 1.5× | 510 / 512 · 99.61% | **510 / 512 · 99.61%** | 98.59%–99.89% | 0 | 11.06 | 225,961.6 |
| Supply 2× | 416 / 512 · 81.25% | **464 / 512 · 90.63%** | 87.79%–92.86% | 1 | 14.47 | 234,740.6 |
| Drains 1× | 511 / 512 · 99.80% | **511 / 512 · 99.80%** | 98.90%–99.97% | 0 | 6.87 | 283,260.8 |
| Drains 1.5× | 507 / 512 · 99.02% | **507 / 512 · 99.02%** | 97.73%–99.58% | 0 | 11.85 | 488,410.5 |
| Drains 2× | 89 / 512 · 17.38% | **412 / 512 · 80.47%** | 76.81%–83.67% | 0 | 14.91 | 521,859.4 |

At 2× noise, Auto converted 51 supply failures into passes and lost three passes. The corresponding drain counts were 327 and four. At the other two levels the paired decisions on strict success were identical.

We replayed all **156 failed Auto checks** across the three noise levels. In **154 checks the reported set was correct**, but at least one negative control still exceeded the exclusion threshold after its third visit. These count as failures. The remaining two runs had real location errors. Both can be replayed with the command below.

- Drainage, line 1,315, 1×. A control scored 3.058 against a limit of 3.0 after three visits. Five of nine blockages had been verified. The other four were candidates without a direct visit, so they stayed out of the answer.
- Supply, line 1,560, 2×. All 12 leaks were verified, but the observer also reported one healthy link as a small leak. The final verdict was conclusive and wrong.

[Reasons per failed case](../reports/selection/stops.json) · [Replay failures](../tools/audit_stops.py)

<details>
<summary>Strict success and mean visits by fault count and weak signal</summary>

| Network and faults | 1× strict | Visits | 1.5× strict | Visits | 2× strict | Visits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supply 0 | 64 / 64 | 2.05 | 64 / 64 | 2.67 | 55 / 64 | 4.11 |
| Supply 1 | 64 / 64 | 2.05 | 64 / 64 | 2.48 | 62 / 64 | 3.20 |
| Supply 2 | 64 / 64 | 3.11 | 64 / 64 | 4.77 | 64 / 64 | 6.08 |
| Supply 3 | 64 / 64 | 4.39 | 64 / 64 | 6.77 | 62 / 64 | 8.84 |
| Supply 4+ | 256 / 256 | 10.69 | 254 / 256 | 17.96 | 221 / 256 | 23.38 |
| Supply incl. 1–4% | 220 / 220 | 8.56 | 218 / 220 | 14.27 | 198 / 220 | 18.59 |
| Drains 0 | 64 / 64 | 2.03 | 64 / 64 | 2.98 | 51 / 64 | 4.27 |
| Drains 1 | 64 / 64 | 2.09 | 64 / 64 | 3.19 | 62 / 64 | 3.64 |
| Drains 2 | 64 / 64 | 3.16 | 64 / 64 | 5.28 | 59 / 64 | 6.38 |
| Drains 3 | 64 / 64 | 4.38 | 64 / 64 | 7.73 | 56 / 64 | 9.11 |
| Drains 4+ | 255 / 256 | 10.82 | 251 / 256 | 18.91 | 184 / 256 | 23.97 |
| Drains incl. 1–4% | 198 / 199 | 8.59 | 195 / 199 | 15.01 | 148 / 199 | 19.14 |

Each network contributes 64 cases each for zero, one, two and three faults, plus 256 cases with four, six, nine or twelve faults. The last row for each network is an overlapping subset with a weakest fault of 1–4%. In a nonempty case the first fault has a one-in-three chance of being assigned 1–4% severity, otherwise severities are drawn from 1–100%.

| Full coverage | Paired → Auto visits | Paired → Auto cost | Auto actions | Missed links | Set matches |
| --- | ---: | ---: | ---: | ---: | ---: |
| Supply 1× | 6.79 → 6.79 | 126,908.7 → 126,908.7 | 9.53 | 0 | 512 / 512 |
| Supply 1.5× | 11.06 → 11.06 | 225,961.6 → 225,961.6 | 14.06 | 0 | 512 / 512 |
| Supply 2× | 27.22 → 14.47 | 234,720.1 → 234,740.6 | 19.59 | 0 | 511 / 512 |
| Drains 1× | 6.87 → 6.87 | 283,260.8 → 283,260.8 | 9.86 | 4 | 511 / 512 |
| Drains 1.5× | 11.85 → 11.85 | 488,410.5 → 488,410.5 | 14.85 | 0 | 512 / 512 |
| Drains 2× | 67.82 → 14.91 | 521,971.4 → 521,859.4 | 20.54 | 0 | 512 / 512 |

[Noise study](../reports/selection/stress.json) · [Trial records](../reports/selection/stress.jsonl.gz)
</details>

### Partial station coverage

The main study uses 4,224 independent worlds. For each network, 192 distinct cases per level cover 0, 1, 5, 10, 20, 37, 50, 75, 90, 99 and 100% response. The nine intermediate levels below give **1,728 cases and 7,992 faults per network**, including 216 clean cases. Strict success is zero because every case has unobserved links. We report recoverable faults and false alarms separately. At 0%, none of the strategies measured or guessed a site across 384 cases.

![Point recall of the earlier and automatic strategies by response on the same synthetic supply and drainage cases](response-recall.svg)

| Method | Recall | Silent faults recovered | False links | Set matches | Visits | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supply Paired | 43.68% | 0 / 4,501 · 0.0% | 0 | 598 / 1,728 | 7.38 | 83,986.1 |
| Supply Adaptive | 57.11% | 1,073 / 4,501 · 23.8% | 0 | 742 / 1,728 | 8.57 | 113,043.5 |
| Supply GraphSAGE | 54.73% | 883 / 4,501 · 19.6% | 0 | 737 / 1,728 | 8.51 | 113,043.2 |
| Supply Hybrid | 61.56% | 1,429 / 4,501 · 31.7% | 0 | 861 / 1,728 | 8.61 | 113,043.6 |
| Supply **Auto** | 61.55% | 1,428 / 4,501 · 31.7% | 0 | 865 / 1,728 | 8.66 | 113,043.9 |
| Drains Paired | 43.29% | 0 / 4,532 · 0.0% | 1 | 580 / 1,728 | 13.09 | 184,587.7 |
| Drains Adaptive | 47.03% | 299 / 4,532 · 6.6% | 0 | 621 / 1,728 | 12.78 | 220,992.4 |
| Drains GraphSAGE | 46.52% | 258 / 4,532 · 5.7% | 0 | 618 / 1,728 | 13.08 | 220,993.8 |
| Drains Hybrid | 47.02% | 298 / 4,532 · 6.6% | 0 | 620 / 1,728 | 12.84 | 220,992.7 |
| Drains **Auto** | 47.06% | 301 / 4,532 · 6.6% | 0 | 620 / 1,728 | 12.93 | 220,993.1 |

- **Adaptive** ranks by hydraulic fit. **GraphSAGE** ranks the same physically screened pool by graph score. **Hybrid** uses the fixed three-model ensemble. **Auto** conditions the ranks and visit order on local evidence and strategy assignments. Direct confirmation uses the same rule throughout.
- Paired versus Auto reflects both the extra instrument and the new acquisition policy. Auto versus fixed Hybrid provides a closer comparison of the routing decision itself.

From Paired to Auto, recall rose by 17.87 percentage points for supply and 3.77 points for drains. Including the added channels, mean simulated cost increased by 34.6% and 19.7% respectively.

Against fixed Hybrid, Auto found one fewer supply fault out of 7,992 and three more drain faults out of the same total. Both recall difference intervals include zero. Auto matched the whole set in four additional supply cases and tied on drains. Mean visits rose by 0.055 for supply and 0.091 for drains. These tests show that a single interface can route checks according to local evidence. They do not establish a general advantage over fixed Hybrid at the same cost.

<details>
<summary>Paired differences and uncertainty</summary>

| Auto minus comparator | Recall, pp | Set match, pp | Visits |
| --- | ---: | ---: | ---: |
| Supply − Paired | +17.87 [+16.52, +19.26] | +15.45 [+13.89, +17.01] | +1.28 [+0.97, +1.59] |
| Supply − Adaptive | +4.44 [+3.84, +5.07] | +7.12 [+5.90, +8.28] | +0.09 [-0.15, +0.34] |
| Supply − GraphSAGE | +6.82 [+6.08, +7.56] | +7.41 [+6.25, +8.56] | +0.16 [-0.01, +0.33] |
| Supply − Hybrid | -0.01 [-0.18, +0.14] | +0.23 [+0.06, +0.46] | +0.05 [+0.02, +0.09] |
| Drains − Paired | +3.77 [+3.29, +4.24] | +2.31 [+1.68, +3.01] | -0.15 [-0.94, +0.64] |
| Drains − Adaptive | +0.03 [-0.04, +0.10] | -0.06 [-0.17, 0.00] | +0.16 [+0.06, +0.25] |
| Drains − GraphSAGE | +0.54 [+0.35, +0.73] | +0.12 [-0.06, +0.35] | -0.14 [-0.29, +0.01] |
| Drains − Hybrid | +0.04 [-0.01, +0.10] | 0.00 [0.00, 0.00] | +0.09 [-0.04, +0.22] |

Brackets give 95% percentile intervals from 4,000 paired bootstrap resamples of entire synthetic worlds within network, response level and fault count. Resampling keeps all strategies on the same world together. Recall and set-match differences are in percentage points. Negative visit differences mean Auto visited less. An interval crossing zero leaves the direction of the difference unresolved. Intervals are unadjusted for multiple comparisons.

[Statistics](../reports/selection/statistics.json) · [Analysis code](../tools/selection_stats.py)
</details>

<details>
<summary>Equal visit counts, search progress and estimation error</summary>

The first five columns count recovered silent faults by the indicated **additional mobile visit**, including repeats. The last column stops each of the four traces at the smallest number of **all direct visits** used on that case. It counts correct mobile confirmations first made within that prefix and retained in the final answer. Remote channel and visit costs are equal in that column. The comparison is retrospective. A different budget known in advance might induce different actions.

| Method | First 1 | First 3 | First 6 | First 12 | First 24 | Equal visit count |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supply Adaptive | 292 | 547 | 729 | 915 | 1,073 | 908 |
| Supply GraphSAGE | 204 | 391 | 570 | 741 | 883 | 575 |
| Supply Hybrid | 397 | 786 | 1,052 | 1,280 | 1,429 | 1,068 |
| Supply **Auto** | 394 | 790 | 1,044 | 1,275 | 1,428 | 1,066 |
| Drains Adaptive | 149 | 234 | 279 | 292 | 299 | 294 |
| Drains GraphSAGE | 120 | 193 | 228 | 246 | 258 | 251 |
| Drains Hybrid | 159 | 245 | 276 | 294 | 298 | 294 |
| Drains **Auto** | 158 | 249 | 281 | 296 | 301 | 294 |

| Partial coverage | Had a reassignment | Used mobile search | Mean extra visits | Severity MAE | Position MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Supply | 1,340 / 1,728 | 572 / 1,728 | 2.89 | 0.40 pp | 3.11 m |
| Drains | 1,500 / 1,728 | 942 / 1,728 | 6.99 | 0.34 pp | 3.17 m |

The two mean absolute errors use matched links only and are weighted by the number of hits. Distance compares the judge's actual point to the original AI estimate. Over main-study cases with responses, mean absolute noise multiplier errors were 0.020× for supply and 0.015× for drainage.

| Partial coverage | Faults | Hits | Recall | Set matches | False links | Mean visits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supply 0 | 0 | 0 | — | 216 / 216 | 0 | 2.85 |
| Supply 1 | 216 | 130 | 60.19% | 130 / 216 | 0 | 3.22 |
| Supply 2 | 432 | 276 | 63.89% | 119 / 216 | 0 | 4.89 |
| Supply 3 | 648 | 397 | 61.27% | 98 / 216 | 0 | 5.98 |
| Supply 4+ | 6,696 | 4,116 | 61.47% | 302 / 864 | 0 | 13.09 |
| Supply incl. 1–4% | 4,227 | 2,493 | 58.98% | 264 / 708 | 0 | 9.91 |
| Drains 0 | 0 | 0 | — | 216 / 216 | 0 | 9.68 |
| Drains 1 | 216 | 96 | 44.44% | 96 / 216 | 0 | 9.94 |
| Drains 2 | 432 | 190 | 43.98% | 66 / 216 | 0 | 10.12 |
| Drains 3 | 648 | 320 | 49.38% | 69 / 216 | 0 | 11.59 |
| Drains 4+ | 6,696 | 3,155 | 47.12% | 173 / 864 | 0 | 15.54 |
| Drains incl. 1–4% | 3,870 | 1,798 | 46.46% | 151 / 644 | 0 | 14.20 |

[CSV with denominators, counts and costs](../reports/selection/coverage.csv) · [Chart and table code](../tools/selection_table.py) · [Main study](../reports/selection/network.json) · [Trial records](../reports/selection/network.jsonl.gz)
</details>

### Same 50% response, different locations

Each network uses 128 new cases, each repeated with scattered and clustered outages. The number of responding stations stays fixed. A random direction and a perturbed projection of station locations generate the clustered pattern. Results below are for Auto.

| Network and outage pattern | Recall | Silent faults recovered | False links | Visits |
| --- | ---: | ---: | ---: | ---: |
| Supply scattered | 573 / 592 · 96.79% | 286 / 305 · 93.8% | 0 | 10.95 |
| Supply clustered | 333 / 592 · 56.25% | 8 / 267 · 3.0% | 0 | 6.80 |
| Drains scattered | 375 / 592 · 63.34% | 75 / 292 · 25.7% | 0 | 26.70 |
| Drains clustered | 302 / 592 · 51.01% | 6 / 296 · 2.0% | 0 | 7.58 |

With scattered outages, responding links and their immediate neighbours covered **86.3%** of supply links and **79.7%** of drains on average. With clustered outages, reach fell to **50.6%** and **50.9%** respectively. The judge’s percentage describes station availability. It cannot tell the observer how many neighbouring links still carry a useful signal.

<details>
<summary>Which faults can a mobile team still find?</summary>

This **post hoc** breakdown uses the nine partial levels of the main study. Cells show faults confirmed by Auto / true faults. A neighbour is a directly connected link in the public graph. Each fault is counted once using the first response mask and its own severity. The earlier case breakdown classified whole cases by their weakest fault.

| Link at first survey | 1–4% | 5–9% | 10–100% | All severities |
| --- | ---: | ---: | ---: | ---: |
| Supply · Responding | 361 / 361 | 148 / 148 | 2,982 / 2,982 | 3,491 / 3,491 |
| Supply · Silent, responding neighbour | 27 / 80 | 27 / 33 | 594 / 610 | 648 / 723 |
| Supply · Silent, no responding neighbour | 17 / 372 | 16 / 187 | 747 / 3,219 | 780 / 3,778 |
| Drainage · Responding | 320 / 320 | 155 / 155 | 2,985 / 2,985 | 3,460 / 3,460 |
| Drainage · Silent, responding neighbour | 0 / 71 | 1 / 32 | 206 / 504 | 207 / 607 |
| Drainage · Silent, no responding neighbour | 0 / 362 | 0 / 192 | 94 / 3,371 | 94 / 3,925 |

Both networks recovered every weak fault at a responding station in this study. At silent stations, the same policy recovered 44 of 452 leaks and 0 of 433 blockages at 1–4% severity. None of the missed faults received a direct visit. A responding neighbour alone cannot guarantee a measurable change.

[Breakdown](../reports/selection/neighbours.json) · [Independent coverage calculation](../tools/offline_audit.py)
</details>

<details>
<summary>How much signal does a weak blockage leave elsewhere?</summary>

We simulated one blockage at a time at four severities on each of the 135,248 drain links. Both links sharing its silent station were excluded. For this reference calculation only, every other link could respond with zero lag, grade 100 and 1× noise. The scored study retained its original channel cap, outage pattern and measurement noise.

For each link we normalised the depth and flow changes at three times by their baseline noise scales, whitened them with the no-fault covariance and took the Euclidean norm across all channels. The model includes shared errors, drift and independent errors before quantisation. If the location and severity were already known, a value of one would mean a change of one noise standard deviation along the expected signal direction.

| Blockage | Median | 90th percentile | Under one noise SD |
| --- | ---: | ---: | ---: |
| 1% | 0.073 | 0.393 | 134,988 · 99.81% |
| 4% | 0.295 | 1.609 | 101,870 · 75.32% |
| 10% | 0.768 | 4.225 | 71,417 · 52.80% |
| 50% | 5.321 | 31.798 | 40,242 · 29.75% |

Even under these favourable assumptions, 99.81% of 1% blockages give a signal below one noise standard deviation. This illustrates a detection difficulty. It cannot be converted into a localisation accuracy or a bound on every possible method. The analysis used only the public operator, independently of trial answers and acquisition decisions.

[Signal summary](../reports/selection/sensitivity.json) · [Values by link](../reports/selection/sensitivity.npz) · [Computation](../tools/sensitivity.py). A full rebuild needs NumPy and SciPy. We cross-checked 52 responses with the original forward model. The supplied `verify.py` checks the totals and eight direct responses with NumPy.
</details>

[Spatial comparison](../reports/selection/layout.json) · [Trial records](../reports/selection/layout.jsonl.gz)

### 96 simultaneous faults

Eight new worlds per network are repeated under three conditions. This small sample tests the action cap. A correct set of links still fails strict diagnosis if required control visits remain outstanding when the 204 actions run out.

| Network, response and noise | Paired strict | Auto strict | Auto set match | Hits | False links | Visits | Budget used up |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Supply 100% 1× | 8 / 8 | 8 / 8 | 8 / 8 | 768 / 768 | 0 | 132.8 | 0 / 8 |
| Supply 100% 2× | 0 / 8 | 0 / 8 | 7 / 8 | 767 / 768 | 0 | 198.9 | 8 / 8 |
| Supply 37% 1.5× | 0 / 8 | 0 / 8 | 0 / 8 | 352 / 768 | 0 | 100.8 | 0 / 8 |
| Drains 100% 1× | 8 / 8 | 8 / 8 | 8 / 8 | 768 / 768 | 0 | 133.8 | 0 / 8 |
| Drains 100% 2× | 0 / 8 | 0 / 8 | 8 / 8 | 768 / 768 | 0 | 198.4 | 8 / 8 |
| Drains 37% 1.5× | 0 / 8 | 0 / 8 | 0 / 8 | 330 / 768 | 0 | 96.8 | 0 / 8 |

[Capacity study](../reports/selection/capacity.json) · [Trial records](../reports/selection/capacity.jsonl.gz)

## What happens after Standard inspection

1. The [observer](../app/selection.py) reads station IDs and returned samples. The lower 15.87th percentile of the water-column samples estimates the noise scale. The estimate may differ from the judge's setting. Local estimates shrink towards the territory-wide estimate when observations are scarce.
2. **Group by connectivity.** There are 3,271 supply groups and 20,527 drainage groups of up to 48 links each. Evidence can cross group and district boundaries. The response fraction counts stations. Reach counts links with a reply and their immediate neighbours. A nearby sensor may still be insensitive to a particular fault.
3. **Acquire additional measurements.** Missing stations or estimated noise of at least 1.8× can trigger a hydraulic sweep on responding links. When every station replies but noise is high, the sweep samples strong signals and a small control set. Under an estimated 2× noise regime, the controller can also request two extra independent batches of up to 64 pulse measurements each. Every batch is billed.
4. **Choose a local strategy.** Effective coverage combines the fraction of directly measured links (76% weight) and reach (24%). Adaptive handles well-covered groups. Uneven support favours a blend of physical and graph evidence. Below 41% effective coverage the policy favours GraphSAGE, with active search under very sparse or poor conditions. Instrument types, lag, distinct epochs and local variation all affect the choice. Unsupported groups remain unknown.
5. **Verify and revise.** Mandatory checks and controls come first. Under elevated noise, if outstanding checks fill at least 78% of the remaining budget, suspected faults are checked ahead of controls. Pending controls still block a conclusive diagnosis. The learned policy prioritises additional visits to links without a reply. The scheduler also considers information value and crew positions. An ambiguous reading calls for a repeat. After a confirmation the observer predicts the contribution of the newly measured fault and searches for signals it cannot explain. Up to six residual evaluations include the initial pass. The new local assignment leaves other groups intact.
6. **Lock, predict and check.** The observer exits after locking its answer and evidence. The judge can retain a signed receipt and inspect a 30-minute scenario before revealing the truth. After reveal, compare the diagnosis and simulate interventions. Flood extent, pressure and intervention effects require their own validation.

### Reading one decision log

This excerpt from a synthetic drainage challenge omits the room identifier. Steps 4 and 5 both refer to hydraulic group 7,779. The strategy changes from GraphSAGE to Hybrid. Across the run, 14 reassignments took place. The crew also made 14 extra visits that confirmed no additional faults. Those visits were still charged. Reassignments and visits are independent counts that happen to agree here.

![Decision log showing local assignments, effective epochs and changes during a challenge](model-report.png)

### The physical signals

The [instrument](../app/model_instrument.py) returns differential pressure or depth and flow under controlled conditions. Delays of zero to two intervals can duplicate frames in a three-epoch packet. Duplicate frames contribute once. Instrument quality, shared offsets, time-correlated errors, gain uncertainty and rounding all affect the readings. The panel's temporal-change indicator can also reflect genuine flow dynamics. It cannot identify instrument drift in isolation.

For water supply, a sparse solve uses conductances and boundaries on the proxy network to look for non-negative withdrawals that jointly explain pressure and flow. For drains, a linearised storage response to a controlled pulse is sampled at 60, 180 and 360 seconds. The scheduler fits three local restriction strengths and combines weak signals from multiple neighbours using a [public response map](../tools/build_transfer.py). This map simulates a hypothetical 73% restriction on each link in turn. It retains 1,901,260 cross-link responses and contains no judge data. Responses below 0.12 nominal noise units are truncated. The [numerical check](../reports/selection/transfer.json) measures the approximation error of the compact map.

These pressure and storage operators drive synthetic measurements. The 30-minute forecasts use separate hydraulic models. A solver-only instrument uses the dedicated physical search path and cannot generate paired-column pulses.

### Keeping ranking separate from evidence

The [controller](../app/autonomous.py) confines graph, inverse, fusion and strategy scores to scheduling. A mobile test starts a separate 101-state ExactBelief with an initial probability of 0.999 for normal operation. Confirmation requires a consistent residual, posterior fault probability of at least 0.999 and a direct test statistic of at least 4.75. Learned ranks never enter this prior or count as another reading. A conclusive paired diagnosis still needs joint confidence of at least 95%, a missed-fault bound of at most 0.5%, the required controls and consistency checks.

There are at most 204 actions, three visits per site and 24 supplemental mobile visits including repeats. A hydraulic sweep can request up to 16,384 responding channels. Each channel costs 3.6 units and each visit costs 4.6. One remote batch counts as one action but is billed per channel. Fewer visits can still mean a higher total cost.

## Training and independent checks

The two graph models and two ranking ensembles were trained on an **NVIDIA GeForce RTX 5050 Laptop GPU** using PyTorch 2.11.0 and CUDA 12.8. The CPU then fitted the acquisition policies. Separate seeds were used at each stage. Deployment uses NumPy weights. Neither inference nor replay requires a GPU. The largest absolute difference in the recorded CUDA versus portable output checks was below 0.000005.

| Training measure | Supply | Drainage |
| --- | ---: | ---: |
| Positive training labels for the graph | 25,680 | 24,128 |
| Silent faults in the 96 graph validation scenarios | 6,432 | 6,512 |
| Top 24 recall, previous → fine-tuned graph | 10.11% → **13.29%** | 9.97% → **13.39%** |
| Selected graph epoch out of 36 | 25 | 18 |
| Proposals for training the ranker | 874,075 | 123,865 |
| Faults in the ranker validation pool / all faults | 2,344 / 2,976 | 633 / 3,188 |
| Top six hits, hydraulic / graph / ensemble | 985 / 874 / **1,383** | 487 / 474 / **546** |
| Ensemble average precision on proposals | 0.746 | 0.769 |
| Calibrated mean initial proposal cap per case | 8 | 11 |

1. **GraphSAGE fine-tuning.** Each network used 384 training and 96 validation scenarios. Each contained 16, 32, 64 or 96 faults at silent locations, with at least one at 1–4% severity. Each graph has 8,089 parameters, 44 features and three message-passing layers. Epoch selection used validation rank discount and recall in the top 24 and 96. [Supply](../reports/selection/supply-training.json) · [Drainage](../reports/selection/drain-training.json)
2. **Ensemble ranking.** Each network used a further 3,200 training and 640 validation scenarios, with 0–24 and 0–12 hidden faults respectively. Three independently seeded 20 → 40 → 20 → 1 networks ran for 40 epochs each. Combining the best checkpoints gives 5,043 parameters. Top six hits and average precision evaluate only available proposals. In drainage, 2,555 validation faults never entered the candidate pool and were beyond the reach of any subsequent sorting. [Supply](../reports/selection/supply-priority.json) · [Drainage](../reports/selection/drain-priority.json)
3. **Acquisition policy.** Another 1,536 scenarios per network used a hypergeometric draw for the silent subset of 0–17 territory-wide faults. The first 1,024 fitted 57 regularised coefficients and the thresholds. The last 512 checked the policy. The smallest integer mean budget retaining at least 97% of the true positives in fixed Hybrid's top 24 determined a common proposal allowance for the four newer strategies. Their cutoffs were fitted separately. Actual visits also depend on the score, remaining budget, repeats and dispatch. The 97% figure measures retention during calibration and cannot establish territory-wide accuracy. [Supply](../reports/selection/supply-policy.json) · [Drainage](../reports/selection/drain-policy.json)

### A second training run

A new workspace on the same machine regenerated the examples, fine-tuned the earlier graphs and fitted the rankers and policies again. The first run used five supply workers and seven drainage workers for ranking examples. The second used four for both. All six weight files matched by SHA-256. After excluding elapsed time and worker counts, both runs also matched on learning histories, validation scores and calibration. This demonstrates reproducibility in this environment. Performance on a different network remains untested. [Second run](../reports/selection/retraining/) · [Comparison tool](../tools/compare_fit.py)

### What the checks establish

- The [judge implementation](../ui/modelInstrument.js) and [Python instrument](../app/model_instrument.py) agreed on 28 batches with 4,340,688 integer fields, including four historical weather inputs. These fields include IDs and timing metadata. See the [packet comparison](../reports/selection/field-parity.json).
- Separate [Windows AppContainer tests](../reports/selection/challenge.json) cover 16 scenarios per network with replay. Replay matched all 10,819,273 readings. Checks include zero added capabilities, a single process, denial of external file access, writes and network requests, and removal of the temporary profile. The verifier rejected all 27 deliberate changes on each of two synthetic browser exports. The [summary](../reports/selection/openings.json) omits the judge's private receipts.
- **Continuity with version 4.** The sparse study still checks all six of its original parameter files. The [previous explanation source](../reports/adaptive/v4/blind_limits.py.txt) is retained for fingerprint verification. Replaying all [144 paired noise cases](../reports/adaptive/noise.json) with the current explanation code and the earlier policy matched every recorded field. [Compatibility evidence](../reports/selection/noise-parity.json) · [Replay code](../tools/noise_replay.py)
- **Replay and diagnosis are separate outcomes.** Standard instruments located all three faults in each ordinary fixture with four visits for supply and five for drainage. The separate solver-only fixtures, using sparse hydraulic signals alone, recovered 2 of 3 supply faults and 0 of 3 drainage faults. Neither passed strict diagnosis. Two connectivity and replay fixtures cannot estimate average field accuracy.
- The inference process receives no judge settings, incident list, fault count or seed. Actual readings can reveal information about the environment. The large numerical study passes integer packets in one harness. Separate isolation tests exercise the operating-system boundary. These checks cannot rule out a compromised host or judging device. Use a separate trusted judge workstation for a formal demonstration.
- All incidents are synthetic on a fixed Hong Kong topology. Supply routes are proxies. A contiguous outage, very weak signal, disconnected branch or insensitive instrument can leave a fault undetectable. A location match says little about real flood depth. See the [historical SWMM comparison](VALIDATION.md) and [data sources](SOURCES.md).

## Check the release on your machine

Extract the Hong Kong release in full. Open PowerShell in the folder that contains `START.bat`. The first command checks the files, reconstructs the design and the silent links, then recalculates grades and prices. [Sample replay](../tools/replay_selection.py) runs the model again on two predetermined cases per network. Choose individual trials by suite and one-based line in the compressed JSONL ledger.

```powershell
$py = ".\runtime\python\python.exe"
& $py -I -B -X utf8 .\tools\verify.py
& $py -I -B -X utf8 .\tools\replay_selection.py
& $py -I -B -X utf8 .\tools\replay_selection.py --suite stress --line 1315 --line 1560
```

Replay compares survey digests, action sequences, regional assignments, cost and grade. A difference identifies the trial. Use the supplied runtime. Small floating-point differences between CPU and numerical library builds may affect rankings.

### Repeat the paired studies

Use the four [registered seeds](../reports/selection/protocol.json) with the [experiment driver](../tools/selection_bench.py). This runs nearly 30,000 strategy evaluations. Worker counts can range from 1 to 8.

```powershell
$py = ".\runtime\python\python.exe"
& $py -I -B -X utf8 .\tools\selection_bench.py --suite network --seed 2812594469 --repeat 24 --workers 7 --label checknetwork
& $py -I -B -X utf8 .\tools\selection_bench.py --suite stress --seed 3966681285 --repeat 64 --workers 7 --label checkstress
& $py -I -B -X utf8 .\tools\selection_bench.py --suite layout --seed 4166963437 --repeat 16 --workers 7 --label checklayout
& $py -I -B -X utf8 .\tools\selection_bench.py --suite capacity --seed 3753473164 --repeat 8 --workers 7 --label checkcapacity
```

Look under `.work/model-study/check…`. The `sha256` in each `benchmark.json` covers the uncompressed per-trial records. Compare it with the corresponding published JSON. It excludes worker count and elapsed wall time. Reusing a label overwrites that local rerun. See the [paired analysis](../tools/selection_stats.py) for interval calculations.

### Reproduce fine-tuning and calibration

Use a separate Windows x64 CPython 3.14 environment with CUDA-enabled PyTorch. Set `$cuda` to its interpreter. The first training command checks data generation and the GPU path for both graphs. The second runs all training and calibration stages.

```powershell
$py = ".\runtime\python\python.exe"
$cuda = "C:\path\to\python.exe"
& $py -I -B -X utf8 .\tools\retrain.py --cuda-python $cuda --smoke
& $py -I -B -X utf8 .\tools\retrain.py --cuda-python $cuda --workers 5
```

[The training driver](../tools/retrain.py) creates a fresh copy under `.work/fit-…` per run. Its `data/adaptive` folder holds new weights and `reports/selection` holds training histories. The driver leaves the installed models in place and excludes private challenges. GPU hardware, driver and library changes can affect numerical reproducibility.

The public drainage response bank ships with the application. To rebuild it independently, run [build_transfer.py](../tools/build_transfer.py) with NumPy 2.4.6 and SciPy 1.18.0 in a development copy. The default writes to `.work`. Use `--install` only to replace the bank and its check report in that copy.

To compare a new fit with the release, run `& $py -I -B -X utf8 .\tools\compare_fit.py --run ".\.work\fit-…"` with the actual workspace printed by the training command. Omitting `--run` and its path checks the included repeat reports.
