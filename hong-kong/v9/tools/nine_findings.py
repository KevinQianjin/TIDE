"""Post-opening coverage, feasibility and uncertainty on independent worlds.

Only the referee imports this module. It cannot influence an inspection.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collections import Counter,defaultdict
import numpy as np
from nine_stages import PUBLIC,LOCK,verify,read,export,CHUNK,parts,schedule
from nine_score import report,records
from receipts import require,digest,canonical
from nine_contract import supplement
from seven_inverse import components
from eight_contract import context
from nine_topology import sha

RATES={
    "silent":("recovered","missing"),
    "overall":("hits","total"),
    "weak":("weakFound","weak"),
    "dark":("dark","missing"),
    "matched":("match","cases"),
    "strict":("exact","cases"),
    "matchedWithFaults":("faultMatch","faultCases"),
    "linkedRecovery":("recovered","linked"),
    "visits":("visits","cases"),
    "mobile":("mobile","cases"),
    "silentInTop5":("inTop5","unconfirmed"),
}


def ratios(entries,seed=5312136):
    """Descriptive 95% percentile intervals from 4096 whole-world draws.

    Do not apply the bootstrap to a constant statistic at the boundary.
    Neither a zero empirical error nor a CI is a safety certification.
    """
    fields=list(dict.fromkeys(v for pair in RATES.values() for v in pair))
    a=np.array([[v[x] for x in fields] for v in entries],dtype=np.int32)
    rng=np.random.default_rng(seed)
    samples=np.empty((4096,len(fields)),dtype=np.int64)
    for i in range(0,len(samples),64):
        ix=rng.integers(len(a),size=(64,len(a)))
        samples[i:i+64]=a[ix].sum(axis=1)
    ret={}
    for name,(x,y) in RATES.items():
        i,j=fields.index(x),fields.index(y)
        k,n=int(a[:,i].sum()),int(a[:,j].sum())
        if not n:
            continue
        rate=k/n
        good=samples[:,j]>0
        band=None
        if np.any(a[:,i]*n!=a[:,j]*k):
            band=np.percentile(samples[good,i]/samples[good,j],[2.5,97.5]).round(7).tolist()
        ret[name]=dict(numerator=k,denominator=n,ratio=round(rate,7),pairedWorld95=band)
    return ret


def index(stage):
    out={}
    for block in parts({stage:schedule(stage)},CHUNK[stage]).values():
        for case in block["items"]:
            h=digest(canonical(case))
            require(h not in out)
            out[h]=case
    return out


def need(total,pct):
    return (total*pct+99)//100


def evaluate():
    verify()
    data=read(PUBLIC/"fresh.json")
    require(data==report("fresh",deep=True),"Unverified final results")
    targets=read(LOCK)["targets"]
    shown=set()
    prior=set()
    for stage in ("screen","development","qualification"):
        vals=index(stage)
        require(not (prior & vals.keys()))
        prior.update(vals)
    bank=index("fresh")
    require(len(prior)==432 and len(bank)==3456 and not (prior & bank.keys()))
    group=components()
    samples=defaultdict(list)
    status=Counter()
    world_labels=defaultdict(set)
    for _,block,_ in records("fresh",deep=False):
        for row in block:
            key=row["identity"]
            require(key not in shown)
            shown.add(key)
            _,_,live=context(bank[key],row)
            a=row["arms"]["v8"]
            v=row["arms"]["v7"]
            status[a["status"]]+=1
            flags=np.bincount(group,weights=live)>0
            lost=set(row["missing"])
            levels=dict(zip(row["truth"],row["levels"],strict=True))
            dark={i for i in lost if not flags[group[i]]}
            linked=lost-dark
            found=lost.intersection(a["detected"])
            low={i for i in lost if levels[i]<=9}
            limit=a["decision"]["selection"]["reservedVisits"]
            budget=a["mobile"]-limit
            base=sum(when<=limit for when,_ in a["foundAt"])
            require(0<=budget<=a["mobile"]<=24 and base<=len(found))
            require(found<=linked and len(found)==a["recovered"] and not a["false"])
            require(all(flags[group[i]] for i in a["mobilePlan"]))
            direct=a["hits"]-len(found)
            # A functioning station does not guarantee a confirmed blockage.
            responding=len(levels)-len(lost)
            require(0<=direct<=responding)
            require(not (set(supplement(a)["priority"])&found))
            counts=dict(cases=1,total=len(levels),direct=direct,responding=responding,directMissed=responding-direct,
                missing=len(lost),dark=len(dark),linked=len(linked),
                recovered=len(found),unconfirmed=len(lost-found),hits=a["hits"],weak=len(low),weakFound=len(found&low),
                visits=a["visits"],mobile=a["mobile"],reserved=limit,suffix=budget,prefixFound=base,
                linkedWithNoVisits=int(a["mobile"]==0)*len(linked),
                linkedUnconfirmedNoSuffix=int(budget==0)*len(linked-found),
                paidMobileIdeal=min(len(linked),a["mobile"]),protectedIdeal=base+min(len(linked)-base,budget),
                match=int(a["matched"]),exact=int(a["exact"]),faultCases=int(bool(levels)),
                faultMatch=int(a["matched"] and bool(levels)),inTop5=len(set(supplement(a)["priority"])&lost),
                falsePositives=a["false"],changedPlans=int(v["plan"]!=a["plan"]),
                addedVisits=a["visits"]-v["visits"],addedMobile=a["mobile"]-v["mobile"],
                addedReadings=a["readings"]-v["readings"],addedSeconds=a["seconds"]-v["seconds"],
                addedChannels=a["channels"]-v["channels"],costDeltaCents=int(round(100*(a["cost"]-v["cost"]))))
            for label in ("all",row["pattern"],"sites-"+str(min(4,len(levels))),
                          "noise-"+str(row["noise"]),"available-"+str(row["pct"])):
                samples[label].append(counts)
            world_labels[row["pattern"]].add((row["noise"],row["pct"]))
    require(shown==bank.keys() and sorted(len(s) for s in world_labels.values())==[27,27])
    groups={}
    for k,entries in sorted(samples.items()):
        c=Counter()
        for v in entries:
            c.update(v)
        require(c["protectedIdeal"]>=c["recovered"] and c["paidMobileIdeal"]>=c["protectedIdeal"])
        require(c["match"]>=c["exact"] and c["dark"]+c["linked"]==c["missing"])
        require(all(v==0 for key,v in c.items() if key.startswith(("changed","added","false","costDelta"))))
        src=data["totals"] if k=="all" else data["strata"][k]
        for f in ("cases","hits","missing","recovered","mobile","visits","weak","weakFound"):
            require(c[f]==src[f])
        require(c["match"]==src["matched"] and c["exact"]==src["strict"])
        groups[k]={"totals":dict(c),"estimates":ratios(entries)}
    t=groups["all"]["totals"]
    denominators={"silent":"missing","overall":"total","matched":"cases","weak":"weak",
                  "cluster":"missing","scattered":"missing"}
    accepted={"silent":"recovered","overall":"hits","matched":"match","weak":"weakFound",
              "cluster":"recovered","scattered":"recovered"}
    assessment={}
    for name,goal in targets.items():
        c=groups[name]["totals"] if name in ("cluster","scattered") else t
        observed=c[accepted[name]]
        n=c[denominators[name]]
        wanted=[need(n,x) for x in goal]
        assessment[name]=dict(denominator=n,observed=observed,thresholdPct=goal,
                              necessaryCounts=wanted,passByTier=[observed>=x for x in wanted])
    joint=[max(a,b-t["direct"]) for a,b in zip(
           assessment["silent"]["necessaryCounts"],assessment["overall"]["necessaryCounts"],strict=True)]
    return dict(protocol=sha(LOCK),score=sha(PUBLIC/"fresh.json"),cohortOverlap=0,groups=groups,status=status,
        originalTargets=assessment,jointSilentRequired=joint,jointShortfall=[x-t["recovered"] for x in joint],
        definition="Post-opening, one observation per complete paired world. Intervals are descriptive. "
                   "Partial coverage leaves strict exact false even for a matching set. Sites-4 includes all 4+. "
                   "Protected ideal retains the prefix, assumes perfect selection and confirmation on the paid "
                   "suffix, and permits only components with a responding station. No simulated extra actions.")


if __name__=="__main__":
    doc=evaluate()
    export(PUBLIC/"findings.json",doc)
    print(doc["originalTargets"],doc["jointSilentRequired"])
    for name in ["all","scattered","cluster"]:
        print(name,doc["groups"][name]["totals"])
