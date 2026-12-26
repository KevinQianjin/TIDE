"""Cross-language parity of every integer in a controlled two-epoch challenge."""

import sys
import subprocess
import struct
import json
from common import ROOT
from city_map import arrays, PARAMS, catalogue
from challenge_sensor import JudgeDevice
from receipts import canonical, digest, verify, require, statement


def hardware(mode):
    d = arrays(mode + "_survey")
    return (
        struct.pack("<II", len(d["scale"]), len(d["pairs"]))
        + d["pairs"].astype("<i4").tobytes()
        + d["scale"].astype("<f8").tobytes()
        + d["mid"].astype("<f8").tobytes()
    )


def main():
    folder = ROOT / ".work"
    cases = []
    for m in ("supply", "drain"):
        (folder / (m + "-instrument")).write_bytes(hardware(m))
        links = catalogue(m)["links"]
        world = dict(
            sites=[
                [i, level, round(links[i]["x"] * 1e7), round(links[i]["y"] * 1e7)]
                for i, level in [(19, 1), (6718, 25), (552, 87), (49841, 100)]
            ],
            weather=100,
            cells=[[1140400000, 224500000, 1220, 201]] if m == "drain" else [],
        )
        obs = []
        for index, (site, ask) in enumerate(
            [
                (-1, []),
                (-5, []),
                (-2, list(range(13000))),
                (-3, [[19, 1], [20, 2], [72, 0]]),
                (19, []),
                (50, []),
                (49841, []),
                (17, []),
            ]
        ):
            salt = digest(f"browser-meter-{m}-{index}")
            req = dict(site=site, ask=ask)
            values = JudgeDevice(m, world, salt, "adaptive").read(req, index)
            obs.append(
                dict(world=world, salt=salt, index=index, req=req, expected=digest(canonical(values)))
            )
        for pct in (0, 1, 8, 25, 37, 50, 75, 99):
            salt = digest(f"browser-mask-{m}-{pct}")
            driver = JudgeDevice(m, world, salt, "adaptive", pct)
            actions = [dict(site=-1, ask=[])]
            if pct:
                actions += [
                    dict(site=-2, ask=driver.online[:14].tolist()),
                    dict(site=-3, ask=[[int(i), 2] for i in driver.online[:3]]),
                    dict(site=19, ask=[]),
                ]
            for index, req in enumerate(actions):
                values = driver.read(req, index)
                obs.append(
                    dict(
                        world=world,
                        salt=salt,
                        index=index,
                        req=req,
                        available=pct,
                        expected=digest(canonical(values)),
                    )
                )
        if m == "drain":
            from weather import INDEX, freeze_bulletin

            for tag, pct in (("archive3", 100), ("archive", 37), ("gauge", 100), ("archive4", 99)):
                scene = dict(world, weather=0, cells=[], bulletin=freeze_bulletin(INDEX[tag]))
                salt = digest("hko-meter-" + tag)
                sensor = JudgeDevice(m, scene, salt, "adaptive", pct)
                for index, site in enumerate((-1, 19, 6718, 49841)):
                    req = dict(site=site, ask=[])
                    values = sensor.read(req, index)
                    obs.append(
                        dict(
                            world=scene,
                            salt=salt,
                            index=index,
                            req=req,
                            available=pct,
                            expected=digest(canonical(values)),
                        )
                    )
        for factor in (150, 200):
            for pct in (1, 37, 100):
                salt = digest(f"browser-noise-{m}-{pct}")
                sensor = JudgeDevice(m, world, salt, "adaptive", pct, factor)
                ids = list(range(20)) if pct == 100 else sensor.online[:20].tolist()
                for index, (site, ask) in enumerate(
                    [(-1, []), (-2, ids), (-3, [[i, 2] for i in ids]), (19, []), (49841, [])]
                ):
                    req = dict(site=site, ask=ask)
                    values = sensor.read(req, index)
                    obs.append(
                        dict(
                            world=world,
                            salt=salt,
                            index=index,
                            req=req,
                            available=pct,
                            noisePct=factor,
                            expected=digest(canonical(values)),
                        )
                    )
        cases.append(dict(mode=m, proj=PARAMS, observations=obs, room="a" * 32, head="0" * 64))
    (folder / "devices.json").write_text(canonical(cases), encoding="utf8")
    data = json.loads(subprocess.check_output(["node", "tools/device_check.cjs"], cwd=ROOT))
    for c, r in zip(cases, data, strict=True):
        require(r["mode"] == c["mode"])
        verify(
            r["public"], statement(c["room"], "measure", c["head"], digest("[1,2,3]")), r["signature"]
        )
        print(c["mode"], r["count"], r["stress"], "identical integers. Browser signature verified.")
    if "--reference" in sys.argv:
        (ROOT / "reports/adaptive/browser-parity.json").write_text(
            json.dumps(
                dict(
                    implementation=digest((ROOT / "ui/blindDevice.js").read_bytes()),
                    independent=digest((ROOT / "app/challenge_sensor.py").read_bytes()),
                    matched={r["mode"]: r["count"] for r in data},
                    stress={r["mode"]: r["stress"] for r in data},
                    percentages=[0, 1, 8, 25, 37, 50, 75, 99, 100],
                    bulletins=["archive3", "archive", "gauge", "archive4"],
                    publicSignatures=data,
                ),
                indent=2,
            )
            + "\n"
        )


if __name__ == "__main__":
    main()
