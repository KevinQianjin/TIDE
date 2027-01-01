# Renderer startup / 畫面初始化

The development renderer can keep controls responsive while the liquid-glass
shader compiles. It polls
[`KHR_parallel_shader_compile`](https://registry.khronos.org/webgl/extensions/KHR_parallel_shader_compile/)
completion before asking for link status. The existing CSS appearance remains
until the glass draws. Mounted surfaces and active animation drivers attach
when compilation completes; removed surfaces and cancelled drivers are not
replayed. Failed initialization retains the CSS fallback. A browser without
this extension uses the previous synchronous path.

開發版可在玻璃材質編譯期間保留 CSS 外觀及操作能力，待編譯完成後才繪製玻璃。
已移除的表面及已取消的動畫不會重新加入。初始化失敗時保留 CSS 外觀；
不支援非同步編譯狀態查詢的瀏覽器沿用原有同步流程。

No shader constants, material settings, city geometry, physics or inference
rules change. This optimization targets the initial glass-program link wait;
it does not remove other rendering costs or guarantee startup time on every
graphics adapter. The optional hybrid material has additional compilation work
outside this initial-program change.

## Build a separate preview

From `virtual-city/frontend`, with the locked dependencies installed:

```powershell
npm ci
npm run check
npm run build -- --outDir ../.work/renderer-preview-async
```

Use a new preview directory. This leaves `frontend/dist` and its packaged assets
intact.

## Play the built preview

From `virtual-city`, run:

```powershell
.\scripts\PREVIEW.bat --port 0
```

This opens the built preview in English and keeps its server running. Leave
the terminal open and use the complete URL it prints. Add `--lang zh-Hant` for
Traditional Chinese. Use `--web .work/your-preview` to select another built
frontend inside the edition's `.work`. The backend and model data remain those
of the source checkout. The terminal labels this as a development preview.
The regular `START` launchers continue to serve the packaged frontend.

在 `virtual-city` 執行 `scripts\PREVIEW.bat --port 0`，即可開啟已建置的開發預覽。
保留命令視窗，並使用這次啟動顯示的完整網址。加上 `--lang zh-Hant` 可使用繁體中文；
以 `--web .work/your-preview` 選擇同版本 `.work` 內的其他建置。
預覽沿用原始碼目錄中的後端和模型資料，一般 `START` 啟動器仍使用原包網頁。

For a startup check that exits afterward:

```powershell
.\scripts\PREVIEW.bat --check --port 0
```

This check does not leave a playable server running. Use the normal preview
command above afterward. `--help` lists preview selection and ordinary server
options. A missing `index.html` or a selection outside `.work` fails before
server startup. `--check` also checks the referenced web assets.

## Run the renderer checks

From `virtual-city`:

```powershell
node --experimental-strip-types --test tests/glass-startup.test.mjs
$env:BBX_TEST_WEB='.work/renderer-preview-async'
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py glass-startup-browser.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py glass-startup-fallback.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py navigation.mjs
```

`BBX_TEST_WEB` is a test-runner option restricted to built previews under
`.work`; it does not change the normal launcher. Each runner owns a temporary
loopback server and an isolated browser profile. The startup test holds
compilation pending while exercising actual language controls and touch hit
areas, then checks finished glass rendering. Navigation still checks the
shared material and controls; it waits explicitly for glass readiness before
inspecting its GPU appearance. Local navigation reports are written under
`.work/navigation`, separate from reference results.
The fallback browser test also exercises an unavailable parallel-compile
extension and context loss during initialization. Its forced context loss can
emit expected shader warnings; both cases must leave the real controls usable.

## Measure the packaged baseline and preview

With the preview environment variable removed, the test runner serves the
packaged assets. Use new labels to retain each observation:

```powershell
Remove-Item Env:\BBX_TEST_WEB -ErrorAction SilentlyContinue
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py startup-profile.mjs baseline-one
$env:BBX_TEST_WEB='.work/renderer-preview-async'
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py startup-profile.mjs preview-one
```

The measurement script fixes the presentation clock, uses the same viewport
and touch setting, and creates a fresh browser profile for each run. It records
dock readiness, a real language-change action, final glass readiness, long tasks
and native link-query durations under `.work/startup-profiles`. It does not
inject a world, measurement or answer into the model. Fresh profiles do not
prove the graphics driver's caches are cold. Its observation window is separate
from the navigation test's acceptance timeout. Treat local timings as
observations on the reported adapter, not a cross-device benchmark.
The final glass timestamp is its confirmation after the input action; if glass
was already ready at the dock, it is an upper bound on its first appearance.

## Local observations

On the recorded AMD Radeon integrated adapter through ANGLE/D3D11, the paired
measurements used baseline/preview followed by preview/baseline. Both used the
fixed presentation clock and fresh browser profiles described above.

| Run | Dock ready (ms) | Language change completed (ms) | Glass confirmed after input (ms) | Maximum glass link query (ms) |
| --- | ---: | ---: | ---: | ---: |
| Baseline one | 7084 | 8343 | 8347 | 3354.399999976158 |
| Preview one | 3981 | 4534 | 9335 | 7.5 |
| Preview two | 3886 | 5245 | 10572 | 7.799999952316284 |
| Baseline two | 7193 | 7845 | 7851 | 3074.5 |

Mean observed dock readiness was 7138.5 ms for the baseline and 3933.5 ms for
the preview. These few local observations support improved early interaction
on this adapter. They do not establish a general performance distribution.
Glass confirmation was later in the preview runs: the purpose is responsive
controls during compilation, not a claim that compilation itself finishes
sooner. Other initial rendering stalls remain.

Validation on the local preview passed the six startup unit tests, TypeScript
checking, the held-compilation browser test, unsupported-extension and
context-loss browser cases, and the bilingual navigation regression with
shared-glass checks in 13 views. Both upstream shader constants were compared
unchanged, and all nine tracked packaged frontend files retained their hashes.
