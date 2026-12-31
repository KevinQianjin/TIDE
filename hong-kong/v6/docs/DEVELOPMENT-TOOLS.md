# V6 development tools / V6 開發工具

These tools supplement the frozen release evidence. They do not rewrite its
checksums, replace published results or establish physical accuracy. Work from
`hong-kong/v6` in the source checkout and use the bundled runtime.

## Reproduce a SWMM case at its actual horizon / 核對實際模擬終點

```powershell
.\runtime\python\python.exe -I -B -X utf8 -u tools\swmm_case.py --case 7 --steps 0.5 0.3 --output .work/swmm-clock-check
```

The output directory must be new and under V6's `.work`. The tool validates
steps using integer decimal ticks: they must divide the common horizon exactly.
For example, `0.35` seconds is rejected, rather than permitting the solver to
overshoot. Every actual API timestamp is checked, and each result records both
`requestedEndSeconds` and `observedEndSeconds`. An unexpected clock aborts the
run and closes the engine. A completed run can still fail the original strict
continuity criterion. Input decks, reports and individual failures are retained.

## Periodic cleanup / 定期清理

Session cleanup attempts every worker and preserves failures in an exception
group. At the server's periodic boundary, failures are logged with tracebacks.
Session cleanup and blind-session housekeeping are attempted separately, so
one failure cannot suppress the other or terminate `serve_forever`. The sweep
timestamp advances even after failure to avoid a tight retry loop.

`tests/test_lifecycle_cleanup.py` includes a real loopback test: one client
receives a health response, periodic cleanup fails, and another client still
receives a health response. The server's failure logs remain observable.

## Development ZIP and report / 開發 ZIP 及報告

With committed V6 source, installed UI dependencies and the pinned official V6
ZIP alongside `GET-ASSETS.cmd`:

```powershell
.\runtime\python\python.exe -I -B -X utf8 -u tools\development_bundle.py --output .work/development/demo.zip
```

The destination must have a `.zip` suffix. Both that path and the corresponding
`.json` report must be unused. ZIP contents are staged and read-back-verified;
the report is staged too. Conditional publication refuses concurrent creation
of either destination. If the ZIP loses a race, only the builder's own unchanged
report is removed; a report replaced or edited by another process is preserved.
The two names are published separately, not as a filesystem-wide transaction.

The Git overlay is explicitly limited to selected source areas under
`hong-kong/v6/`. It excludes V9, other editions and old top-level Hong Kong paths.
The original portable README files remain from the verified base rather than
using checkout navigation wrappers. Fresh V6 preview bundles replace their
release counterparts in the new development ZIP only. The original release ZIP,
release manifest and published results are unchanged.

Extract to a separate writable folder and run `START-DEVELOPMENT.cmd`.
`VERIFY-DEVELOPMENT.cmd` checks every manifest hash and compares the complete
extracted file set against the manifest. Extra files and files whose entries
were removed are rejected. The only file-set exceptions are the manifest itself
and these mutable **root** output directories: `.run`, `.work`, `records`, and
`test-records`. A nested directory with the same name is not an exception.
Keep local logs and analysis outputs under `.work`, not beside packaged files.
Links and directory junctions encountered in the checked file tree are rejected.

Development verification checks file consistency and coverage, not release
authenticity, frozen benchmark reproduction or physical accuracy.

## Map guide proposal / 地圖操作提案

The proposed [map guide](MAP-GUIDE-REVIEW.md) lives in existing content surfaces:
the display instruction panel and the judge's Data and limitations dialog.
It leaves the direct 2D/3D toolbar toggle intact. Its browser regression checks
keyboard access, nested-dialog focus restoration and narrow-screen scrolling.

## Local Windows entry point / 本機 Windows 檢查

```powershell
./tools/check-development.ps1 -RestoreAssets -Browser
```

This restores checksum-pinned V6 assets if needed, installs from both lockfiles,
builds a preview, runs Python tests and optionally runs the browser checks. The
script owns its temporary server and refuses an occupied test port. Local results
do not establish hosted Windows/AppContainer compatibility. A hosted workflow
is deferred to a separate proposal with target-runner evidence; none is activated
by these development tools.
