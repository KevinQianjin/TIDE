"""Paired, world-level grading of the pre-registered V9 studies."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from collections import Counter,defaultdict
import json
import numpy as np
from receipts import require, canonical, digest
from nine_topology import sha
from nine_stages import PUBLIC, LOCK, NEEDS, CHUNK, SLICE, export, read, verify
from nine_contract import supplement


def records(name, deep):
    from nine_trials import configuration, check_block, check_tree, RUNS
    meta, blocks = configuration([name], check_tree(), CHUNK[name])
    folder = RUNS/meta["run"]
    require(read(folder/"recipe.json")==meta)
    ledger = read(folder/"complete.json")
    require(ledger["stamp"]==meta["stamp"] and ledger["run"]==meta["run"])
    require(set(ledger["blocks"])==set(blocks))
    require(ledger["cases"]==54*(SLICE[name][1]-SLICE[name][0]))
    for key, job in blocks.items():
        path = folder/(key+".jsonl.gz")
        head,rows = check_block(path,key,job,meta["stamp"],meta["public"],meta["control"],deep)
        require(ledger["blocks"][key] == dict(sha256=sha(path),seconds=head["seconds"],count=len(rows)))
        yield head,rows,sha(path)


def paired(matrix):
    """Draw complete paired worlds. An empty resample has undefined MAE."""
    a = np.asarray(matrix,dtype=float)
    denominator, total, local, field, nearest, mean = a.sum(axis=0)
    require(denominator>0)
    r = np.random.default_rng(98367092)
    batch = []
    for first in range(0,4096,64):
        draw = a[r.integers(len(a),size=(64,len(a)))].sum(axis=1)
        draw = draw[draw[:,0]>0]
        batch.extend((draw[:,3,None]-draw[:,[1,2,4]])/draw[:,0,None])
    limits = np.percentile(np.asarray(batch),[2.5,97.5],axis=0)
    f = lambda x:round(float(x)/denominator,7)
    return dict(n=int(denominator), reference=f(total), localMedian=f(local), jointMedian=f(field),
                nearest=f(nearest), conditionalMean=f(mean), pairedDelta=f(field-total), nonempty=len(batch),
                paired95=limits[:,0].round(7).tolist(), vsLocal95=limits[:,1].round(7).tolist(),
                vsNearest95=limits[:,2].round(7).tolist())


def report(stage, deep=True):
    require(stage in CHUNK)
    names=[stage]
    if stage != "fresh":
        while NEEDS[names[0]]:
            names.insert(0, NEEDS[names[0]])
    hashes=[]
    matrix=[]
    seen=set()
    totals=Counter()
    grouped=defaultdict(Counter)
    cells=Counter()
    profiles=0
    seconds=0.
    for name in names:
        for h,rows,stamp in records(name,deep):
            hashes.append(stamp)
            profiles+=len(h["proof"])
            seconds+=h["seconds"]
            for w in rows:
                require(w["identity"] not in seen)
                seen.add(w["identity"])
                cells[w["pct"],w["noise"],w["pattern"]]+=1
                r=w["arms"]["v8"]
                v=w["arms"]["v7"]
                require(not r["false"] and r["visits"]==v["visits"] and r["detected"]==v["detected"])
                d=supplement(r)
                targets=dict(zip(w["truth"],w["levels"],strict=True))
                recovered=set(w["missing"])&set(r["detected"])
                weak={i for i in w["missing"] if targets[i]<10}
                accu=np.zeros(6)
                candidates=d["contrast"]["candidates"]
                for item in d["severity"]:
                    k=item["link"]
                    require(k in recovered)
                    gold=targets[k]
                    value=float(item["measured"])
                    e=abs(item["estimate"]-gold)
                    accu += np.array([1,abs(value-gold),abs(item["localMedian"]-gold),e,
                                      abs(int(value+.5)-gold),abs(item["conditionalMean"]-gold)])
                    totals.update(fieldUse=int(item["fieldUsed"]),
                                  intervalCovers=int(item["interval"][0]<=gold<=item["interval"][1]),
                                  exactEstimate=int(e==0),exactNearest=int(int(value+.5)==gold),
                                  improved=int(e<abs(value-gold)), worse=int(e>abs(value-gold)))
                require(accu[0]==v["recovered"]==r["recovered"])
                matrix.append(accu)
                adv=d["priority"]
                totals.update(uncertifiedTop5=sum(i in targets for i in adv),
                              uncertifiedTop1=int(bool(adv) and adv[0] in targets),
                              formerTop1=int(bool(candidates) and candidates[0]["link"] in targets),
                              advice=len(adv))
                z=dict(cases=1, missing=len(w["missing"]), recovered=r["recovered"],
                       weak=len(weak), weakFound=len(weak&recovered), allFaults=len(targets), hits=r["hits"],
                       matched=int(r["matched"]), strict=int(r["exact"]), visits=r["visits"],
                       mobile=r["mobile"], falsePositives=r["false"], addedVisits=r["visits"]-v["visits"],
                       actions=r["steps"], channels=r["channels"], readings=r["readings"],
                       simulatedSeconds=r["seconds"], costCents=int(round(100*r["cost"])))
                totals.update(z)
                for label in (w["pattern"],"available-"+str(w["pct"]),"noise-"+str(w["noise"]),
                              "sites-"+str(min(4,len(targets)))):
                    grouped[label].update(z)
    require(len(cells)==54 and set(cells.values()) == {SLICE[stage][1]})
    require(totals["cases"]==54*SLICE[stage][1]==len(seen))
    result=paired(matrix) if totals["recovered"] else None
    go=bool(totals["fieldUse"] and result)
    if go and stage=="development":
        go=result["n"]>=12 and result["pairedDelta"]<=0
    if go and stage=="qualification":
        go=result["n"]>=40 and result["paired95"][1]<0 and result["jointMedian"]<result["localMedian"]
    if go and stage=="fresh":
        go=result["paired95"][1]<0
    return dict(schema=1, phase=stage, protocol=sha(LOCK), aggregate=digest(canonical(hashes)),
                closedProfiles=profiles, cumulativeStages=names, perCell=SLICE[stage][1],
                totals=totals, strata=dict(grouped), conditionalMAE=result,
                workerSeconds=round(seconds,3), go=bool(go), observationsAdded=0,
                recoveryImproved=False, exactItineraries=len(seen),
                note="Severity of already confirmed silent sites only. No extra diagnosis. "
                     "Screening is cumulative. Fresh is independent. Controls and original proofs retained.")


if __name__=="__main__":
    verify()
    stage=sys.argv[1]
    doc=report(stage)
    export(PUBLIC/(stage+".json"),doc)
    print(json.dumps({k:doc[k] for k in ("phase","totals","conditionalMAE","go","workerSeconds")}))
