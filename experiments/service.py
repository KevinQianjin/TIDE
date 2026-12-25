"""End-to-end dispatch trials. Setup goes only to a simulator, never to a policy.
Re-run with the embedded Python. The default compares an independent replay to disk.
"""
from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from pathlib import Path
import argparse,csv,io,json,math,time
import numpy as np

from harbour.hydraulics import LOADS,SITES
from harbour.session import Settings
from harbour.supply import SupplyJob
from harbour.flood.dispatch import DrainJob, ObservationPort
from harbour.flood.blind import DrainObserver, FIXED, PAIRS
from harbour.flood.hydro import Pulse,Case,XZ

ROOT=Path(__file__).resolve().parents[1]
SEED=88432771
SUPPLY_SEED=95305781
# Use fresh evaluation seeds, disjoint from development cases. The dry and
# healthy controls are deliberately separate from the primary wet cohort.
SETS={"supply":1024,"drains":2048,"light":256,"dry":128,"clear":128}
def f(x):
    return float(f"{x:.10g}")

def random_visits(job,seed,i):
    # Same physical trajectory, logger, per-site noise sequence, budget,
    # corroboration, confidence rule and stopping test. Random order without
    # replacement first, then uniform among remaining repeatable heads.
    policy=np.random.default_rng((SEED,7443,i))
    port=ObservationPort(job._trial,seed)
    agent=DrainObserver()
    while choices:=agent.available():
        new=[k for k in choices if k not in agent.used]
        visit=agent.choose(instrument=int(policy.choice(new or choices)))
        agent.accept(visit,port.measure(visit))
    return agent

def events(truth,prediction,prefix):
    y=np.asarray(truth["events"])>=.5
    p=np.asarray(prediction["events"])>=.5
    assert y.shape==p.shape==(4,12)
    return {prefix+k:int(val) for k,val in [
        ("tp",np.sum(y&p)),("fp",np.sum(~y&p)),("fn",np.sum(y&~p))]}

def trial(key):
    group,i=key
    rng=np.random.default_rng((SUPPLY_SEED if group=="supply" else SEED,tuple(SETS).index(group),i))
    n=14 if group=="supply" else 12
    count=(1,2,3,int(rng.integers(4,n+1)))[i%4]
    if group=="drains":
        # Exactly 1,024 single sites and 1,024 multi-site cases.
        count=1 if i<1024 else (2,3,int(rng.integers(4,n+1)))[i%3]
    if group=="clear":
        count=0
    sites=sorted(map(int,rng.choice(n,count,replace=False)))
    seed=int(rng.integers(1,2**62))
    x=dict(task=group,id=i,count=count,sites="+".join(map(str,sites)))
    if group=="supply":
        load=LOADS[int(rng.integers(3))]
        levels={SITES[k]:int(rng.integers(3)) for k in sites}
        strength=" ".join(map(str,levels.values()))
        s=Settings(mode="map",site="+".join(levels),load=load,levels=levels)
        case=SupplyJob(s,seed=seed,isolated=False)
        while case.available:
            case.commit(case.recommend["probe"])
            case.run()
        assert case.result is None
        loads,grades=case.stats["loads"],case.stats["siteGrades"]
        inferred=[int(np.argmax(p))-1 for p in grades]
        expected=[levels.get(k,-1) for k in SITES[:-1]]
        hit=sum(a==b and a>=0 for a,b in zip(expected,inferred,strict=True))
        # The simulator evaluates these metrics only after the decision is frozen.
        case.repair()
        result=case.result
        report=result["verification"]
        assert result["replay"]
        x.update(load=load,grade=strength,guessedLoad=LOADS[int(np.argmax(loads))],
                 guessedGrade=" ".join(str(inferred[k]) for k in sites),
                 bySite=" ".join(map(str,inferred)),gradeHits=hit,allGrades=int(expected==inferred),
                 mixed=int(len(set(levels.values()))>1),abstain=int(result["unresolved"]),
                 exact=int(result["correct"]),visits=len(case.records),cost=f(case.snapshot()["cost"]),
                 probes=" ".join(str(r["probe"]) for r in case.records),saved=f(result["saved"]),
                 remaining=len(report["remaining"]),flag=int(not report["restored"]))
    else:
        peaks=(0,1,3,12)[int(rng.integers(4))]
        cells=tuple(sorted((int(k),int(rng.integers(35,181))) for k in rng.choice(12,peaks,replace=False)))
        if group=="dry":
            cells=()
        origins=tuple((k,int(XZ[k,0])+int(rng.integers(-29,30)),int(XZ[k,1])+int(rng.integers(-27,28)))
                      for k,_ in cells if rng.random()<.5)
        pulse=Pulse(cells[0][1],cells[0][0],cells,origins) if cells else Pulse(0 if group=="dry" else int(rng.integers(35,181)))
        points=Case.from_points((k,int(rng.integers(1,35) if group=="light" else rng.integers(35,101))) for k in sites)
        job=DrainJob(pulse,points,seed=seed,isolated=False)
        while job.pending:
            job.inspect()
        random=random_visits(job,seed,i)
        job.predict()
        option=job.forecast.choice
        job.preview(option)
        assert job.validation is None
        options=job.forecast.options
        score_only=min(options,key=lambda k:options[k]["score"])
        predicted=options[option]
        assert predicted["eligible"]
        job.execute(option)
        v=job.validation
        # Paired retrospective control: the old, lower-score-only choice.
        # The simulator's deterministic recovery rule gives exactly the
        # number of unrepaired restrictions without an additional forecast.
        # Definitions of the candidate actions were sealed before execute.
        score_targets=options[score_only].get("sites",[options[score_only]["site"]])
        score_remaining=sum(k not in score_targets or (score_only=="jet" and loss>65)
                            for k,loss in points.points)
        assert not job.agent.resolved or all(job.agent.counts[k] for k in job.agent.points)
        local=job.agent.log[1:]
        assert job.agent.log[0]["site"]==-1
        visited={r["site"] for r in local}
        beyond=bool(visited-set(sites))
        paired=any(set(pair)<=visited for pair in PAIRS)
        if v["matched"] is True and count<12:
            assert beyond
        if job.agent.resolved:
            assert paired
        x.update(checkedOther=int(beyond),paired=int(paired),
                 firstProbe=local[0]["site"] if local else None,controlProbes=sum(r["purpose"]=="control" for r in local),
                 visitsAfterDistrict=len(local),randomScans=" ".join(str(r["site"]) for r in random.log[1:]),
                 planningOnly=score_only,oldRemaining=score_remaining,
                 jetCompletion=f(options["jet"]["completion"]) if "jet" in options else None,
                 targets=" ".join(str(i) for i in predicted.get("sites",[predicted["site"]]) if i<12),
                 methodCost=predicted["cost"],previousCost=options[score_only]["cost"],
                 origins=" ".join("%s/%s/%s"%c for c in origins),
                 randomVisits=len(random.log),randomCost=f(random.spent/10),
                 randomExact=int(random.resolved and random.points==sites),randomAbstain=int(not random.resolved),
                 fixed=f(FIXED/10),scans=" ".join(str(r["site"]) for r in local),
                 estimated=" ".join(map(str,job.agent.points)),cells=" ".join("%s/%s"%c for c in cells) or f"all/{pulse.intensity}",
                 loss=" ".join(str(v) for _,v in points.points),option=option,
                 abstain=int(v["matched"] is None),exact=int(v["matched"] is True),
                 visits=len(job.agent.log),cost=f(job.agent.spent/10),remaining=len(v["remaining"]),
                 flag=int(bool(v["flagged"])),rainMAE=f(v["gaugeMae"]),
                 untreatedCm=f(100*v["untreated"]["peak"]),afterCm=f(100*v["actual"]["peak"]),
                 forecastCm=f(100*predicted["peak"]),absoluteErrorCm=f(100*v["error"]),balance=f(max(v["budget"],v["controlBudget"])),
                 untreatedErrorCm=f(100*abs(job.forecast.options["wait"]["peak"]-v["untreated"]["peak"])),
                 **events(v["actual"],predicted,""),**events(v["untreated"],job.forecast.options["wait"],"base"))
    return x

def summary(rows):
    def total(k):
        return sum(r[k] for r in rows)
    def mean(k):
        return f(total(k)/len(rows))
    group=rows[0]["task"]
    out=dict(n=len(rows),exact=total("exact"),abstain=total("abstain"),
       wrong=len(rows)-total("exact")-total("abstain"),meanVisits=mean("visits"),meanCost=mean("cost"),
       complete=sum(not r["remaining"] for r in rows),
       postCheckAgreement=sum(bool(r["flag"])==bool(r["remaining"]) for r in rows))
    if group=="supply":
        out.update(load=sum(r["guessedLoad"]==r["load"] for r in rows),
                   grade=total("allGrades"),gradeHits=total("gradeHits"),gradeSites=total("count"),
                   mixed=total("mixed"),mixedExact=sum(r["exact"]*r["mixed"] for r in rows),
                   mixedGrade=sum(r["mixed"]*r["allGrades"] for r in rows),saved=mean("saved"))
    else:
        tp,fp,fn=total("tp"),total("fp"),total("fn")
        btp,bfp,bfn=total("basetp"),total("basefp"),total("basefn")
        subset=[r for r in rows if r["count"]<12]
        out.update(otherAvailable=len(subset),checkedOther=sum(r["checkedOther"] for r in subset),
                   paired=total("paired"),meanLocal=mean("visitsAfterDistrict"),
                   firstMiss=sum(r["firstProbe"] not in [int(x) for x in r["sites"].split("+") if x] for r in rows),
                   scoreOnlyComplete=sum(not r["oldRemaining"] for r in rows),
                   changedMethod=sum(r["planningOnly"]!=r["option"] for r in rows),
                   methodCost=mean("methodCost"),previousCost=mean("previousCost"),
                   methods=dict(Counter(r["option"] for r in rows)),maeCm=mean("absoluteErrorCm"),rain=mean("rainMAE"),
                   untreatedF1=f(2*btp/(2*btp+bfp+bfn)) if btp+bfp+bfn else None,untreatedMaeCm=mean("untreatedErrorCm"),
                   randomVisits=mean("randomVisits"),randomCost=mean("randomCost"),
                   randomExact=total("randomExact"),randomAbstain=total("randomAbstain"),
                   saving=f(1-total("cost")/total("randomCost")),fixed=mean("fixed"),
                   tp=tp,fp=fp,fn=fn,f1=f(2*tp/(2*tp+fp+fn)) if tp+fp+fn else None,maxBalance=max(r["balance"] for r in rows),
                   peakBefore=mean("untreatedCm"),peakAfter=mean("afterCm"))
    return out

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workers",type=int,default=3,choices=range(1,7))
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    base=ROOT/"reports"
    everything=[]
    report={"seed":SEED,"synthetic":True,"trialID":"independent-service-v6","supplySeed":SUPPLY_SEED}
    start=time.perf_counter()
    for group,n in SETS.items():
        rows=[]
        with ProcessPoolExecutor(args.workers) as pool:
            for row in pool.map(trial,((group,i) for i in range(n)),chunksize=4):
                rows.append(row)
                if len(rows)%32==0:
                    print(group,len(rows),round(time.perf_counter()-start,1),"s",flush=True)
        everything.extend(rows)
        summaryByGroup=summary(rows)
        report[group]=dict(**summaryByGroup)
        if group!="clear":
            report[group].update(single=summary([r for r in rows if r["count"]==1]),
                                 multiple=summary([r for r in rows if r["count"]>1]))
        print(group,summaryByGroup,flush=True)
    fields=list(dict.fromkeys(k for r in everything for k in r))
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=fields,lineterminator="\n")
    w.writeheader()
    w.writerows(everything)
    for name,content in (("service.json",json.dumps(report,indent=2)+"\n"),("service.csv",buf.getvalue())):
        file=base/name
        if args.write:
            file.write_bytes(content.encode())
        assert file.read_bytes()==content.encode(),name
        print("PASS",name,flush=True)

if __name__=="__main__":
    main()
