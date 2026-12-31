# Matched constant-inflow controls / 固定入流對照

This development study removes the runoff-ramp mismatch measured by the
[forcing audit](DEVELOPMENT-CHECKS.md#cross-solver-runoff-inputs--求解器輸入對照).
It compares synthetic one-reach fixtures with checked constant inputs. It does
not make the two engines' hydraulic or storage equations equivalent.

這是固定入流的數值對照，不是實地校準或新的故障定位成績。兩個模型的蓄水及水力假設仍然不同。

## Reproduce / 重現

From `hong-kong/v6`, using the bundled runtime and native DLLs:

```powershell
.\runtime\python\python.exe -I -B -X utf8 -u tools\constant_hydraulics.py --output .work/constant-controls
```

The output directory must be new and under `.work`. Use `--verbose` for complete
case output on the console. The JSON report, input decks, full SWMM reports and
CSV traces at every SWMM routing step are always saved. Source and DLL hashes
are recorded and checked unchanged at completion. No historical report is
rewritten. A successful tool exit means the study completed; individual SWMM
continuity checks can still fail, as shown below.

## Controlled inputs / 受控輸入

All fixtures use a 10 m circular conduit with diameter 0.3 m, roughness 0.013,
upstream invert 1 m and a free downstream boundary at 0.9 m. The native shaft
volume is 1.35 m³. The SWMM junction has a maximum depth of 1 m and minimum
surface area of 1.35 m². These settings do **not** imply identical effective
storage in the two engines.

The native fixture takes the floating-point constant limit of its ramp:
`exp(-2 / 0.001) == 0`. Each two-second native step therefore adds the same
declared volume. SWMM receives a constant time series. This small ramp time is
solely a numerical test fixture, not a recommended catchment parameter.

| Fixture / 情境 | Constant input (m³/s) | Restriction / 限制 |
| --- | --- | --- |
| Dry / 無入流 | 0 | Open |
| Mild open flow / 小流量 | 0.001 | Open |
| Surcharged control / 超額入流 | 0.2 | Open |
| Blocked control / 堵塞 | 0.001 | Native zero inlet capacity; SWMM flow limit 10⁻⁸ m³/s. |

The tiny positive SWMM limit follows the existing model's convention: zero is
not used to represent a closed conduit. The physical horizon is 1,980 seconds,
including the existing 180-second warm-up. Each SWMM case runs at fixed steps
0.5, 0.25 and 0.125 seconds. Its configured end is later than the common horizon
so the API can return that horizon normally before the run is closed.

The tool checks actual lateral input at every SWMM routing step, its volume in
every two-second interval and the final integral. The native ledger is checked
at every reported frame. Absolute numerical tolerances are 10⁻¹⁰ m³/s for rates
and 10⁻¹⁰ m³ for volumes. An input mismatch aborts the comparison and closes the
engine; it cannot be presented as a matched-input result.

API properties follow the [EPA SWMM 5.2.4 header](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.2.4/src/solver/include/swmm5.h).
The saved traces expose input, overflow, node depth/volume, outlet inflow and
link flow. Reported sampled spill can be reconstructed directly from those
traces with the stated right-endpoint rule and a compensated sum.

## Observed development results / 開發觀察

All four inputs matched in all three SWMM runs. Maximum observed lateral-rate
error was zero; maximum two-second input-volume error was
5.551115123125783 × 10⁻¹⁷ m³. The compensated final input integrals matched the
declared constants exactly in these runs. All reports had zero solver warnings.

| Fixture | Native spill (m³) | SWMM sampled spill at 0.5 s (m³) | SWMM continuity error at 0.5 s (%) |
| --- | --- | --- | --- |
| Dry | 0 | 0 | 9.999999974752427 × 10⁻⁷ |
| Mild open flow | 0 | 0 | 9.999999974752427 × 10⁻⁷ |
| Surcharged | 203.18249810355883 | 0.20752469686372532 | −0.07710240036249161 |
| Blocked | 0.6300000000000014 | 1.56798432 | **2.956533193588257 — failed** |

The blocked SWMM continuity check also failed at both finer steps, with errors
2.9437198638916016% and 2.9499399662017822%. The original strict
`abs(error) < 0.1%` criterion is unchanged. Zero warnings did not imply a passing
water budget. Dry-case relative-error output should not be read as a meaningful
accuracy estimate when there is no external input.

The surcharged fixture exposes a capacity-law difference even after matching
the forcing. The native model's nominal inlet bound is 0.09670075853355613 m³/s.
SWMM reports nominal full flow 0.09671924477655443 m³/s but settles at 0.2 m³/s
through the open conduit, with upstream depth about 0.6276 m. Its dynamic-wave
state can therefore transmit more than nominal full flow in this fixture; the
native inlet remains bounded. This observation is not a proof that either
model predicts real pipes correctly, nor an isolation of every storage effect.

## Interpretation and next avenue / 解讀及下一步

SWMM spill here is a right-endpoint sample integral, distinct from SWMM's own
internal continuity calculation. Even a continuity error below the threshold
can be material relative to a small spill total. No exact equivalence of spill,
depth, startup regularization or storage is claimed. The failed blocked run
cannot serve as a reference that meets the strict continuity criterion.

A useful next model study is pressure/head-dependent throughput, with explicit
storage assumptions and a reference that independently passes continuity.
Retain the fixed-capacity baseline and its historical results while testing
such a model. Do not fit a replacement merely to agree with the failed reference
or equate a passing numerical budget with field accuracy. No production
hydraulic law or parameter was changed for these controls.
