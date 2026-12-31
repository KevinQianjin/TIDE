"""Versioned audit of the v7 ledger, retaining every v6 and v5 check."""

from collections import Counter
from pathlib import Path
import gzip
import json
import sys

import numpy as np
from receipts import require, digest, canonical
from city_map import arrays
from blind_judge import score
from model_field import FIELD
from hydraulic_rank import WIDTH
from six_field import ACTIVE

sys.path.insert(0, str(Path(__file__).resolve().parent))
import six_bench as studies  # noqa: E402
import six_protocol as protocol  # noqa: E402
import verify_selection as v5  # noqa: E402

SHARED = "channels cost confidence detected exact false hits mae matched maxVisits metres mobile readings recovered status steps visits".split()


def restore_v7(row, arm, network, meters, live):
    rec = row["arms"][arm]
    pred = rec["decision"]
    sel = pred["selection"]
    path = rec["plan"]
    checks = [i for i in path if i >= 0]
    mobile = [i for i in checks if not live[i]]
    require(mobile == rec["mobilePlan"] and len(mobile) == sel["extra"])
    require(
        sel["available"] == row["responders"]
        and sel["stations"] == meters
        and sel["links"] == network
    )
    require(sel["limit"] == 24 and sel["groups"] == sum(sel["experts"].values()))
    require(
        rec["lock"] == digest(canonical(dict(decision=pred, limitations=rec["reasons"]))),
        "Edited pre-grade result",
    )
    require(pred["actions"] == len(path) and pred["batches"] == len(rec["remote"]))
    require(pred["isolation"] == {}, "Numeric studies must not claim OS isolation")
    require(
        [x["i"] for x in pred["sites"]] == rec["detected"] and pred["readings"] == rec["readings"]
    )
    for key in ("visits", "status", "cost", "seconds", "confidence", "omitted", "unknown"):
        require(pred[key] == rec[key])
    if rec["status"] in ("located", "clear"):
        require(rec["confidence"] >= 0.95 and rec["omitted"] <= 0.005 and len(set(checks)) >= 2)
        require(not rec["detected"] or set(checks) - set(rec["detected"]))
        require(not rec["reasons"])
    else:
        require(rec["reasons"])
    if not row["pct"]:
        require(not rec["detected"] and not path and rec["reasons"] == [{"kind": "no-data"}])
    if 0 < row["pct"] < 100:
        require("coverage" in [r["kind"] for r in rec["reasons"]])
    require([i for i, z in rec["signal"]] == rec["detected"])
    counts = Counter(checks)
    for v in pred["sites"]:
        require(v["visits"] == counts[v["i"]] and len(v["point"]) == 2)
        require(np.isfinite(v["point"]).all() and 0 <= v["level"] <= 100)
    codes = rec["clocks"]
    require(len(codes) == len(checks) and set(codes) <= {0, 4} and codes.count(4) == rec["timed"])
    require("timed" not in sel or sel["timed"] == rec["timed"])
    if arm in ("v5", "v6fixed"):
        require(not any(codes))
    if arm != "v5":
        require(sel["generation"] == 7 and sel["extraTime"] == 0 and sel["extraCost"] == 0)
        require(all(0.999 <= q["p"] <= 1 for q in pred["sites"]))
        require(all(z >= 4.75 for _, z in rec["signal"]))
        require(sel["confirmed"] == len(pred["sites"]))
        if sel["belief"] is not None:
            est = sel["belief"]
            require(0 <= est["low"] <= est["high"] <= network and 0 <= est["excluded"] <= 0.005)
            require(
                est["scope"] == ("responding-plus-confirmed" if row["pct"] < 100 else "responding")
            )
    # The newer acquisition is permitted to change the stimulus, never
    # the number of channels, number of epochs, unit price or visit limit.
    expect_active = 0 < row["pct"] < 100 and arm == "v7"
    require(path.count(ACTIVE) == int(expect_active))
    require(path.count(FIELD) + path.count(ACTIVE) <= 1)
    if expect_active:
        require(sel["channel"] == "pulse" and sel["graphUsed"] and sel["telemetry"] > 0)
        require(len(set(mobile)) <= sel["newLimit"] == 24)
        require(all(t == 4 for i, t in zip(checks, codes, strict=True) if not live[i]))

    def oldtag(site):
        return FIELD if site == ACTIVE else site

    ledger = []
    reads = (10 if row["mode"] == "drain" else 7) * len(checks)
    for (site, k, nr), width in zip(rec["remote"], rec["shape"], strict=True):
        require(0 < nr <= width)
        if site in (ACTIVE, FIELD):
            require(width == k * WIDTH and nr == 3 * k + 2 * sel["epochs"])
        if site in (-2, -3):
            require(nr == width == k * 3)
        if site == -1:
            require(nr == width - (k + 1 if k < meters else 0))
        ledger.append([oldtag(site), width, k])
        reads += nr
    require(reads == rec["readings"])
    mobile_hits = [(i, t) for t, i in rec["foundAt"]]
    require(len(set(i for i, t in mobile_hits)) == len(mobile_hits))
    converted = dict(
        rec,
        planned=[oldtag(i) for i in path],
        fieldVisits=mobile,
        checked=sel.get("checked", 0),
        fixedAt=sorted(mobile_hits),
        trials=sel.get("repeatBatches", 0),
        repeats=sel.get("repeatStations", 0),
        groups=sel["experts"],
        assigned=sel["assignment"],
        time=rec["seconds"],
        masked=rec["unknown"],
        distinct=sel["epochs"],
        hydraulic=sel["telemetry"],
        channelLedger=ledger,
    )
    # No relaxed verifier fork. Normalize the remote operation ID only,
    # after validating actual operation, shape and distinct sample count.
    v5.validate_trial(dict(row, arms={arm: converted}), arm, network, meters)
    return converted



def invariant():
    """This adapter changes only the version assertion and active arm name."""
    import inspect
    from six_validate import restore_v5_shape
    before = inspect.getsource(restore_v5_shape)
    after = inspect.getsource(restore_v7)
    expected = (before.replace("def restore_v5_shape(", "def restore_v7(")
               .replace('sel["generation"] == 6', 'sel["generation"] == 7')
               .replace('arm in ("v6", "pulseFrozen")', 'arm == "v7"'))
    require(expected == after, "Legacy grade checks changed")


def isolated(p, plan):
    require(p["controller"]==plan["seal"]["worker" if p["arm"]=="v7" else "control"])
    require(p["public"]==plan["seal"]["public"])
    require(p["jobLimit"]==1 and p["capabilities"]==0 and not p["packageOptOut"])
    require(p["files"]>0 and p["cases"]>0)
    for field in ("appContainer","outsideDenied","networkDenied","writeDenied","cleanExit","profileRemoved"):
        require(p[field] is True, "Failure of isolation or shutdown")


def filter_arm(a):
    return {f:a[f] for f in (
        "hits","recovered","false","visits","mobile","steps","maxVisits","channels","cost",
        "matched","exact","status","confidence","foundAt","detected","plan","remote","seconds",
        "readings","clocks","mobilePlan","mae","metres","signal","unknown","timed")}


def history(base, suite):
    old={}
    with gzip.open(base/(suite+".jsonl.gz"),"rb") as logs:
        for blob in logs:
            r=json.loads(blob)
            k=r["identity"]
            require(k not in old)
            old[k]=(filter_arm(r["arms"]["v6"]),r["survey"])
    return old


def assess(name, plan, folder=None):
    """Independent, streaming verification; paired summaries are generated later."""
    from seven_protocol import BASE, OUT, SIZES
    from six_validate import restore_v5_shape
    invariant()
    test=plan["tests"][name]
    source=OUT if folder is None else folder
    detail=json.loads((source/(name+".json")).read_bytes())
    ledger=source/(name+".jsonl.gz")
    require(detail["name"]==name and detail["arms"]==test["arms"])
    require(detail["sha256"]==digest(ledger.read_bytes()))
    if folder is None:
        require(detail["protocol"]==digest((OUT/"protocol.json").read_bytes()))
    jobs=studies.jobs(test["suite"],test["seed"],test["repeat"])
    if name=="sample":
        jobs=[c for c in jobs if c["pct"] in (0,10,37,75,100) and c["j"]<4]
    cases={digest(canonical(c)):c for c in jobs}
    require(len(jobs)==len(cases)==detail["conditions"] and detail["runs"]==len(jobs)*len(test["arms"]))
    check=Counter()
    for p in detail["proof"]:
        isolated(p,plan)
        check[(p["mode"],p["arm"])]+=p["cases"]
    expected=Counter((r["mode"],arm) for r in jobs for arm in test["arms"])
    require(check==expected,"Missing or extra isolation receipts")
    old=history(BASE,name) if name in SIZES else {}
    if name in SIZES:
        require(cases.keys()==old.keys())
    result=[]
    with gzip.open(ledger,"rb") as stream:
        for blob in stream:
            r=json.loads(blob)
            key=r["identity"]
            c=cases.pop(key)
            require(all(r[k]==c[k] for k in ("j","mode","pattern","noise","pct","suite")))
            m=r["mode"]
            n=len(arrays(m)["a"])
            k=len(arrays(m+"_survey")["pairs"])
            truth=c["world"]["sites"]
            require(r["truth"]==[q[0] for q in truth] and r["levels"]==[q[1] for q in truth])
            require(r["responders"]==(k*c["pct"]+50)//100)
            live=v5.responding(c,r["responders"])
            require(r["response"]==int(live.sum()))
            require(r["missing"]==[q[0] for q in truth if not live[q[0]]])
            require(sorted(r["arms"])==sorted(test["arms"])==sorted(r["isolation"]))
            for h in r["survey"].values():
                v5.hexd(h)
            for arm,a in r["arms"].items():
                require(r["isolation"][arm]==plan["seal"]["worker" if arm=="v7" else "control"])
                if arm=="v7":
                    restore_v7(r,arm,n,k,live)
                else:
                    restore_v5_shape(r,arm,n,k,live)
                check_grade=score(m,a["decision"],c["world"])
                require(all(a[q]==check_grade[q] for q in ("exact","matched","hits","false")))
                require(a["mae"]==check_grade["severityMAE"] and a["metres"]==check_grade["distanceMAE"])
                require(a["seconds"]==sum(360 if i in (ACTIVE,FIELD) else 10 if i<0 else 12 for i in a["plan"]))
                require(all(a["mobilePlan"][j-1]==i for j,i in a["foundAt"]))
                require(not any(live[i] for i in a["mobilePlan"]))
                if r["pct"]==0:
                    require(not a["detected"] and a["steps"]==a["cost"]==0)
                if arm=="v7" and 0<r["pct"]<100:
                    telemetry=a["decision"]["selection"]["observability"]
                    require(telemetry["measured"]==a["decision"]["selection"]["telemetry"])
                    if m=="drain":
                        require(telemetry["unseen"]==n-r["response"]==
                                sum(telemetry[x] for x in ("disconnected","belowMap","outsidePanel","potential")))
            if name in SIZES:
                base, survey=old.pop(key)
                require(all(survey.get(op)==sha for op,sha in r["survey"].items()),"Changed readings")
                if 0<r["pct"]<100:
                    require("-7" in r["survey"])
            else:
                base=filter_arm(r["arms"]["v6"])
            new=filter_arm(r["arms"]["v7"])
            require(new["remote"]==base["remote"] and new["channels"]==base["channels"])
            require(new["visits"]-new["mobile"]==base["visits"]-base["mobile"])
            def mandatory(a):
                return a["plan"][:-a["mobile"]] if a["mobile"] else a["plan"]
            require(mandatory(new)==mandatory(base),"Initial survey or mandatory visit mismatch")
            if m=="drain" and 0<r["pct"]<100:
                from seven_guard_check import compare
                compare(base,new,r["arms"]["v7"]["decision"]["selection"]["reservedVisits"])
            if not 0<r["pct"]<100:
                require(new==base,"Changed full-coverage or empty-coverage result")
            for a in (base,new):
                for tag in ("remote","plan","clocks","signal","mobilePlan"):
                    a.pop(tag)
            result.append(dict(mode=m,j=r["j"],pct=r["pct"],pattern=r["pattern"],noise=r["noise"],
                               truth=r["truth"],levels=r["levels"],missing=r["missing"],
                               v6=base,v7=new,identity=key))
    require(not cases and not old)
    print("Verified",name,len(result),"paired conditions",detail["runs"],"isolated policy runs",flush=True)
    return result
