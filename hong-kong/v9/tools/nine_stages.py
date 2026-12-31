"""Sealed stage protocol. Only the host loads this file or knows the draws."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from eight_boot import ROOT, STUDY
from collections import defaultdict
from datetime import datetime, timezone
import secrets
import json
import numpy as np
from receipts import require, canonical, digest
from six_bench import jobs
from nine_topology import sha
from nine_wall import tree
from nine_contract import audit
from eight_contract import isolation
import chamber

PRIVATE = STUDY/"v9"
PUBLIC = ROOT/"reports/v9"
LOCK = PUBLIC/"locked.json"
DRAWS = PRIVATE/"commission.json"
CHUNK = {"screen":9, "development":18, "qualification":18, "fresh":36}
SLICE = {"screen": (0,1), "development":(1,4), "qualification":(4,8), "fresh":(0,64)}
NEEDS = {"screen":None, "development":"screen", "qualification":"development","fresh":"qualification"}
GOALS = {"silent":[12,15,20],"overall":[50,52,55],"cluster":[1,2,5],
         "scattered":[23,28,35],"weak":[1,3,5],"matched":[39,42,45]}


def read(p):
    return json.loads(p.read_bytes())


def export(p, value):
    encoded = json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n"
    if p.exists():
        require(json.loads(encoded) == read(p),"Changed record "+p.name)
    else:
        with p.open("x",encoding="utf8", newline="\n") as f:
            f.write(encoded)


def definition():
    from nine_trials import code_hash
    _, manifest, identity, _, code = tree()
    return dict(version=9, observer=code, manifest=digest(canonical(manifest)),
        control=chamber.fingerprint(selection="seven"), runner=code_hash(),
        baseline="V7 itinerary and V8-M direct proofs, grades and protected location estimator",
        targets=GOALS, allocation=SLICE, chunk=CHUNK, bootstrap=4096,
        field="54 strata, equal proportions. No issue metadata enters inference. V8 IPC slot runs V9.",
        freezing="Precommit the observer and endpoints before drawing a private random schedule. "
                 "One paired signed-numeric trial per world. Screening cohorts never enter fresh results.",
        primary="All original recovery metrics retained with all misses and unknowns. "
                "No change to search is promoted: available information cannot justify a target-scale gain.",
        secondary="Absolute severity error per already confirmed silent link, conditional median using the "
                  "existing local and field likelihoods versus the locked direct mean. Also report the local-only "
                  "median, nearest integer and the remaining uncertified hypotheses without diagnosis credit.",
        invariants="Pass unmodified V8-M contracts. Identical plans, clocks, cost, channels, times, "
                   "readings and direct results in each paired world. No false positive, host veto, "
                   "lost confirmation, changed proof or new diagnosis in an unobservable component.",
        stop={"screen":"54, all contracts, some field updates and zero false positives",
              "development":"216 cumulative, at least 12 silent confirmations, no worse observed absolute error",
              "qualification":"432 cumulative, >=40 silent confirmations and a negative upper paired "
                             "95% bound on delta MAE vs original, point estimate also below local median",
              "fresh":"Only after qualification. Separate 3456 paired partial-drainage worlds. "
                      "Require negative upper paired 95% bound against original to enable a conditional estimator. "
                      "Never promote a change in the recovered set on the basis of estimation gains."},
        frozen={p:sha(ROOT/p) for p in (
            "app/six_instrument.py","app/challenge_sensor.py","app/blind_engine.py",
            "app/blind_judge.py","app/lowbox.py","app/eight_metric.py","app/seven_release.py",
            "tools/eight_metric_contract.py","tools/nine_smoke.py","tools/nine_design.py",
            "tools/nine_topology.py","reports/v9/topology.json","reports/v9/contrast.json")})


def freeze():
    from nine_smoke import control
    if LOCK.exists() or DRAWS.exists():
        raise FileExistsError("Refusing to replace a committed schedule.")
    statement = definition()
    pilot = PRIVATE/("nine-pilot-"+tree()[2][:12]+".json")
    doc = read(pilot)
    for case,row in zip(control(),doc["tests"],strict=True):
        audit(case,row)
    public = dict(public=statement["manifest"],files=len(tree()[1]),code=statement["observer"])
    for i,(mode,n) in enumerate([("drain",6),("supply",1)]):
        isolation(doc["proof"][2*i:2*i+2],public,["v7","v8"],n,mode,statement["control"])
    export(LOCK, dict(statement, pilot=sha(pilot), locked=datetime.now(timezone.utc).isoformat()))
    export(DRAWS, dict(registration=sha(LOCK), seed=secrets.randbits(62),
                       drawn=datetime.now(timezone.utc).isoformat()))
    export(PUBLIC/"commitment.json", dict(registration=sha(LOCK),sealed=sha(DRAWS)))


def verify():
    doc = read(LOCK)
    d = definition()
    require(all(doc[k] == json.loads(canonical(v)) for k,v in d.items()), "Frozen algorithm changed")
    require(doc["pilot"] == sha(PRIVATE/("nine-pilot-"+tree()[2][:12]+".json")))
    require(read(PUBLIC/"commitment.json")==dict(registration=sha(LOCK),sealed=sha(DRAWS)))
    require(read(DRAWS)["registration"] == sha(LOCK) and read(DRAWS)["drawn"] >= doc["locked"])


def release():
    require(read(PUBLIC/"qualification.json")["go"])
    path = PRIVATE/"fresh-draw.json"
    if not path.exists():
        seed = secrets.randbits(62)
        require(seed != read(DRAWS)["seed"])
        export(path, dict(registration=sha(LOCK), seed=seed, gate=sha(PUBLIC/"qualification.json"),
                          drawn=datetime.now(timezone.utc).isoformat()))
        export(PUBLIC/"fresh-commitment.json",dict(sealed=sha(path),gate=sha(PUBLIC/"qualification.json")))
    require(sha(path)==read(PUBLIC/"fresh-commitment.json")["sealed"])
    require(read(path)["gate"]==sha(PUBLIC/"qualification.json"))


def permit(names):
    require(len(names) == 1 and names[0] in CHUNK)
    verify()
    stage = names[0]
    prior = NEEDS[stage]
    if prior:
        from nine_score import report
        expected = report(prior, deep=False)
        require(read(PUBLIC/(prior+".json")) == expected and expected["go"], "Feasibility gate closed")
    if stage == "fresh":
        release()


def schedule(stage):
    fresh = stage == "fresh"
    draw = PRIVATE/"fresh-draw.json" if fresh else DRAWS
    return dict(stage=stage, suite="network", arms=["v7","v8"], repeat=48 if fresh else 6,
                seed=read(draw)["seed"], lock=sha(LOCK), stream="partial")


def parts(settings, chunk):
    output = {}
    for name, spec in settings.items():
        cells = defaultdict(list)
        for c in jobs("network",spec["seed"],spec["repeat"]):
            if c["mode"] == "drain" and 0 < c["pct"] < 100:
                cells[(c["pct"],c["pattern"],c["noise"])].append(c)
        require(len(cells)==54 and {len(c) for c in cells.values()}=={64 if name=="fresh" else 8})
        rand = np.random.default_rng(988722)
        lo,hi = SLICE[name]
        chosen = []
        for k in sorted(cells):
            rand.shuffle(cells[k])
            chosen.extend(cells[k][lo:hi])
        rand.shuffle(chosen)
        require(len(chosen) == len({digest(canonical(c)) for c in chosen}) == 54*(hi-lo))
        for k in range(0,len(chosen),chunk):
            output[name+"-%04d"%k] = dict(suite="network",arm=spec["arms"],name=name,
                                          mode="drain",items=chosen[k:k+chunk])
    return output


if __name__=="__main__":
    if "--freeze" in sys.argv:
        freeze()
    verify()
    print("Verified frozen public observer",read(LOCK)["observer"],"protocol",sha(LOCK))
