"""Freeze all policies before generating the independent paired study.

The numeric study is separate from signed, OS-isolated live challenges.
Use a fresh output tree for a new study, never replace a protocol in place.
"""

from datetime import datetime, timezone
import sys
from pathlib import Path
import json
import secrets

from common import ROOT
from chamber import fingerprint
from receipts import digest, require

sys.path.insert(0, str(Path(__file__).resolve().parent))
import six_bench as study  # noqa: E402

BASE = ROOT / "reports/selection"
OUT = ROOT / "reports/autonomy"
COMMITTED = {"regression": "stress", "placed": "network", "layout": "layout", "capacity": "capacity"}
SIZES = {
    "regression": 64,
    "placed": 24,
    "layout": 16,
    "capacity": 8,
    "network": 24,
    "stress": 512,
    "correlated": 128,
}
GOALS = {
    "stress": {
        "supply": {"100": 0.999, "150": 0.99, "200": 0.98},
        "drain": {"100": 0.999, "150": 0.99, "200": 0.95},
    },
    "partial": "No lower point recall than v5 on each network. Report both cost and recall at common mobile caps.",
    "noReadings": "No positive, visit, successful grade or hydraulic forecast.",
    "guard": "No posterior or graph shortcut. An uncertain or partial result counts as a strict failure.",
}
FIXED = dict(
    actions=204,
    visits=3,
    mobile=24,
    stationPrice=3.6,
    visitPrice=4.6,
    panel=16384,
    local=3,
    seconds=12,
    surveySeconds=10,
    fieldSeconds=360,
    extraPulses=2,
    pulseChannels=64,
    noise=[100, 150, 200],
    percent=[0, 1, 5, 10, 20, 37, 50, 75, 90, 99, 100],
    sizes=[0, 1, 2, 3, 4, 6, 9, 12],
    capacity=96,
    confidence=0.95,
    omission=0.005,
    localProbability=0.999,
    contrast=4.75,
)
ANALYSIS = dict(
    bootstrap=4096,
    bootstrapSeed=914614,
    unit="Independent synthetic case, keeping all local decisions together. Pair all arms within a case.",
    strict="Exact set and located or clear as appropriate with valid readings. No partial successes.",
    hidden="Micro-average among faults in unresponsive pairs, 1-99 percent grid only.",
    pointBands=[1, 5, 10, 15, 35, 101],
    setBands=[1, 5, 10, 15, 101],
    supply="Virtual commissioning over proxy pipes. No utility telemetry.",
    drainage="Public geometry, synthetic apparatus, synthetic faults and water physics.",
    clocks="Control 3,6,10 s vs prospective 8,9,10 s. Same draws, channel count, quantisation and price.",
    panel="Equal size and samples. Active uses a different public excitation. Hardware equivalence is not inferred.",
    stop="1536 independent offline paths per network. All repeats count. Only acquisition can stop early, no changes to the verdict.",
    acquisition="The frozen comparison uses the same new panel and shortlist with the v5 learned head. It is not the entire v5 policy.",
    correlated="Supplemental 2x with temporal covariance 0.65I + 0.35 exp(-abs(t_i-t_j)/3); not pooled.",
    qualification="Fresh numeric trials never substitute for signed Windows AppContainer tests.",
)
ORIGINAL = "ee9ada4704e3341d163092e609a5732803c95cb30fc8c10204d8d8d852670fdd"


def training_hashes():
    paths = [
        "tools/train_six.py",
        "tools/six_dispatch.py",
        "tools/six_examples.py",
        "tools/build_six_field.py",
        "tools/check_six_field.py",
        "tools/six_parity.py",
    ]
    paths.extend(f"reports/autonomy/{mode}-training.json" for mode in study.bench.NETWORKS)
    paths.extend(
        f"reports/autonomy/{mode}-dispatch.{suffix}"
        for mode in study.bench.NETWORKS
        for suffix in ("json", "jsonl.gz")
    )
    return {p: digest((ROOT / p).read_bytes()) for p in paths}


def excluded():
    seeds = set()
    for mode in study.bench.NETWORKS:
        from six_dispatch import SEED, COUNT

        cal = json.loads((OUT / (mode + "-dispatch.json")).read_bytes())
        require(cal["scores"]["seed"] == SEED and cal["scores"]["episodes"] == COUNT)
        seeds.add(SEED)
        t = json.loads((OUT / (mode + "-training.json")).read_bytes())
        require(
            t["sha256"] == digest((ROOT / "data/autonomy" / (mode + "-attention.npz")).read_bytes())
        )
        require([a["scenes"] for a in t["generation"]] == [4096, 768, 1536])
        for row in t["generation"]:
            for name, sha in row["sources"].items():
                require(digest((ROOT / name).read_bytes()) == sha, "Changed generation input " + name)
            seeds.add(row["seed"])
        seeds.add(t["seed"])
    return seeds | {
        75742583,
        52371995,
        39615682,
        1402272329,
        3912671837,
        64517932,
        8621911,
        96032185,
        16472977,
        28370047,
        1785341335,
        703614,
    }


def validate(p):
    require(
        p["version"] == 6
        and p["settings"] == FIXED
        and p["analysis"] == ANALYSIS
        and p["targets"] == GOALS
        and p["repeatController"] == digest((ROOT / "app/six_repeat.py").read_bytes())
    )
    require(
        p["code"] == fingerprint(selection="six") and p["baseline"] == fingerprint(selection=True)
    )
    require(p["sources"] == study.sources() and p["training"] == training_hashes())
    require(p["original"] == ORIGINAL)
    old = json.loads((BASE / "protocol.json").read_bytes())
    require(old["code"] == p["baseline"])
    require(set(p["tests"]) == set(SIZES) == set(study.ARMS))
    reserved = excluded()
    for name, test in p["tests"].items():
        require(test["arms"] == list(study.ARMS[name]) and test["repeat"] == SIZES[name])
        require(test["seed"] not in reserved)
        reserved.add(test["seed"])
        if name in COMMITTED:
            legacy = COMMITTED[name]
            require(test["seed"] == old["seeds"][legacy] and test["repeat"] == old["repeats"][legacy])
        else:
            require(test["seed"] not in old["seeds"].values())
    require(int(p["tests"]["stress"]["repeat"]) * len(study.bench.COUNTS) >= 4096)
    return p


def freeze():
    old = json.loads((BASE / "protocol.json").read_bytes())
    trials = {}
    for name, size in SIZES.items():
        seed = old["seeds"][COMMITTED[name]] if name in COMMITTED else secrets.randbits(32)
        trials[name] = dict(seed=seed, repeat=size, arms=list(study.ARMS[name]))
    p = dict(
        version=6,
        utc=datetime.now(timezone.utc).isoformat(),
        code=fingerprint(selection="six"),
        baseline=fingerprint(selection=True),
        original=ORIGINAL,
        settings=FIXED,
        analysis=ANALYSIS,
        targets=GOALS,
        repeatController=digest((ROOT / "app/six_repeat.py").read_bytes()),
        tests=trials,
        sources=study.sources(),
        training=training_hashes(),
    )
    validate(p)
    require(not any((OUT / (suite + ".jsonl.gz")).exists() for suite in trials))
    with (OUT / "protocol.json").open("x", encoding="utf8", newline="\n") as out:
        out.write(json.dumps(p, indent=2) + "\n")
    print("Protocol", digest((OUT / "protocol.json").read_bytes()), p["code"], flush=True)


if __name__ == "__main__":
    freeze()
