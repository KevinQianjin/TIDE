# BLACK BOX evaluation

seed=0  N=1000  B=8  bbx=0.0.1  worlds=1320

Family configuration `FamilyConfig(board=Board(width=12.0, height=8.0, cols=4, rows=3, margin=0.0), n_pegs=1, n_walls=1, n_friction=1, peg_radius=0.45, wall_half=0.9, friction_mu=0.35)`

Means over worlds with paired 95% bootstrap intervals (1,000 resamples). ECE uses all worlds and is recomputed per resample.

| baseline | probes_to_identify | solved@B | top1_acc | cf_rmse_x | cf_rmse_speed | cf_coverage | ece |
|---|---|---|---|---|---|---|---|
| random | 8.03100 [7.91600, 8.13405] | 0.28300 [0.25900, 0.31000] | 0.54300 [0.51300, 0.57002] | 0.05087 [0.04588, 0.05634] | 0.05685 [0.05171, 0.06272] | 0.98703 [0.98433, 0.98935] | 0.21687 [0.19337, 0.24629] |
| fixed | 8.82200 [8.76400, 8.87500] | 0.06000 [0.04600, 0.07500] | 0.26400 [0.23600, 0.29102] | 0.16204 [0.15470, 0.16893] | 0.19751 [0.19047, 0.20411] | 0.96218 [0.95776, 0.96635] | 0.14279 [0.11996, 0.16781] |
| map_only | 8.46400 [8.33580, 8.57600] | 0.06700 [0.05300, 0.08302] | 0.06700 [0.05300, 0.08302] | 0.26295 [0.25170, 0.27489] | 0.30440 [0.29297, 0.31542] | 0.64590 [0.63193, 0.65975] | 0.93300 [0.91697, 0.94700] |
| disagreement | 5.37600 [5.29898, 5.44703] | 0.97100 [0.96100, 0.98100] | 0.98000 [0.97200, 0.98800] | 0.00000 [0.00000, 0.00000] | 0.00432 [0.00272, 0.00592] | 0.99953 [0.99900, 0.99995] | 0.39260 [0.36845, 0.41639] |
| eig | 3.74500 [3.68495, 3.80300] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.39605 [0.37214, 0.42021] |
| eig_per_cost | 3.74500 [3.68495, 3.80300] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.39605 [0.37214, 0.42021] |
| smc | 3.74500 [3.68400, 3.80700] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.38805 [0.36432, 0.41166] |
| random_map_forecast | 8.03100 [7.91600, 8.13405] | 0.28300 [0.25900, 0.31000] | 0.54300 [0.51300, 0.57002] | 0.05024 [0.04324, 0.05797] | 0.05750 [0.04988, 0.06658] | 0.94323 [0.93523, 0.94977] | 0.21687 [0.19337, 0.24629] |
| eig_map_forecast | 3.74500 [3.68495, 3.80300] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.39605 [0.37214, 0.42021] |

identifiability_rate = 0.50200 [0.47100, 0.53300]

MAP-only uses EIG and collapses to its MAP after each observation. Fixed cycles through the public probe order. SMC uses the full candidate-family particle count with zero jitter here; this row is not a particle-scaling test.

Each world uses 20 shared unseen probes, repeating shuffled cycles when necessary. RMSE is normalized by board width or launch speed. Coverage averages the marginal 90% intervals across all three noiseless channels.

## change

Change at step 4; control is the same episode without a change event.

| change scenario | detected_rate | change_latency | recovery_probes | false_alarm_rate |
|---|---|---|---|---|
| change vs control | 0.49500 | 1.27677 | 2.31412 | 0.00100 |

counts: detected 495/1000 · change_latency over 495 detected · recovery_probes mean over 347 recovered (of 495 detected, within budget) · false alarms 1/1000 control episodes

## surrogate

MLP trained on 50000 simulator pairs; held-out 100 worlds; required channel RMSE <= 2x sensor sigma (0.1, 0.1, 0.06).
Surrogate values below come from saved model metadata, not a fresh benchmark in this evaluation. Training pairs were sampled with replacement; the saved speed ratio depends on the machine that produced the weights.

| surrogate metric | speedup | heldout_rmse_x | heldout_rmse_speed | heldout_rmse_time | accuracy_ok | verdict |
|---|---|---|---|---|---|---|
| surrogate | 7.0970x | 0.97134 | 0.34979 | 0.68097 | False | losing |

## cost / value of information

Selector `eig_per_cost` uses uniform probe cost 1.0 because the frozen contract has no
probe-cost field (heterogeneous costs are parked as R-42); the anchor arithmetic is
`net VOI = E[decision improvement] - acquisition cost`. The decision action is the
launch with highest posterior-expected exit speed (timeout utility 0). A stop is
certified only when every observationally distinct finite-prior class favors
that action; any allowed probe observation can then only reweight those classes.
Unresolved episodes count as B+1; a prior stop counts as 0. The reported
`probes_to_decision` uses this rule, not the earlier MAP-confidence proxy.

| cost metric | value |
|---|---|
| probes_to_decision | 9.00000 |

## amortised posterior

Fixed-probe histories, 100 held-out worlds; 10000 training episodes.
The scores below are saved model metadata, not a fresh score on this evaluation sample.

| posterior | top1_acc | ece |
|---|---|---|
| ExactBelief | 0.16000 | 0.08409 |
| Amortised | 0.00000 | 0.07084 |

Amortised posterior verdict: losing.

## Forecast ablations

Rows ending in `_map_forecast` use only the most likely world for unseen probe predictions. Each shares its parent row’s observations, posterior and held-out probes, so identification and calibration scores stay the same. The `map_only` baseline collapses the belief after every observation.

## Resistors

seed=0  N=1000 episodes  B=8  bbx=0.0.1  networks=12  terminal classes=9

Six terminals, chain, ring, star and equivalent mesh. Edge resistances are 0.2, 0.35 and 0.5 kΩ, multiplied by six for the mesh. Seeded permutations repeat with independent episode noise. Paired 95% bootstrap intervals resample episodes, not distinct topologies (1,000 resamples).

Drive from nodes 0–2 to nodes 3–5 at 2, 3 or 4 mA. Observe nodes 0–2 relative to the return. Held-out errors use node 0 voltage divided by 12 V and node 1 voltage divided by drive current (kΩ). Coverage uses all three channels.

| resistor baseline | probes_to_identify | solved@B | top1_acc | cf_rmse_V0_full_scale | cf_rmse_V1_per_mA_kΩ | cf_coverage | ece |
|---|---|---|---|---|---|---|---|
| resistors/random | 1.00300 [1.00000, 1.00700] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.25050 [0.23500, 0.26550] |
| resistors/fixed | 1.01900 [1.01100, 1.02800] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.25050 [0.23500, 0.26550] |
| resistors/map_only | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] |
| resistors/disagreement | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.25050 [0.23500, 0.26550] |
| resistors/eig | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.25050 [0.23500, 0.26550] |
| resistors/eig_per_cost | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.25050 [0.23500, 0.26550] |
| resistors/smc | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.25050 [0.23500, 0.26550] |
| resistors/random_map_forecast | 1.00300 [1.00000, 1.00700] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.25050 [0.23500, 0.26550] |
| resistors/eig_map_forecast | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 1.00000 [1.00000, 1.00000] | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] | 1.00000 [1.00000, 1.00000] | 0.25050 [0.23500, 0.26550] |

resistors/identifiability_rate = 0.50100 [0.47000, 0.53100]

## optimal-policy oracle

Offline, uniform prior over a seeded sample of the public board family. The search enumerates adaptive probe trees over all 27 public probes; observations are noiseless and grouped at atol=1e-6. Success means identifying the full-probe equivalence class. An unresolved leaf scores B+1 probes. Greedy EIG is exact entropy of noiseless outcomes, not the deployed Gaussian-noise selector.

| seed | N | B | greedy EIG mean probes | optimal mean probes | gap % |
|---|---|---|---|---|---|
| 0 | 60 | 3 | 2.366667 | 2.216667 | 6.7669 |
| 1 | 60 | 3 | 2.200000 | 2.183333 | 0.7634 |
<!-- sha256: df31b55420f004a9ee5f24063083bad58a32bf908870f9fe481afbed8cd599db -->
