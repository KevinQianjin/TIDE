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

## 3. Physics validation and evidence — pending

After stage 2: review the existing conservation and independent-reference checks,
address a concrete validation gap, and run the relevant deterministic comparisons.
Report failed checks and distinguish shared-simulator consistency, numerical
conservation, and independent physical accuracy. Do not revise published scores
or imply that simulation tests validate real-world flood depths.

## Delivery

The signed-in account has read access but no push permission to the upstream
repository. Prepare reviewable commits locally; use a contribution fork/PR if
available. Human maintainer acceptance is separate from local verification.
