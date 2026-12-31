# TIDE contribution progress

Work requested in order: (1) reliability and correctness, (2) the 3D judge experience,
and (3) physics validation and evidence. This record distinguishes development
checks from the author's frozen release results. It does not change those results.

## 1. Reliability and correctness — verified

- Cloned upstream `ec4ce5a` into a separate TIDE checkout; the team repository is untouched.
- Restored the official Hong Kong v6 assets with the project's checksum verifier.
- Original baseline: 81 tests passed in 184.692 seconds using the bundled runtime.
- Reproduced two cleanup regressions: one failing close skipped later workers;
  one failing session close skipped other removed sessions.
- Added cleanup that attempts all resources and preserves every failure in an
  exception group; the forecast reference is discarded even when cleanup fails.
- The two regression tests pass; the full updated suite passed 83 tests in
  176.087 seconds using the bundled runtime.
- Added the missing UI and browser-tool dependency lockfiles. Clean `npm ci`
  installs passed in both directories without changing direct dependency versions.
- `node bundle-blind.cjs --preview` built the existing UI successfully into the
  ignored preview directory, preserving the distributed web artifacts.

The full suite includes real session/API lifecycle checks. Cleanup errors remain
observable and all pending resources are attempted. This stage is ready for review.

## 2. 3D judge experience — verified

- Ran the existing real two-profile drainage browser flow: three placed faults,
  automatic inspection, forecast and reveal; exact diagnosis and verification
  passed with no browser errors. This is one engineering case, not a benchmark.
- Added shared English/Traditional Chinese map help to the display and judge
  toolbars. It explains navigation, zoom, tilt and precise 2D selection without
  relying on a hover tooltip. The native modal supports keyboard opening,
  Escape, a localized close button and focus restoration.
- Preview build passed. `tools/map_help.cjs` passed all 12 combinations of both
  languages, both roles and widths 1280, 390 and 320. Screenshots and machine
  results are in the ignored `.work` directory. An initial harness failure on
  blank-page localStorage access was corrected before the successful rerun.
- `node tools/scene_check.cjs` passed all eight public scene views, including
  2D, restored 3D, dark mode and district/territory views. Both networks' station
  anchoring checks passed; the scene downloaded once. Release reference reports
  and distributed web bundles were preserved.
- Repeated the complete drainage browser flow against the modified preview:
  all three faults matched, forecast ready, verified exact reveal, no errors.

## 3. Physics validation and evidence — verified

- Added `tests/test_routing_analytical.py`: five tests call the native solver
  through the production bridge, comparing rainfall units and runoff volume to
  a closed-form geometric sum, fast terminal discharge, fully blocked shaft
  storage and spill, delayed reopening, downstream storage after inlet closure,
  and dry/loss-threshold cases.
- All five tests passed in 0.276 seconds. The first development run exposed an
  incorrect instantaneous-release expectation in the slow-reach test. Corrected
  it to the model's geometric reservoir decay; no production solver was changed.
- Full final suite: **88 tests passed in 209.732 seconds** with the bundled
  runtime and BLAS/OpenMP thread counts set to one.
- Added bilingual development-check documentation and linked it from the
  reproduction guide. Analytical tolerances are explicit. These numerical
  checks do not establish independent hydraulic or real-world depth accuracy.
- The published SWMM continuity failure remains unresolved and disclosed.
  No release scores, reference reports, protocols or manifests were edited.

## Delivery

The signed-in account has read access but no push permission to the upstream
repository. Contributions are committed on local `main`. Created the contribution
fork `MagosAlcheDigitali/TIDE` for delivery. Human maintainer acceptance and a new
packaged release are separate from local verification. The map changes are source
changes; the existing downloaded release retains its original UI bundles.

Delivered in [upstream PR #2](https://github.com/KevinQianjin/TIDE/pull/2).
GitHub reports the PR open and mergeable, with no status checks listed; its
merge state is blocked pending upstream requirements. No upstream merge or
release was performed. The local checkout is clean after the delivery commit.

## Follow-up development work

- Added a Windows entry point for release-asset restoration, clean dependency
  installs, preview build, full Python tests and optional browser checks. It owns
  and cleans up its test server, rejects occupied ports and preserves logs.
- Prepared a pinned-action Windows workflow template in `hong-kong/tools/ci`.
  It is inactive: the contribution token has `repo`, `read:org` and `gist`, but
  lacks `workflow` scope. Maintainer installation is required. Hosted-runner
  AppContainer support has not been verified or bypassed.
- Reproduced frozen SWMM case `SWD1032220` with two reaches at routing steps
  0.5, 0.25 and 0.125 seconds. All failed the unchanged 0.1% continuity criterion.
  A separately labelled all-clear obstruction control also failed at every step.
  Every run had zero warnings. Input decks, complete reports and hashes are in
  `.work/swmm-case-7-control`. No root cause or solver fix is claimed.
- Added a reproducer that refuses existing output directories and writes only
  under `.work`. Frozen reference evidence was checked unchanged afterward.
- Built a clearly labelled development ZIP from source commit `18d5864` and the
  checksum-verified official base, with fresh UI bundles. It contains 1,084 files,
  totals 512,645,859 bytes and has SHA-256
  `170341472189dda6a564bc41f7f7d0c2f9372305896a19563878835746cdeb2a`.
  The original ZIP, release manifest, report files and checkout web bundles are
  unchanged. The builder reads committed Git files, excluding local sessions.
- Extracted to `.work/development/extracted/TIDE-HK-development`; all 1,083
  manifested files verified. Its five analytical tests passed in 0.275 seconds,
  and its own temporary server returned healthy generation 6 and HTTP 200 for
  the homepage. Development verification also rejected a modified file and an
  out-of-scope manifest entry. No official release was published.
- The Windows entry point reran all 88 Python tests successfully in 192.868
  seconds after clean installs and preview build. All 12 bilingual help cases,
  eight public scene views and the complete inspection/forecast/reveal browser
  flow passed. The final reveal matched all three faults, was verified exact and
  reported no browser errors. The entry point exited successfully and cleaned up
  its server. A nonzero native command was separately verified to reject a check
  step and record its exit code. The hosted workflow remains unverified.

## Packaging recovery and next validation avenue

- Changed development ZIP publication to occur only after staging and read-back
  verification. Failed writes and verification remove the staging file; existing
  and concurrently created destinations are preserved. Windows uses same-volume
  rename without requiring hard-link privileges.
- Five targeted tests passed in 0.208 seconds, including write failure followed
  by successful retry, interrupted verification and a concurrent output race.
- The full updated suite passed all 93 tests in 152.888 seconds using the bundled
  runtime with BLAS/OpenMP thread counts set to one.
- The complete builder produced `.work/development/TIDE-HK-development-recovery.zip`
  from commit `403b952`: 1,085 files, 512,647,770 bytes, SHA-256
  `33c6b99b8317b4e0fc5922547672276cc244ea9d3b931744caed2ba4b013e13a`.
  All payloads listed in the development manifest were read back and checked
  before publication.
- Exploratory next avenue: audit forcing equivalence before changing either
  physics model. For the exported upstream junctions of `SWD1032220`, the native
  discrete ramp integrates to 85.20111511512505 m³, the continuous unrounded ramp
  to 85.15524085527247 m³, and the exported piecewise-linear forcing to
  85.02871592563454 m³. Local calculations are in `.work/forcing-case-7.json`.
  The exporter rounds ramp times and samples them by the minute; the native
  kernel uses a two-second discrete ramp. This can confound cross-solver spill
  comparisons. It does not explain or resolve SWMM's internal continuity failure.
  Build a reproducible forcing audit before proposing a model or exporter change.

## Reproducible runoff forcing audit

- Added `hong-kong/tools/forcing_audit.py`, with single-case and full frozen
  local-case modes, optional native-kernel cross-checks, source/data/DLL hashes,
  saved SWMM decks and machine-readable summaries. No SWMM solver is run.
- Decomposes exported-minus-native input into discrete-to-continuous integration,
  rounded ramp constants, linear sampling and text rounding. The decomposition
  must close. Unsupported units/syntax, incomplete time series, unexpected curve
  assumptions and missing positive-runoff nodes fail explicitly.
- Nine focused tests passed in 0.080 seconds. These include a hand-computed
  geometric sum, a clipped linear integral, the actual native input ledger at
  every frame, exclusion of unrelated runoff, dry inputs and malformed exports.
- The full updated suite passed 102 tests in 190.955 seconds using the bundled
  runtime with BLAS/OpenMP thread counts set to one.
- Ran all 25 frozen local cases with native cross-checks; output is in
  `.work/forcing-audit-final`. Each analytical input total matched the released
  native component ledger; the maximum absolute difference was
  1.2378222891129553e-9 m³. No additional unrepresented terminal runoff was found.
- Export-minus-native input ranged from -0.20234381822063838% to
  -0.16248448937656138% per case. Across these distinct scenarios, the native
  input sum was 78604.94659382328 m³ and the exported sum 78464.18344051605 m³.
  The largest summed contribution was linear sampling (-97.03156440599487 m³).
  These sums are not a single city event or a new diagnostic benchmark.
- Verified rejection of writes into release reports and invalid case indices;
  rerunning against an existing output left its result bytes unchanged.
- The report confirms frozen evidence unchanged. Production models/exporter,
  release protocols, historical scores and physical-accuracy thresholds were not
  changed. This input difference does not explain SWMM's internal continuity
  failure or establish a cause for the larger spill disagreement.
- Next controlled research step: match per-node forcing histories and their
  integrals before comparing hydraulic spill. Matching total volume alone is
  insufficient because time histories can have different peaks.

## Matched constant-inflow hydraulic controls

- Added `hong-kong/tools/constant_hydraulics.py` and a dedicated bilingual
  `hong-kong/docs/CONSTANT-CONTROLS.md`. This synthetic one-reach study removes
  the runoff-ramp confounder without changing the production exporter or engines.
- Ran dry, mild open, surcharged and blocked fixtures through the native kernel
  and SWMM at 0.5, 0.25 and 0.125 second routing steps. All 12 SWMM runs matched
  the declared lateral input history and volume; maximum two-second input error
  was 5.551115123125783e-17 m³. The final compensated input-integral error was
  zero in these runs. This is a numerical-input gate, not a physical-accuracy gate.
- Saved 110,880 routing-step trace rows, input decks, full reports and source/DLL
  hashes under `.work/constant-hydraulics-checked`. Reconstructed every reported
  sampled spill total from the saved CSV. Source and frozen evidence hashes were
  verified unchanged. SWMM sampled spill is explicitly distinct from its own
  internal continuity calculation.
- Both engines returned zero spill for dry and mild open flow. In the surcharged
  fixture, native spill was 203.18249810355883 m³ while SWMM sampled spill was
  0.20752469686372532, 0.21566465351924874 and 0.2562196914286831 m³ across the
  three steps. The native inlet bound is 0.09670075853355613 m³/s; SWMM reported
  nominal full flow 0.09671924477655443 m³/s and settled at 0.2 m³/s. This exposes
  a capacity-law difference under matched input, not a field-accuracy conclusion.
- Blocked SWMM continuity failed at every step: 2.956533193588257%,
  2.9437198638916016% and 2.9499399662017822%, despite zero warnings. The strict
  abs(error) < 0.1% criterion was retained. The study does not hide these failures
  behind a successful process exit or count them as passing reference evidence.
- Five focused tests passed in 0.177 seconds after adding complete trace capture.
  They cover a known native water budget, a real open SWMM control, input-mismatch
  rejection, engine reuse after mismatch/open failure, and invalid parameters.
- The regression suite passed 107 tests in 170.622 seconds; the focused run above
  also verified the final complete trace-capture implementation.
- Next research avenue: pressure/head-dependent throughput with explicitly
  justified storage, retaining the fixed-capacity baseline and requiring an
  independently passing reference before calibration or production changes.
