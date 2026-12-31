# ruff: noqa: E402
"""Run after node ui/bundle-blind.cjs --test. No judge vault, contacts or network."""

import sys
import json
import subprocess
import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from city_map import catalogue, PARAMS  # noqa: E402
from challenge_sensor import JudgeDevice
from six_instrument import active_packet as field_packet, read_six
from six_field import calibration as binary
from model_field import MAX_FIELD, unpack_field
from device_parity import hardware
from receipts import digest, canonical


def check():
    tmp = ROOT / ".work"
    tmp.mkdir(exist_ok=True)
    tables = []
    expected = []
    for mode in ("supply", "drain"):
        samples = []
        (tmp / (mode + "-sensors")).write_bytes(hardware(mode))
        (tmp / (mode + "-calib")).write_bytes(binary(mode))
        links = catalogue(mode)["links"]
        hardware_grid = (100, 99, 80, 50, 37, 10, 5, 1, 64, 20, 90, 8)
        bulletins = ("archive3", "archive", "gauge", "archive4")
        tests = hardware_grid + ((100, 37, 5, 90) if mode == "drain" else ())
        for j, pct in enumerate(tests):
            salt = digest(f"public-field-test:{mode}:{j}")
            noise = (100, 150, 200)[j % 3]
            rng = np.random.default_rng(9847731 + j)
            num = (0, 1, 2, 4, 12, 96)[j % 6]
            world = dict(
                sites=[
                    [
                        int(i),
                        int(rng.integers(1, 101)),
                        round(links[i]["x"] * 1e7),
                        round(links[i]["y"] * 1e7),
                    ]
                    for i in rng.choice(len(links), num, replace=False)
                ],
                weather=100,
                cells=[[1140400000, 224500000, 1220, 201]] if mode == "drain" else [],
            )
            tag = None
            if j >= len(hardware_grid):
                from weather import INDEX, freeze_bulletin

                tag = bulletins[j - len(hardware_grid)]
                world = dict(world, weather=0, cells=[], bulletin=freeze_bulletin(INDEX[tag]))
            if num == 96:
                world["sites"][0][1] = 100
                world["sites"][1][1] = 1
            meter = JudgeDevice(mode, world, salt, "adaptive", pct, noise)
            n = meter.plant.n
            live = np.ones(n, bool)
            if pct < 100:
                live[:] = False
                host = meter.plant.pairs[meter.online].ravel()
                live[host[host >= 0]] = True
            ids = sorted(
                rng.choice(
                    np.flatnonzero(live), min(MAX_FIELD, int(live.sum())), replace=False
                ).tolist()
            )
            offline = int(np.flatnonzero(~live)[0]) if pct < 100 else None
            if offline is not None:
                try:
                    field_packet(meter, [offline])
                except ValueError:
                    pass
                else:
                    raise ValueError("Offline channel")
            samples.append(
                dict(
                    ids=ids, offline=offline, pct=pct, noise=noise, world=world, salt=salt, source=tag
                )
            )
            converted = field_packet(meter, ids)
            unpack_field(mode, ids, converted)
            local = [q[0] for q in world["sites"]] + ids[:4]
            visits = [read_six(meter, dict(site=i, ask=[4]), 11 + j) for j, i in enumerate(local)]
            expected.append(
                dict(
                    mode=mode,
                    noise=noise,
                    pct=pct,
                    source=tag,
                    n=len(converted),
                    direct=len(visits),
                    directHash=digest(canonical(visits)),
                    hash=digest(canonical(converted)),
                )
            )
        tables.append(dict(mode=mode, q=PARAMS, tests=samples))
    (tmp / "six-tests.json").write_text(canonical(tables), encoding="utf8")
    actual = json.loads(subprocess.check_output(["node", "tools/six_check.cjs"], cwd=ROOT))
    for r, t in zip(expected, actual, strict=True):
        if r != t:
            raise AssertionError((r, t))
    print(len(actual), "hydraulic packets match", sum(r["n"] for r in actual), "integers")
    if "--reference" in sys.argv:
        sources = [
            "app/six_instrument.py",
            "app/six_probe.py",
            "app/six_field.py",
            "ui/sixField.js",
            "app/model_field.py",
            "ui/modelInstrument.js",
            "ui/blindDevice.js",
            "tools/six_check.cjs",
            "tools/six_parity.py",
        ]
        report = dict(rows=actual, sources={p: digest((ROOT / p).read_bytes()) for p in sources})
        dest = ROOT / "reports/autonomy/field-parity.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    check()
