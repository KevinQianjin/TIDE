"""Local-only v6 acceptance. QA rooms and browser state never use live directories."""

import argparse
import contextlib
import threading
import tempfile
import subprocess
import os
import json
from common import ROOT
import chamber
import lowbox
import blind_room
import metropolis
from judge_bridge import JudgeServer, Relay, Client
from receipts import require, digest
from chamber import fingerprint


def run(cases, port, store):
    require(port in (8906, 8907, 8908, 8909))
    work = ROOT / ".work"
    work.mkdir(exist_ok=True)
    tag = str(port)
    chamber.INSTANCE = "qa-screens-" + tag
    blind_room.RECORDS = ROOT / ".run" / ("qa-screens-" + tag)
    results = []
    lowbox.enable_cleanup()
    with contextlib.ExitStack() as stack:
        server = stack.enter_context(metropolis.Local(("127.0.0.1", port), metropolis.MapHandler))
        judge = stack.enter_context(JudgeServer(("127.0.0.1", port + 10), Client))
        judge.relay = Relay()
        for srv in (server, judge):
            task = threading.Thread(target=srv.serve_forever, daemon=True)
            task.start()
            stack.callback(task.join, 5)
            stack.callback(srv.shutdown)
        stack.callback(metropolis.clean, True)
        stack.callback(blind_room.shutdown)
        for case in cases:
            mode, experiment, lang, kind = case.split("-")
            require(
                mode in ("supply", "drain")
                and lang in ("en", "zh")
                and experiment.isalnum()
                and kind.isalnum()
            )
            code = fingerprint(selection="six")
            print("UI", case, code, flush=True)
            with tempfile.TemporaryDirectory(
                dir=work, prefix="qa-context-", ignore_cleanup_errors=True
            ) as home:
                env = dict(
                    os.environ,
                    TIDE_TEST_PORT=tag,
                    TIDE_TEST_JUDGE=str(port + 10),
                    TIDE_TEST_HOME=home,
                    TIDE_GPU=os.environ.get("TIDE_GPU", "1"),
                )
                subprocess.run(
                    ["node", "tools/six_browser.cjs", mode, experiment, lang, kind],
                    cwd=ROOT,
                    env=env,
                    check=True,
                    timeout=1400,
                )
            require(not lowbox.LIVE, "Temporary profile retained after UI trial")
            if kind not in ("exit", "setup"):
                record = json.loads((work / ("v6-blind-" + case + ".json")).read_bytes())
                require(
                    record["code"] == code
                    and record["autoStart"]
                    and record["verified"]
                    and record["profileRemoved"]
                    and not record["errors"]
                )
                record.pop("room")
                rows = record.pop("frames")
                require(
                    all(
                        r["glass"] and not r["bars"] and not r["algorithms"] and not r["horizontal"]
                        for r in rows
                    )
                )
                record["screens"] = len(rows)
                results.append(record)
    require(not lowbox.LIVE)
    if store:
        chamber.manifest.cache_clear()
        code = fingerprint(selection="six")
        require(results and all(r["code"] == code for r in results))
        assets = (
            "app/metropolis.py",
            "web/tide.js",
            "web/blindRemote.js",
            "web/blind.css",
            "web/adaptive.css",
            "tools/six_ui.py",
            "tools/six_browser.cjs",
            "tools/citylayout.cjs",
        )
        data = dict(trials=results, sources={f: digest((ROOT / f).read_bytes()) for f in assets})
        (ROOT / "reports/autonomy/screens.json").write_text(
            json.dumps(data, indent=2) + "\n", encoding="utf8"
        )


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("--port", type=int, default=8907)
    arg.add_argument("--store", action="store_true")
    arg.add_argument("cases", nargs="+")
    opt = arg.parse_args()
    run(opt.cases, opt.port, opt.store)
