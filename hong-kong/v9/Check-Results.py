"""Read-only checks for the published aggregate evidence, standard library only.

No draw, answers or native libraries. Rechecking the stored arithmetic and
file identities does not certify the existence of private observations.
"""
from pathlib import Path
import json
import hashlib
import math


ROOT=Path(__file__).resolve().parent
R=ROOT/"results"


def require(ok,message):
    if not ok:
        raise ValueError(message)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(name):
    return json.loads((R/(name+".json")).read_bytes())


def same(a,b):
    return math.isclose(a,b,rel_tol=0.,abs_tol=.00000011)


def verify():
    lines=(ROOT/"SHA256SUMS.txt").read_text(encoding="ascii").splitlines()
    checked=set()
    for record in lines:
        value,name=record.split("  ",1)
        p=ROOT/name
        require(not p.is_symlink() and p.resolve().is_relative_to(ROOT),"External file")
        require(name not in checked and sha(p)==value,"Checksum mismatch for "+name)
        checked.add(name)
    manifest=json.loads((ROOT/"V9-LOCK.json").read_bytes())
    aggregate_names={"results/"+p.name for p in R.iterdir()}
    require(aggregate_names <= checked and {"Check-Results.py","Check-Network.py","V9-LOCK.json"} <= checked,
            "Incomplete public evidence inventory")
    locked=read("locked")
    install=read("checks")["install"]
    require(sha(ROOT/"V9-LOCK.json")==install["manifest"],"Install manifest")
    require(manifest["observer"]==locked["observer"]==install["observer"],"Observer mismatch")
    require(len(manifest["files"])==install["manifestFiles"],"Incomplete installation")
    for k in manifest["sources"]:
        require(k in checked and sha(ROOT/k)==manifest["files"][k],"Source changed "+k)
    for name,value in locked["frozen"].items():
        if name.startswith("reports/v9/"):
            require(sha(R/Path(name).name)==value,"Registration data changed")
        else:
            require(value==manifest["files"][name],"Registered input changed "+name)
    require(read("commitment")["registration"]==sha(R/"locked.json"),"Registration mismatch")
    require(read("fresh-commitment")["gate"]==sha(R/"qualification.json"),"Wrong qualification")
    for stage,count in (("screen",54),("development",216),("qualification",432),("fresh",3456)):
        s=read(stage)
        require(s["phase"]==stage and s["protocol"]==sha(R/"locked.json"),"Study mismatch")
        require(s["exactItineraries"]==s["totals"]["cases"]==count==s["perCell"]*54,"Study size")
        require(s["observationsAdded"]==s["totals"]["addedVisits"]==s["totals"]["falsePositives"]==0,
                "Resource or proof discrepancy")
    f=read("fresh")
    score=read("findings")
    ft=f["totals"]
    groups=score["groups"]
    a=groups["all"]["totals"]
    require(f["cumulativeStages"]==["fresh"] and score["cohortOverlap"]==0,"Cohort overlap")
    require(score["score"]==sha(R/"fresh.json"),"Incorrect final report")
    for key in ("cases","missing","hits","recovered","visits","mobile","weak","weakFound"):
        require(a[key]==ft[key],"Wrong total "+key)
    require(a["hits"]==a["direct"]+a["recovered"] and a["total"]==a["missing"]+a["responding"],
            "Incorrect direct count")
    for key in ("changedPlans","addedReadings","addedChannels","addedVisits","addedMobile","addedSeconds",
                "costDeltaCents","falsePositives"):
        require(a[key]==0,"Per-world reference differs for "+key)
    for k,g in groups.items():
        t=g["totals"]
        require(t["linked"]+t["dark"]==t["missing"] and t["recovered"]<=t["protectedIdeal"]<=t["linked"],
                "Coverage mismatch "+k)
        for name,entry in g["estimates"].items():
            require(same(entry["ratio"],entry["numerator"]/entry["denominator"]),"Wrong ratio "+name)
    for partition in (["cluster","scattered"],["noise-100","noise-150","noise-200"],
                      ["sites-"+str(j) for j in range(5)],
                      ["available-"+str(j) for j in (1,5,10,20,37,50,75,90,99)]):
        for k,v in a.items():
            require(sum(groups[q]["totals"][k] for q in partition)==v,"Partition "+k)
    for key,threshold in locked["targets"].items():
        q=score["originalTargets"][key]
        counts=[(q["denominator"]*z+99)//100 for z in threshold]
        require(counts==q["necessaryCounts"] and threshold==q["thresholdPct"],"Changed target "+key)
        require(q["passByTier"]==[q["observed"]>=z for z in counts],"Wrong outcome "+key)
    x=f["conditionalMAE"]
    require(x["n"]==ft["recovered"]==782 and ft["improved"]+ft["worse"]<=x["n"],"Conditional count")
    require(same(x["jointMedian"]-x["reference"],x["pairedDelta"]),"MAE discrepancy")
    require(x["nonempty"]==locked["bootstrap"]==4096 and x["paired95"][1]<0,"Conditional gate")
    require(manifest["projection"]==install["projection"]==f["go"] is True,"Wrong build option")
    impact=read("impact")
    require(impact["registration"]==sha(R/"impact-plan.json") and impact["fresh"]==sha(R/"fresh.json"),
            "Routing records differ")
    for q in impact["rain"].values():
        require(q["sites"]==x["n"] and q["allWorlds"]==ft["cases"],"Routing coverage mismatch")
        for k in ("linkDischargeMAE","spillAbsoluteError"):
            cell=q[k]
            require(same(cell["conditional"]-cell["original"],cell["delta"]),"Wrong change")
            require(cell["betterWorlds"]+cell["worseWorlds"]+cell["unchangedEligible"]==q["eligibleWorlds"],
                    "Routing partition")
    archive=read("archive")
    old=read("history")
    for name,study in (("fresh",f),("historical",old)):
        data=read("variation-"+name)
        require(data["postHoc"] and not data["controlsChanged"] and data["cohort"]==name,
                "Incorrect scope of post-opening score")
        all_sites=data["groups"]["all"]
        require(all_sites["confirmed"]==study["conditionalMAE"],"Estimates differ")
        stats=all_sites["description"]
        require(stats["improved"]+stats["worse"]+stats["equal"]==
                stats["recovered"]==all_sites["confirmed"]["n"],"Estimate breakdown")
        require(stats["cases"]==(ft["cases"] if name=="fresh" else old["totals"]["eligible"]),
                "Wrong eligible count")
        for prefix in ("severity-","noise-","faults-"):
            part=[v["confirmed"] for k,v in data["groups"].items() if k.startswith(prefix)]
            require(sum(v["n"] for v in part)==stats["recovered"],"Missing subgroup "+prefix)
            for k in ("reference","jointMedian"):
                require(same(sum(v["n"]*v[k] for v in part)/stats["recovered"],all_sites["confirmed"][k]),
                        "Subgroup average "+prefix+k)
    network=read("network-effect")
    require(network["postHoc"] and not network["controlChanged"] and
            network["source"]==sha(ROOT/"Check-Network.py") and network["fresh"]==score["score"] and
            network["subset"]==sha(R/"impact.json"),"Network check provenance")
    require(network["rain"].keys()==impact["rain"].keys(),"Network rainfall")
    for rain,v in network["rain"].items():
        sub=impact["rain"][rain]
        require(v["cases"]==ft["cases"] and v["allBlockages"]==ft["allFaults"] and
                v["clear"]==groups["sites-0"]["totals"]["cases"],"Incomplete network check")
        for k in ("spillAbsoluteError","linkDischargeMAE"):
            g=v[k]
            require(same(g["conditional"]-g["original"],g["change"]) and
                    g["equal"]+g["better"]+g["worse"]==v["cases"],"Network summary")
            require(abs(100*(g["original"]-g["conditional"])/g["original"]-g["relativeReductionPct"])<1.e-6,
                    "Network effect size")
        require(abs(sub["eligibleWorlds"]*sub["spillAbsoluteError"]["delta"]-
                    v["cases"]*v["spillAbsoluteError"]["change"])<1.e-6,"Network effect does not reconcile")
    require(old["observer"]==manifest["observer"] and old["source"]==sha(R/"archive.json"),"Regression provenance")
    for k in ("cases","drain","supply","falsePositives"):
        require(old["totals"][k]==archive["totals"][k]==sum(
            c["totals"][k] for c in old["partitions"].values()),"Regression count "+k)
    require(old["totals"]["cases"]==61744 and
            old["changedDetections"]==old["changedOriginalProofs"]==old["addedVisits"]==0,"Regression mismatch")
    require(archive["totals"]["falsePositives"]==0 and read("protected")["changed"]==0,"Baseline")
    print("PASS",len(checked),"file hashes |",ft["cases"],"fresh pairs |",old["totals"]["cases"],"regressions")
    print("Silent recovery",ft["recovered"],"/",ft["missing"],"| strict successes",ft["strict"])
    print("Conditional severity MAE",x["reference"],"to",x["jointMedian"])
    print("All three tiers missed" if not any(any(v["passByTier"]) for v in score["originalTargets"].values())
          else "Inspect target table in results/findings.json")
    print("Aggregate checks only. Private case evidence is not included.")


if __name__=="__main__":
    verify()
