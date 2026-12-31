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
