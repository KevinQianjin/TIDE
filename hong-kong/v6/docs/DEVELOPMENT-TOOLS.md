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
