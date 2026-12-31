"""Read only a completed run, present it and export an offline verifier.
No workspace walk, key file, credentials, secrets of another run or live cache.
"""

import json
import re
import threading
import zipfile
from common import ROOT
import blind_room as game
from receipts import require, canonical, digest, hexd
from blind_verify import lines, load
from chamber import files, fingerprint

MUTEX = threading.RLock()
RECORDS = (
    "PublicNetwork.json",
    "Commitment.json",
    "Events.jsonl",
    "Observations.jsonl",
    "Decisions.jsonl",
    "Prediction.json",
    "GroundTruth.json",
    "Verification.json",
)
VERIFY = r"""@echo off
setlocal
cd /d "%~dp0"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"
echo TIDE   /   Offline challenge verification
echo Use a trusted verifier and compare the printed hash with your judge receipt.
echo This runs a temporary Windows AppContainer and removes its profile after replay.
if "%~1"=="" goto plain
if /i "%~1"=="--quiet" goto plain
"runtime\python\python.exe" -I -B -X utf8 -m blind_verify . --receipt "%~f1"
goto done
:plain
"runtime\python\python.exe" -I -B -X utf8 -m blind_verify .
:done
set "CODE=%ERRORLEVEL%"
if not "%CODE%"=="0" echo FAIL - The run could not be verified.
if /i not "%~1"=="--quiet" if /i not "%~2"=="--quiet" pause
exit /b %CODE%
"""
HELP = r"""TIDE   /   Offline verification

Extract the entire archive to a short local path on Windows 11 x64.
Use an independently obtained, checked TIDE distribution for untrusted evidence.
A signature binds a session key. It does not identify a person or certify a clock.
Do not execute an unknown archive simply because it contains a signed result.

Verify.bat runs the portable observer with no network connection required.
The observer is copied to a public read-only tree. A temporary AppContainer
profile is created and deleted. The verifier checks the measurement sequence,
rebuilds each request and decision, regenerates the source readings and grade.
PASS denotes consistency. It does not mean the diagnosis was correct.
Compare the diagnosis SHA-256 with the lock saved BEFORE opening on the judge.
For a version 2 challenge, the judge receipt also pins the 30-minute forecast.
The verifier checks Forecast.json and the signed frame hashes. It does not
recompute the hydraulic simulation. The matching full app does so on reopen.
Or drop that separately saved TIDE-lock-*.json onto Verify.bat to check it too.
Do not use a supposed judge receipt supplied by the public display itself.
For a separate release with matching observer code, from its root use
runtime\python\python.exe -I -B -X utf8 -m blind_verify C:\Evidence --prediction HASH

Data are simulated. Supply geometry is a road proxy, not a WSD pipe inventory.
Drain geometry is based on DSD public records. No operational forecast.
Only the opened answer appears in this archive. No signing secrets are included.
"""


def safe(folder, name):
    p = folder / name
    require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(folder.resolve()))
    return p


def folder_for(room):
    path = game.location(hexd(room, 32))
    safe(path, "Verification.json")
    return path


def recent():
    if not game.RECORDS.is_dir():
        return []
    out = []
    for path in game.RECORDS.iterdir():
        if not re.fullmatch("[0-9a-f]{32}", path.name):
            continue
        try:
            run = folder_for(path.name)
            v = load(run, "Verification")
            meta = json.loads(safe(run, "PublicNetwork.json").read_bytes())
            require(meta["room"] == path.name)
            out.append(
                dict(
                    room=meta["room"],
                    time=meta["created"],
                    mode=meta["mode"],
                    hardware=meta["hardware"],
                    experiment=v["experiment"],
                    exact=v["exact"],
                    matched=v["matched"],
                    status=v["status"],
                    verified=v["verified"],
                    stopped=v["stopped"],
                    available=v.get("available"),
                    noisePct=v.get("noisePct"),
                    false=v["false"],
                    hits=v["hits"],
                    truth=v["truth"],
                )
            )
        except KeyError, ValueError, TypeError, OSError:
            continue
    return sorted(out, key=lambda r: r["time"], reverse=True)


def history(room):
    path = folder_for(room)
    for name in RECORDS:
        safe(path, name)
    common = load(path, "PublicNetwork")
    require(common["room"] == room)
    events = lines(path, "Events")
    prediction = load(path, "Prediction")
    score = load(path, "Verification")
    decisions = lines(path, "Decisions")
    start = next(e for e in events if e["header"]["verb"] == "start")
    lock = next(e for e in events if e["header"]["verb"] == "lock")
    require(events[-1]["header"]["verb"] == "grade" and events[-1]["body"] == score)
    require(digest(canonical(prediction)) == lock["header"]["body"])
    trail = []
    for d, e in zip(decisions, (q for q in events if q["header"]["verb"] == "measure"), strict=True):
        require(digest(canonical(d)) == e["header"]["decision"])
        trail.append(dict(d, head=e["head"], at=e["header"]["time"]))
    return dict(
        common=common,
        state="revealed",
        head=events[-1]["head"],
        tip=events[-1],
        judge=prediction["judge"],
        profile=prediction["profile"],
        seal=prediction["first"],
        second=prediction["second"],
        start=start["header"]["time"],
        paused=False,
        count=len(trail),
        valueCount=prediction["readings"],
        request=None,
        prediction=canonical(prediction),
        verification=score,
        truth=load(path, "GroundTruth"),
        forecast=next((r for r in events if r["header"]["verb"] == "forecast"), None),
        runtime=prediction["isolation"],
        lock=lock,
        initial=start["body"]["initial"],
        report=decisions[-1]["result"],
        cursor=len(trail),
        trail=trail,
    )


def dependencies(mode, sparse):
    yield from files(selection="seven")
    yield "app/legacy/station_feed.py"
    modules = """six_repeat six_instrument model_instrument blind_engine blind_limits blind_judge blind_verify chamber lowbox receipts challenge_sensor city_plant weather outlook_packet"""
    if sparse:
        modules += """ sparse_plant telemetry local_hydraulics field_plant storage_wave city_rain
                   city_wave city_surface city_water city_native drain supply"""
        for lib in ("swmm5.dll", "epanet22.dll", "city.dll"):
            yield "runtime/native/" + lib
        yield "data/city/" + mode + "_spatial.npz"
        if mode == "drain":
            for k in ("basins", "terrain"):
                yield "data/city/" + k + ".npz"
    for name in modules.split():
        yield "app/" + name + ".py"
    for name in ("rain", "stations"):
        yield "data/" + name + ".json"
    yield "data/city/" + mode + ".json.gz"
    for name in ("BLACK-BOX.txt", "swmm.txt", "distributions.json", "wntr.txt"):
        yield "licenses/" + name
    for x in sorted((ROOT / "runtime/lib").glob("*.dist-info/licenses/**/LICENSE*")):
        if x.is_file():
            yield x.relative_to(ROOT).as_posix()
    for name in ("SOURCES.md", "CHALLENGE.md", "CHALLENGE.en.md"):
        if (ROOT / "docs" / name).is_file():
            yield "docs/" + name


def artifact(room, kind):
    require(kind in ("pdf", "zip"))
    path = folder_for(room)
    with MUTEX:
        out = path / ("Challenge." + kind)
        if out.exists():
            return safe(path, out.name)
        s = history(room)
        packet = (s.get("forecast") or {}).get("body", {})
        outlook = None
        if packet.get("status") == "ready":
            safe(path, "Forecast.json")
            outlook = load(path, "Forecast")
            require(digest(canonical(outlook)) == packet["summary"], "Forecast mismatch")
        temp = out.with_suffix("." + kind + ".part")
        require(not temp.is_symlink() and (not temp.exists() or temp.is_file()))
        if kind == "pdf":
            from blind_report import report

            temp.write_bytes(report(s, lines(path, "Events"), outlook))
        else:
            meta = s["common"]
            require(
                meta["observer"]
                in (
                    fingerprint(),
                    fingerprint(True),
                    fingerprint(selection=True),
                    fingerprint(selection="six"),
                    fingerprint(selection="seven"),
                ),
                "Use the matching observer release",
            )
            pdf = artifact(room, "pdf")
            with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=2) as z:
                z.writestr("Verify.bat", VERIFY.replace("\n", "\r\n"))
                z.writestr("READ-ME.txt", HELP)
                z.write(pdf, pdf.name)
                if outlook is not None:
                    z.write(safe(path, "Forecast.json"), "Forecast.json")
                for name in RECORDS:
                    z.write(safe(path, name), name)
                for key in sorted(set(dependencies(meta["mode"], meta["hardware"] == "sparse"))):
                    z.write(safe(ROOT, key), key)
        temp.replace(out)
        return out


def prepare(room):
    # Build the human report immediately. Assemble the large portable
    # distribution only on the first download to avoid N copies per event.
    def build():
        try:
            artifact(room, "pdf")
        except Exception:
            import traceback

            traceback.print_exc()

    threading.Thread(target=build, daemon=True, name="TIDE report").start()
