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

The city renderer also starts compiling visible materials before the first
draw. It checks program completion in the normal frame loop. The loading
message stays visible while the language and scene controls are usable.
Map targets appear after projection onto the first rendered scene. If parallel
compilation is unavailable, the renderer draws directly. After eight seconds
of waiting it also falls back to the ordinary draw path, which can still
block. Shader diagnostics run as usual.

城市首幀會預先編譯可見物件，期間仍可切換語言及場景。首個畫面繪製後才會顯示
地圖標記。若瀏覽器不支援平行編譯，或等候達八秒，便沿用一般繪製流程。

If the city loses its WebGL context during startup or later, the preview
shows **Restoring the 3D view…** and hides the projected targets and street
inset. The renderer keeps the scene, camera and local edits in memory. Once
the browser restores the context, the renderer uploads the textures again
and redraws the current view, even with Motion off. The targets reappear
after projection. Recovery itself sends no inspection or repair commands.

若 WebGL 在載入期間或運行中中斷，預覽會顯示「正在恢復三維畫面…」，並暫時
隱藏地圖標記及街景近照。瀏覽器恢復 WebGL 後，即使已關閉動態效果，畫面也會
重繪，保留原有視角及尚未提交的設定。恢復畫面不會發出檢查或修復指令。

## Restart the view / 重啟三維畫面

If the device is still unavailable after five seconds, choose **Restart 3D**
or wait for automatic recovery. The button also appears immediately if the
city cannot start. A restart creates a fresh canvas and resets the camera.
It keeps the current setup and inspection in the same browser tab. A page
reload discards unsubmitted edits. The new view still needs WebGL 2. If a
retry fails, check hardware acceleration before trying again.

若等候五秒後仍未恢復，可按「**重啟三維畫面**」，或繼續等候瀏覽器自動恢復。
若三維畫面無法啟動，按鈕會立即出現。重啟只會建立新畫布並重設視角，
同一分頁內的設定及檢查進度會保留。重新載入整個網頁會失去尚未提交的設定。
新畫面仍需 WebGL 2。若重試失敗，請檢查瀏覽器有否開啟硬體加速。

Shader constants, material settings, city geometry and model rules are
unchanged. Shadow passes, texture uploads and the optional hybrid material
can still cause stalls. Times depend on the adapter and driver.

## Inspect on a 2D map / 使用平面圖檢查

Choose **Use 2D map** on the recovery screen or in the **…** menu. To start
directly in this view, append `&view=map` to the preview URL ending in
`?lang=en` or use `/?view=map` on the same server. Select **3D** to try the
city again. Switching views keeps the draft and inspection in the current
tab. Opening the menu pauses an automatic check. Choose **Resume** to continue.

在恢復畫面或「**…**」選單按「**使用平面圖**」。若要直接開啟平面圖，可在
以 `?lang=en` 結尾的預覽網址加上 `&view=map`，或在同一伺服器開啟
`/?view=map`。按「**3D**」可再試三維畫面。切換時會保留分頁內的草稿及
檢查進度。開啟選單會暫停自動檢查，按「繼續」即可恢復。

In **Supply**, tap sites to set leaks. In **Drains**, tap an inlet to set a
blockage or tap open ground to place a rain centre. Run the check, inspect
the readings and confirm work as in the city. The map uses the same server
and measurements. Drain labels show mean street depth in centimetres at the
selected time. The drawing is schematic, with extra space between the two
quays. It works without WebGL. Explore mode, the lens and the pipe scanner
require the 3D view.

在「供水」點測點設定漏水。在「雨水渠」點井口設定堵塞，或點空地放置雨心。
檢查、查看讀數及確認修復的流程與三維畫面相同，沿用同一伺服器及量測資料。
預測時井口標籤顯示所選時間的平均路面積水深度（厘米）。平面圖是示意圖，
兩個碼頭之間特意留有空間，無需 WebGL 即可操作。漫遊、透視鏡及管內掃描需使用三維畫面。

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

<a id="drain-strategies"></a>

## Compare drain strategies / 比較雨水渠檢查策略

In the [built preview](#play-the-built-preview), open **… → Drain strategies**
from the city or map. To start there, append `&study=drains` to the English
preview URL ending in `?lang=en`. Select **Explore 4–12 clogs**, then
**Unresolved** to see how often a strategy left the locations uncertain.
Choose an individual clog count for a closer look. After verification,
the inspection details offer a shortcut to the matching count.

**Location checks** compares the [20,000 synthetic localisation cases](../reports/economy-holdout.json).
Unresolved cases count in the visit averages and both rates. **Repair outcomes**
uses a separate set of 256 mild-clog service cases. Append `&study=repairs`
to open that comparison directly. Switching studies keeps the clog-count
filter. Read the sample size above the chart each time you switch.

The repair chart pairs the [original](../reports/service.csv) and
[updated](../reports/economy-service.csv) service trials by case ID, clogs
and rainfall. **All clear** counts cases with no clogs remaining. A recheck
is correct when it detects whether any clogs remain. A case that waits for
service can still have a correct recheck. **Peak depth** shows the mean of
the simulated district peaks under each plan, in centimetres. The note
compares those peaks with the same storms without intervention.

Select **All**, then switch between **Avg. visits** and **Peak depth**.
The limited policy saved 142 visits over full verification, all in the 15
cases where it waited. With the same storms, 13 of those 15 peaks were
higher. The increase averaged 0.68 cm across the 15 waits, including two
ties. The bars still cover all 256 cases. Changing the clog count updates
both the bars and the comparison below them.

**95% ranges** shows how much uncertainty surrounds each estimate. Try
**Repair outcomes → 11 clogged inlets → All clear**. Full verification
cleared all five cases, yet its interval extends down to 56.6%. Changing one
outcome would move the rate by 20 percentage points. Each range describes
one strategy in simulation. Overlap alone cannot establish whether the
strategies differ because they share the same cases.

Rates use Wilson intervals. Location visits use the published normal
approximation. For repair visits and peak depth, the build draws 10,000
bootstrap samples with replacement, keeping the original number of cases
with 1, 2, 3 and 4–12 clogs within the filter. Each strategy uses the same
draws. The middle 95% of the resulting means gives the displayed range.
Small or uniform samples can understate variation. **No observed spread**
means the sampled endpoints coincide.

Select **Storms**, or append `&study=storms` to the English preview URL.
Each bar shows one simulated storm, ordered by the limited policy's peak
depth. Tap or drag on the chart, use the previous and next buttons, or
focus the chart and press the arrow keys. **Home** selects the highest
peak and **End** the lowest. The table compares the same storm and clogs
under each strategy. Depth differences use the original unrounded values.

**Waits only** starts with the 15 cases where the limited policy waited.
The last two show why a dry surface can be misleading. Both have zero peak
depth, yet their rechecks found blocked inlets. The study ends at that
recheck and does not simulate a subsequent repair. Clear **Waits only** to
see the selected storm among all 256 cases. The number is its rank in the
current selection. Groups without waits show every case in the group.

From **Storms**, choose **Explore repair timing** or use `&study=delay`.
This [separate experiment](../experiments/DISPATCH-DELAY.md) holds the
sample fixed at all 15 waits regardless of the clog filter. Drag the
chart or press the arrow keys to change the extra dispatch delay. Compare
75 and 80 seconds. Keep the delay at 80, extend **Rain left** to 5:30
and try 50% intensity. Switch from **Peak depth** to **Spill volume**.
**Original rain** resets the weather. **Storms** returns to the same selection.

Choose **Inlet map** or open `?lang=en&study=spill` in the source preview.
Select **D05** with the original rain and no extra delay. Switch between
**More spill** and **Less spill** to see how many storms changed at each
inlet. **Timing chart** keeps your weather and delay settings.

Choose **Crew order** or open `?lang=en&study=crews`. Compare **Outlet first**
and **As ready** with **Together** at zero extra delay. Watch the mean spill
and the largest local rise, then try **80 s**. The [crew experiment](../experiments/CREW-ORDER.md)
keeps the same targets and finish times. The timing chart and inlet map
always show **Together**, including when you return from the crew view.

Choose **Try a different pipe layout** or open `?lang=en&study=layouts`.
Switch the D11 outlet to **650 mm** and look for the orange count at D11.
Select a bright inlet to redirect its pipe. The [layout experiment](../experiments/CREW-LAYOUTS.md)
uses the original rain and zero extra delay. **Crew order** restores your
previous weather and delay.

Choose **Capacity** on the layout map or open
`?lang=en&study=layouts&plan=capacity&outlet=650`. The bars compare D11's
rating with an upper bound on inflow. Green rings mark sites that opened
early in at least one replay. Switch to **870 mm** and redirect D06 to see
how a change upstream lets D09 open early.

Open `?lang=en&study=layouts&outlet=650&recovery=0` with **Outlet first**.
Compare the **0%** and **100%** bars. The mean spill difference changes
sign. At **0%**, switch to **Capacity** to see why its results match
**Together**. The percentage is the share of D11's lost capacity restored.
The layout results load locally when you open the experiment.

The storm view includes only the clog count and each strategy's action,
visits, remaining clogs and peak depth from the public reports. Case IDs,
rain settings and site details stay in the build process. Exploring results
does not rerun the current job or change the server policy. Opening the menu
pauses automatic inspection. Choose **Resume** to continue.

在建置好的預覽版中，從城市或平面圖選「**… → 雨水渠檢查策略**」。
按「**查看 4–12 處堵塞**」及「**未確定率**」，或選擇個別堵塞井數。
完成複查後，檢查詳情內的按鈕會直接開啟相同堵塞井數的組別。
「**堵塞定位**」使用 20,000 例模擬盲測，未確定的案例也計入平均次數及兩項比率。
「**疏通結果**」另用 256 例輕微堵塞模擬。網址加上 `&study=repairs` 可直接開啟。
切換時會保留堵塞井數，請留意圖表上方的樣本數。

疏通模擬按案例編號、堵塞和降雨設定配對。「**完全疏通率**」計算沒有殘留堵塞的案例比例。
若只等待而仍有堵塞，複查能指出仍有堵塞，也算判斷正確。「**平均峰值**」取各案例
按所選方案模擬的全區最高積水深度，再求平均。下方說明提供相同暴雨下不處理的對照值。

選擇「**全部**」，再切換「**平均次數**」及「**平均峰值**」。限額檢查比完整查證
少檢查 142 次，全部來自選擇等待的 15 例。對照相同暴雨下的完整查證結果，
其中 13 例的峰值較高，2 例相同。這 15 例的峰值平均高出 0.68 cm。圖表仍顯示
全部 256 例。更改堵塞井數時，圖表及下方的比較會一起更新。

「**95% 區間**」顯示各策略在模擬中的估計有多大不確定性。在「**疏通結果**」把
堵塞井數設為 11，再選「**完全疏通率**」。完整查證在 5 例中全部成功，區間下限
仍只有 56.6%。改變一例的結果就會令疏通率相差 20 個百分點。各策略使用相同案例，
不能單憑區間是否重疊判斷策略之間的差異是否顯著。

比率使用 Wilson 區間。堵塞定位的平均檢查次數使用已發佈的常態近似區間。
疏通模擬的平均檢查次數及平均峰值則在建置時有放回地重抽樣 10,000 次，
保留篩選後各組（1、2、3 及 4–12 處堵塞）的案例數。各策略使用相同的抽樣，
取各次平均值中間的 95% 作為區間。樣本很少或數值相同時，可能低估變異。
「**未見變異**」表示抽樣所得的區間上下限相同。

選「**逐場比較**」，或在網址加上 `?study=storms`。每條柱代表一場模擬，按限額
檢查的積水峰值由高至低排列。可輕觸或拖曳圖表、按左右按鈕，或聚焦圖表後使用
方向鍵。**Home** 跳至最高峰值，**End** 跳至最低峰值。表格對照同一場暴雨及
相同堵塞下的各項結果。峰值差以未經四捨五入的數值計算。

預設「**只看等待**」列出限額檢查暫不疏通的 15 例。最後兩場的積水峰值為零，
複查仍發現有堵塞。模擬止於複查，沒有推算日後維修的結果。取消勾選即可在
全部 256 例中查看同一場暴雨。編號代表當前排序。組內沒有等待案例時，會顯示
該組所有案例。

在「**逐場比較**」按「**試算延遲派工的影響**」，或使用 `?study=delay`。
這項[獨立實驗](../experiments/DISPATCH-DELAY.md)固定使用全部 15 場等待案例，
不受堵塞井數篩選影響。拖曳圖表或使用方向鍵，比較額外等候 75 秒和 80 秒
的結果。維持等候 80 秒，把餘下降雨時間延長至 5:30，雨強調至 50%，並從
「**積水峰值**」切換至「**溢流量**」。按「**原降雨**」可還原降雨設定。
按「**逐場比較**」即可返回先前選取的暴雨。

按「**井口溢流圖**」，或在預覽版使用 `?study=spill`。選用原降雨和零額外等候，
點選 **D05**。切換「**溢流增加**」和「**溢流減少**」可查看各井口相應的場數。
返回「**派工時間圖**」時會保留降雨和等候設定。

按「**疏通次序**」或開啟 `?study=crews`。把「**下游優先**」和「**就緒即開**」
分別與「**同步疏通**」比較。從零額外等候開始，觀察平均溢流量和單井最大增幅，
再試 **80 秒**。[疏通次序實驗](../experiments/CREW-ORDER.md)保留疏通目標及最後完工時間。
返回派工時間圖或井口溢流圖時，圖表仍顯示「**同步疏通**」的結果。

按「**試改管網佈局**」或開啟 `?study=layouts`。把 D11 出水管徑改為 **650 mm**，
查看 D11 的橙色數字，再點選亮色井口改變流向。[管網佈局實驗](../experiments/CREW-LAYOUTS.md)
採用原降雨和零額外等候。返回「**疏通次序**」時恢復先前的降雨和等候設定。

在佈局圖選「**按容量**」或開啟 `?study=layouts&plan=capacity&outlet=650`。
圖條比較 D11 的設計容量及流入量上限。綠圈標示至少一場曾提早疏通的井口。
改用 **870 mm** 出水管並改接 D06，觀察 D09 何時可提早開放。

以「**下游優先**」開啟 `?study=layouts&outlet=650&recovery=0`，比較 **0%**
和 **100%** 的圖柱。平均溢流量之差由正變負。選 **0%** 再切換至「**按容量**」，
查看結果為何與「**同步疏通**」相同。百分比表示 D11 損失容量的恢復比例。
開啟實驗時才會從本機載入佈局數據。

逐場資料只包含公開報告的堵塞井數、各策略採取的行動、檢查次數、殘留堵塞井數
及積水峰值。案例編號、降雨設定及井口位置只用於建置。
查看圖表不會重跑本次檢查或改動伺服器策略。開啟選單會暫停自動檢查，
按「**繼續檢查**」即可恢復。

## Run the renderer checks

From `virtual-city`:

```powershell
node --experimental-strip-types --test tests/glass-startup.test.mjs
node --experimental-strip-types --test tests/study-ranges.test.mjs
$env:BBX_TEST_WEB='.work/renderer-preview-async'
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py glass-startup-browser.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py glass-startup-fallback.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py city-startup.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py city-recovery.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py city-retry.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py network-map.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py drain-strategies.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py storm-outcomes.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py dispatch-delay.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py spill-map.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py crew-order.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py crew-layouts.mjs
.\runtime\python\python.exe -I -B -X utf8 -u tests\run_ui.py navigation.mjs
```

`BBX_TEST_WEB` is a test-runner option restricted to built previews under
`.work`; it does not change the normal launcher. Each runner owns a temporary
loopback server and an isolated browser profile. The startup test holds
compilation pending while exercising actual language controls and touch hit
areas, then checks finished glass rendering. Navigation still checks the
shared material and controls; it waits explicitly for glass readiness before
inspecting its GPU appearance. Each navigation run prints its own
[test output folder](VALIDATION.md#test-output) containing `navigation.json`
and `browser.json`.
The fallback browser test also exercises an unavailable parallel-compile
extension and context loss during initialization. Its forced context loss can
emit expected shader warnings; both cases must leave the real controls usable.

The city test holds program completion pending, disables the extension,
forces the timeout and restores a lost context after a mobile resize and a
scene switch. It checks that diagnostics run and that a tap on a projected
station changes the local setup without submitting it.

The recovery test forces repeated resets after the first frame with reduced
motion. It taps the old location during a reset, checks the draft and tries
the new marker after restoration for both Supply and Drains. It also runs a
fixed-seed supply inspection on the disposable server, resets the graphics
while viewing J11, samples the restored inset for image content and compares
the complete server state and request count before and after both automatic
recovery and a manual restart.

The retry test makes WebGL 2 unavailable at startup and again during a
replacement. It exercises keyboard and touch input, checks the supply draft
after an old canvas recovers late and lets automatic recovery finish while
the retry button is available in Drains. The page must stay open with no
setup submission.

The map check starts in 2D, switches to a working city and returns via the
menu. It then denies WebGL in the browser and runs both inspections on the
disposable server. It checks touch targets, draft retention, paired readings,
verification and the two D10 depths in [the reference case](examples/d10.json).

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
and native link-query durations under `.work/startup-profiles`. The city draw
timestamp records the first draw call to the city canvas's default framebuffer
relative to navigation start. It excludes offscreen passes and does not measure
when a physical display presents the frame. The log wait sums time spent in
city `getProgramInfoLog` calls during the observation. Fresh profiles do not
prove the graphics driver's caches are cold. Its observation window is separate
from the navigation test's acceptance timeout. Treat local timings as
observations on the reported adapter, not a cross-device benchmark.
The final glass timestamp is its confirmation after the input action; if glass
was already ready at the dock, it is an upper bound on its first appearance.

## Local observations before city precompilation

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

## City compilation measurements

This second comparison starts with the preview at `d8ebcb7`, which already
has asynchronous glass, and ends at `e9e3969`, before the later recovery
changes. Both versions used the updated profiler, a fresh
Chrome profile per observation, the same 1440 × 900 touch viewport and the
same AMD Radeon adapter through ANGLE/D3D11. The order below is the run order.
All times are in milliseconds.

| Preview | Dock | Language changed | First city draw | Longest task | City log wait | Glass confirmed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Previous A | 4242 | 4820 | 3461 | 2717 | 2234 | 9986 |
| City precompile A | 2269 | 4088 | 3463 | 964 | 652 | 9966 |
| City precompile B | 3997 | 4840 | 3441 | 1192 | 884 | 15023 |
| Previous B | 4255 | 5979 | 4192 | 3268 | 2672 | 13548 |

The longest task averaged 2992.5 ms before and 1078 ms after. The city draw
was almost unchanged in the first pair and earlier in the second. Glass
confirmation averaged 11767 ms before and 12494.5 ms after. The clearest
benefit here was a shorter uninterrupted pause. This small sample does
not predict startup time or glass readiness on other machines.
