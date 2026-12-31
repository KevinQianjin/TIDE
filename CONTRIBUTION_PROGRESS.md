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
