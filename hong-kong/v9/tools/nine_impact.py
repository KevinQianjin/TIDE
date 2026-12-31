"""Secondary sensitivity of synthetic routing to an already locked estimate.

Two fixed, illustrative forcing values. No rainfall or other settings from
the judge. The two forecasts use only locked reports. Truth is instantiated
separately for post-opening scoring, never passed to the observer or planner.
No tuning, intervention, surface forecast, new measurements or promotion.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import json
from datetime import datetime, timezone
import numpy as np
from nine_stages import LOCK, PUBLIC, export, read
from nine_score import records
from nine_contract import supplement
from nine_topology import sha, ROOT
from receipts import require
from city_map import arrays
from city_rain import branches, simulate, WARM, END, PERIOD

PLAN=PUBLIC/"impact-plan.json"
RAIN=(90,180)


def describe():
    return dict(version=1,source=sha(Path(__file__)),routing=sha(ROOT/"app/city_rain.py"),
                inputs="Fresh locked sites and V9 estimates only. Common on-network locations. "
                       "Two fixed constant synthetic rains. Include all network components containing "
                       "confirmed silent links, including any other missed restrictions in these components.",
                protocol=sha(LOCK),rain=list(RAIN),replicates=4096,
                outcomes="Absolute error of link discharge at confirmed silent sites, all 31 minute stamps "
                         "in m3/s. Sum absolute spill error in m3, by junction and ten-second bin over "
                         "the next 30 minutes, per included world. Conditional on at least one confirmed "
                         "silent site. Paired world resampling. No surface or claim about live forecasts.",
                purpose="Secondary descriptive stress test only, no acceptance decisions.")


def network(rain):
    d=arrays("drain")
    n=len(d["a"])
    env=np.full(n,float(rain))
    net=branches(d,np.zeros(n),d["mid"],env,env)
    require(len(net["extra"])==0 and np.array_equal(net["links"],np.arange(n)))
    return net


def subgraph(net, sites):
    g=net["component"]
    groups=np.unique(g[net["a"][sites]])
    mask=np.isin(g,groups)
    use=mask[net["a"]]
    require(np.array_equal(use,mask[net["b"]]))
    nodes=np.flatnonzero(mask)
    edges=np.flatnonzero(use)
    sub={k:net[k][nodes] for k in ("rate","effective","tau","shaft","sink")}
    for k in ("storage","cap"):
        sub[k]=net[k][edges]
    for k in ("a","b"):
        sub[k]=np.searchsorted(nodes,net[k][edges]).astype("i4")
    sub.update(m=len(nodes),n=len(edges),links=np.arange(len(edges),dtype="i4"))
    return nodes,edges,sub


def selftest():
    for rain in RAIN:
        net=network(rain)
        sites=np.arange(102,net["n"],5973)
        nodes,edges,sub=subgraph(net,sites)
        level=np.zeros(net["n"])
        level[sites]=np.linspace(1.,100.,len(sites))
        a,b,_,_=simulate(net,level,{})
        x,y,_,_=simulate(sub,level[edges],{})
        require(np.array_equal(a[:,nodes],x) and np.array_equal(b[:,:,edges],y),"Subgraph mismatch")
        require(WARM==180 and PERIOD==10 and END-WARM==1800)


def forecasts(net, decision):
    # Deliberately unable to see hidden locations or the case object.
    sites=decision["sites"]
    fits=decision["selection"]["hydraulicSearch"]["analysis"]["v9"]["severity"]
    selected=np.array([s["link"] for s in fits],int)
    require(len(selected)>0)
    nodes,edges,sub=subgraph(net,selected)
    locations={int(e):j for j,e in enumerate(edges)}
    plain=np.zeros(len(edges))
    for s in sites:
        if s["i"] in locations:
            plain[locations[s["i"]]]=s["level"]
    conditional=plain.copy()
    for row in fits:
        j=locations[row["link"]]
        require(plain[j]==row["measured"] and plain[j]>0.)
        conditional[j]=row["estimate"]
    require(np.array_equal(plain>0,conditional>0))
    return (edges,sub,[locations[i] for i in selected]),[simulate(sub,v,{}) for v in (plain,conditional)]


def score(domain,predictions,world):
    edges,sub,selected=domain
    # Judge-only call after both predictions have already been constructed.
    observed=dict(zip(world["truth"],world["levels"],strict=True))
    levels=np.array([observed.get(int(i),0.) for i in edges],dtype=float)
    spill,state,_,err=simulate(sub,levels,{})
    count=len(selected)
    sums=[1.,count]
    warm=WARM//PERIOD
    for f,s,_,e in predictions:
        q=np.abs(s[:,1,selected].astype(float)-state[:,1,selected].astype(float))
        sums.extend([float(q.sum()/31),float(np.abs(f[warm:]-spill[warm:]).sum())])
        err=max(err,e)
    return sums,err


def paired(values):
    a=np.asarray(values,float)
    n,m,x,y,p,q=a.sum(axis=0)
    require(n>0 and m>=n)
    rng=np.random.default_rng(9856223)
    draws=[]
    for _ in range(64):
        samples=a[rng.integers(len(a),size=(64,len(a)))].sum(1)
        require(np.all(samples[:,:2]>0))
        draws.append((samples[:,4:]-samples[:,2:4])/samples[:,[1,0]])
    ci=np.percentile(np.concatenate(draws),[2.5,97.5],axis=0)
    fmt=lambda z:round(float(z),10)
    out=dict(allWorlds=len(a),eligibleWorlds=int(n),sites=int(m))
    for j,key in enumerate(("linkDischargeMAE","spillAbsoluteError")):
        u,v,d=((x,p,m),(y,q,n))[j]
        change=a[:,4+j]-a[:,2+j]
        out[key]=dict(original=fmt(u/d),conditional=fmt(v/d),delta=fmt((v-u)/d),
                      paired95=ci[:,j].round(10).tolist(),betterWorlds=int((change<0).sum()),
                      worseWorlds=int((change>0).sum()),unchangedEligible=int(n-np.count_nonzero(change)))
    return out


def main():
    plan=describe()
    if "--register" in sys.argv:
        require(not PLAN.exists() and not (PUBLIC/"fresh.json").exists())
        selftest()
        export(PLAN,dict(plan,registered=datetime.now(timezone.utc).isoformat(),equivalentRouting=True))
        print("Registered secondary analysis",sha(PLAN))
        return
    require(all(read(PLAN)[k]==v for k,v in plan.items()))
    fresh=read(PUBLIC/"fresh.json")
    require(fresh["protocol"]==sha(LOCK))
    selftest()
    nets={r:network(r) for r in RAIN}
    rows={r:[] for r in RAIN}
    worst=0.
    for _,block,_ in records("fresh",deep=True):
        for world in block:
            a=world["arms"]["v8"]
            for rain,net in nets.items():
                if supplement(a)["severity"]:
                    domain,predictions=forecasts(net,a["decision"])
                    values,err=score(domain,predictions,world)
                    worst=max(worst,err)
                else:
                    values=[0.]*6
                rows[rain].append(values)
    reports={str(r):paired(v) for r,v in rows.items()}
    for report in reports.values():
        require(report["allWorlds"]==3456 and report["sites"]==fresh["totals"]["recovered"])
    doc=dict(registration=sha(PLAN),fresh=sha(PUBLIC/"fresh.json"),rain=reports,maxBalanceFraction=worst)
    export(PUBLIC/"impact.json",doc)
    print(json.dumps(doc))


if __name__=="__main__":
    main()
