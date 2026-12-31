# Development checks / 開發驗證

These checks supplement the frozen release evidence. They do not replace its
protocols, scores, manifests or independent-reference results.
以下是額外開發驗證，不會取代已發佈的規格、分數、檔案清單或獨立模型對照。

## Analytical routing / 解析水量檢查

Run from `hong-kong` with the checksum-verified release runtime and native DLL:
在 `hong-kong` 使用已核對的發佈執行環境及原生函式庫：

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
.\runtime\python\python.exe -I -B -X utf8 -u -m unittest discover -s tests -p test_routing_analytical.py -v
```

[The tests](../tests/test_routing_analytical.py) construct a small catchment and
terminal reach and call `city_rain.simulate`, including the native routing kernel.
They use closed-form expectations rather than another time-stepping copy of the
solver. No city geometry or diagnosis result is needed.

| Check / 檢查 | Expected quantity / 預期量 |
| --- | --- |
| Rain units / 雨量單位 | A 1000 m² catchment at 37.2 mm/h, less the assumed 1.2 mm/h loss, approaches 0.01 m³/s runoff. Cumulative inflow follows the geometric sum of the prescribed runoff ramp. |
| Open reach / 暢通管段 | A fast terminal reach retains its final step's inflow; the remainder exits and none spills. |
| Complete blockage / 完全堵塞 | The shaft retains 0.2 m³. All additional inflow spills; terminal discharge is zero. |
| Delayed reopening / 延後疏通 | No discharge before the intervention gate. Cumulative spill stops growing after reopening; ponded water remains accounted for. |
| Closing an inlet / 關閉入口 | Existing downstream reach storage drains geometrically after the inlet closes. It is not erased by the intervention. |
| Dry catchment / 無有效降雨 | Rain at or below the assumed loss threshold creates no water, including with a blocked reach. |

The analytical array comparisons use an absolute tolerance of `1e-11` m³.
The production budget gate remains `1e-6` relative error; these fixtures do not
change it. The checks also require finite, nonnegative ledger entries and close
the input = outlet + storage + spill budget at every reported minute.

These are checks of units, bookkeeping, numerical routing and intervention
semantics under the model's assumptions. The reservoir law, runoff ramp and
loss rate are prescribed assumptions, not calibrated field measurements.
An analytical comparison can detect a routing regression; agreement does not
establish realistic water depths, surveyed topology, runoff coefficients or
storm timing. It does not independently validate the overland surface model.

這些解析案例只檢查模型假設下的單位、收支、數值路由及干預時序，不能證明實地積水深度準確，亦沒有獨立驗證地表水流模型。

The historical [SWMM comparison](VALIDATION.md#5獨立動力波比對--swmm-comparison)
remains unsuccessful: 550 of 694 batches missed its strict absolute continuity
error criterion. The release documentation remains the authority for those
results. These small passing cases do not resolve that failure or support
operational flood warnings.

## Map help / 地圖操作說明

The display and private judge share a bilingual help dialog for pan, zoom,
rotation, tilt and precise 2D selection. It uses the existing native dialog,
including Escape and focus restoration. It changes no challenge or diagnosis.

Install the lockfile-pinned development dependencies with `npm ci` separately
in `ui` and `tools`. Build a preview and start an isolated test server:

```powershell
node ui\bundle-blind.cjs --preview
.\runtime\python\python.exe -I -B -X utf8 -u -m metropolis --port 8909 --no-browser --test-records
```

In another PowerShell window, from `hong-kong`:

```powershell
$env:TIDE_TEST_PORT = '8909'
$env:TIDE_PREVIEW = '1'
$env:TIDE_BROWSER = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
node tools\map_help.cjs
node tools\scene_check.cjs
```

Use a compatible local Chrome or Chromium path. `map_help.cjs` opens real
challenges through visible controls and closes the rooms afterward. It needs an
idle test server. It checks both languages and roles at desktop and narrow widths,
keyboard and pointer opening, Escape and close focus restoration, dialog bounds,
and the depth toggles. It saves local screenshots and results under `.work`.
Narrow viewports are emulated; this does not certify physical touch hardware.
The existing public scene regression checks rendered geometry and alignment.

Preview mode leaves release bundles unchanged. To use the new help outside the
test harness, a maintainer must rebuild and package a development distribution;
the existing downloadable release does not include this change.

## Repeatable Windows checks / Windows 開發檢查

From `hong-kong`, with Node.js and npm on PATH:

```powershell
./tools/check-development.ps1 -RestoreAssets -Browser
```

The script installs from both lockfiles, builds the preview, runs the full Python
suite and optionally runs the bilingual help, public scene and complete drainage
browser flow. Omit `-Browser` for Python/build checks. It refuses to take over an
occupied test port, creates its own hidden test server and stops that process in
`finally`. The summary is `.work/development-checks.json`; server logs remain in
`.work`. Asset restoration uses the existing pinned release checksum. It may
download the full official archive on a fresh checkout.

The [workflow template](../tools/ci/windows-checks.yml) is ready for maintainer
installation at `.github/workflows/tide-windows.yml`. It is deliberately inactive
in its current location: the contribution credential lacks GitHub's `workflow`
scope. A hosted Windows runner has not been verified. Isolation failures must
fail the job rather than silently bypass AppContainer checks.

## Focused SWMM investigation / SWMM 小型重現

```powershell
.\runtime\python\python.exe -I -B -X utf8 -u tools\swmm_case.py --clear-control --output .work/swmm-local-control
```

The default frozen local case is `SWD1032220`: two reaches in one complete
component. The tool saves each input deck, full solver report, continuity error,
warnings and source hashes in a new `.work` directory. It refuses to overwrite
an existing investigation or write into the release reports. A successful tool
exit means the investigation completed, not that continuity passed. Results
explicitly retain the original strict `abs(error) < 0.1%` criterion.

Local reproduction with the released SWMM engine:

| Routing step (s) | Frozen restriction error (%) | All-clear control error (%) |
| --- | --- | --- |
| 0.5 | 0.3775383532047272 | 0.19933821260929108 |
| 0.25 | 0.3735881745815277 | 0.19954510033130646 |
| 0.125 | 0.3745434284210205 | 0.19959194958209991 |

Every run failed the unchanged continuity criterion, despite no solver warnings.
The all-clear control changes the obstruction input and is labelled separately;
it is not a replacement for the frozen case. The failure therefore persists in
this network even without the synthetic restriction. This narrows the next
investigation, but establishes no root cause or fix. The release evidence hash
was checked unchanged after each investigation.

## Cross-solver runoff inputs / 求解器輸入對照

```powershell
.\runtime\python\python.exe -I -B -X utf8 -u tools\forcing_audit.py --all --native-check --output .work/forcing-audit-local
```

Use `--case 7` instead of `--all` for the small example. The output directory
must be new and under `.work`. `--verbose` prints individual cases. The JSON
report always includes every selected case, the summary, source/data/native-DLL
hashes and an explicit statement that the SWMM solver was not run. The generated
SWMM input decks are saved alongside it. Frozen release reports are unchanged.

The native model adds a right-endpoint exponential runoff ramp every two seconds.
The SWMM export rounds each ramp time constant to a whole second, samples the
continuous ramp by the minute and serializes rates and curve values. The audit
integrates the actual exported piecewise-linear series and decomposes its
difference from the native input into those separate effects. It supports only
the generated CMS/FLOW-series subset and rejects changed units, unsupported
syntax, incomplete time coverage, missing runoff nodes or changed curve
assumptions. It does not silently treat unsupported fields as zero.

The optional `--native-check` runs each complete component through the released
native kernel and compares its input ledger with the analytical integral. Other
components' runoff is excluded. Downstream nodes absent from the exported
upstream set are checked separately for additional native input.

On the frozen local cases, the audit found:

| Observation / 觀察 | Result / 結果 |
| --- | --- |
| Cases / 案例 | All 25 local cases audited and cross-checked against native input ledgers. |
| Export minus native / 輸入差異 | Between −0.20234381822063838% and −0.16248448937656138% per case. |
| Sum of native inputs / 原生輸入總和 | 78,604.94659382328 m³ |
| Sum of exported inputs / 匯出輸入總和 | 78,464.18344051605 m³ |
| Additional terminal input / 額外末端輸入 | Zero in these cases. |
| Largest native ledger versus integral difference / 最大核對差異 | 1.2378222891129553 × 10⁻⁹ m³ |

The summed inputs are across distinct local scenarios with different rainfall;
they are not a single city event. Most of the summed difference comes from
linear sampling, followed by the discrete-versus-continuous ramp. Rounding of
the text is much smaller here. The report records each contribution with its
sign and verifies that the decomposition closes.

這是數值輸入對照，不是新的故障定位成績、積水深度驗證或實地校準。原有 SWMM 連續性失敗仍未解決。

These are numerical-input checks. They do not explain SWMM's internal continuity
failure, establish a cause for the larger spill disagreements, or validate field
conditions. Before a new controlled hydraulic comparison, demonstrate matched
per-node input histories as well as total volume. Equal totals alone can hide
different timing and peaks. No production model, exporter or threshold was
changed to obtain this audit.

The next [matched constant-input controls](CONSTANT-CONTROLS.md) remove this
ramp difference in synthetic one-reach fixtures. They expose a remaining
capacity-law difference and a blocked SWMM continuity failure, rather than
claiming the engines now agree.

## Local development demo / 本機開發演示包

Commit source changes first. With the pinned official ZIP in `hong-kong` and UI
dependencies installed:

```powershell
.\runtime\python\python.exe -I -B -X utf8 -u tools\development_bundle.py
```

The builder verifies the original archive checksum, rebuilds the preview and
creates `.work/development/TIDE-HK-development.zip`. It overlays committed source
and fresh preview assets onto the official runtime and data, preserving licences.
It reads tracked Git files rather than local sessions or browser profiles. A new
development hash manifest and source-commit provenance are included and every
written file is read back and checked. It refuses an existing output path.
The ZIP is built and checked at a temporary sibling path before publication.
Failed writing or verification removes that temporary file, allowing a retry.
Publication refuses a destination created by another build in the meantime.

Extract to a separate writable folder and use `START-DEVELOPMENT.cmd`. Both that
launcher and `START.bat` clearly identify a development build. Run
`VERIFY-DEVELOPMENT.cmd` to check its file hashes. That check does not rerun tests,
verify the official release or validate physical accuracy. The original manifest
is preserved separately as `RELEASE-SHA256SUMS.txt`; `VERIFY.bat` refuses to label
modified files as an official release. No new GitHub release is published.
