# BLACK BOX evidence for the upstream board model

Extract from [MTTWorldModel](https://github.com/RioluMeltan/MTTWorldModel/blob/d9659afaee15d0e849060ef838ef3cd125c4903d/docs/00-BRIEF.md). These figures describe the original board task, not the water networks.

## Evidence (filled ONLY from `docs/RESULTS.md`)
Source: `docs/RESULTS.md` — seed 0, N = 1000 worlds, budget B = 8; means with paired 95 % bootstrap
intervals (1 000 resamples).

| Claim | Metric | Value | Where |
|---|---|---|---|
| C1 | probes_to_identify, eig vs random | **3.74500** [3.68495, 3.80300] vs **8.03100** [7.91600, 8.13405]; solved@8 1.00000 vs 0.28300; top1_acc 1.00000 vs 0.54300 | RESULTS.md |
| C2 | cf_rmse_x and cf_rmse_speed, posterior (eig) vs map_only | cf_rmse_x **0.00000** vs **0.26295** [0.25170, 0.27489]; cf_rmse_speed 0.00000 vs 0.30440 [0.29297, 0.31542]; cf_coverage 1.00000 vs 0.64590 | RESULTS.md |
| C3 | identifiability_rate | **0.50200** [0.47100, 0.53300] — about half the worlds have an ambiguous twin; the advice splitting a class is verified in `tests/test_identify.py` (no RESULTS row yet) | RESULTS.md |
| C4 | detection latency; recovery probes | detected_rate **0.49500** · change_latency **1.27677** · recovery_probes **2.31412** · false_alarm_rate **0.00100** | RESULTS.md |

C4 denominator note: detection was observed in 495 of 1,000 changed episodes. The recovery mean uses the 347 episodes that recovered within budget, among the 495 detected. All 1,000 changes remain in the detection-rate denominator, including 65 whose noiseless response is identical on every allowed probe; the control false-alarm count was 1 of 1,000.
