"""Hydraulic contrasts only, on independent synthetic copies of public subgraphs."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import json
import os
from contextlib import contextmanager
from unittest.mock import patch
import numpy as np
from nine_wave import ROOT, components, check, sha, arrays, branches, simulate, city_wave
from city_rain import WARM, END
from drain import library
import storage_wave

FOLDER=ROOT/"evidence/v9/swmm/timed/response"
CASES={"healthy":(), "light":(9,), "medium":(50,), "major":(90,), "second":(0,75), "double":(90,75)}
STEP=.5


@contextmanager
def retain(disk):
    disk.mkdir(exist_ok=False,parents=True)
    yield str(disk)


class Monitor:
    """Read states from the already running SWMM solve, never alter its input."""
    def __init__(self,net,edges):
        self.solver=library()
        self.edges=edges
        self.upstream=net["a"][edges]
        self.frames=[]
        self.count=0

    def __getattr__(self,key):
        return getattr(self.solver,key)

    def swmm_step(self,pointer):
        rc=self.solver.swmm_step(pointer)
        self.count+=1
        if rc==0 and self.count*STEP in range(WARM,END+1,60):
            s=self.solver
            heads=[s.swmm_getIndex(2,f"J{k}".encode()) for k in self.upstream]
            pipes=[s.swmm_getIndex(3,f"P{k}_0".encode()) for k in self.edges]
            check(min(heads+pipes)>=0,"Missing hydraulic station")
            frame=[[s.swmm_getValue(303,j),s.swmm_getValue(410,i)] for j,i in zip(heads,pipes)]
            self.frames.append(frame)
        return rc


def run_one(d,c,order,net,world,quick,rain,name):
    disk=FOLDER/f"{rain}-{name}-{c}"
    record=disk/"results.json"
    if record.is_file():
        row=json.loads(record.read_bytes())
        check(row["source"]==sha(Path(__file__)),"Changed study")
        check(all(sha(disk/file)==h for file,h in row["records"].items()),"Retained solve differs")
        return row
    meter=Monitor(net,order)
    with patch.object(city_wave,"scratch",lambda:retain(disk/"dynamic")),patch.object(city_wave,"library",lambda:meter):
        dyn=city_wave.compare(world,components=[c],step=STEP,prepared=(net,quick[0]))
    with patch.object(storage_wave,"scratch",lambda:retain(disk/"storage")):
        alternative,sample=storage_wave.solve(world,components=[c],step=STEP,prepared=net,
            stamps=range(WARM,END+1,60),sample=order)
    traces=np.asarray(meter.frames)
    check(traces.shape==sample.shape==(31,len(order),2) and np.isfinite(traces).all(),"Trace size")
    check(abs(dyn['inflow']-alternative['inflow'])<.001,"Unequal boundary")
    if name!="second":
        path=ROOT/"evidence/v9/swmm/timed/routing"/f"rain{rain}-{name}-component{c}"/"wave.inp"
        check(sha(path)==sha(disk/"dynamic/wave.inp"),"Changed geometry")
    quick_state=quick[1][:,:2,order].transpose(0,2,1)
    # The upstream crown elevation differs between adjacent pipes.
    crown=d["iu"][order]+d["height"][order]-d["inv"][d["a"][order]]
    mouths=d["sink"][d["b"][order]].astype(bool)
    check(mouths.any(),"No outlet")
    summary=dict(
        capacityOrder=order.tolist(),mouths=order[mouths].tolist(),
        dynamicPass=dyn["ok"],storagePass=alternative["ok"],
        dynamicError=dyn["error"],storageError=alternative["error"],
        dynamicSpill=dyn["wave"],storageSpill=alternative["volume"],quickSpill=dyn["approximate"],
        headPeakM=float(traces[:,0,0].max()),
        outletMeanM3s=float(traces[:,mouths,1].sum(1).mean()),
        upstreamCrownCrossings=int(np.sum((traces[:,:,0]>=crown).any(0))),
        quickHighLoad=int(np.sum((quick_state[:,:,0]>=.999).any(0))),
        quickDynamicFlowMAE=float(np.mean(np.abs(quick_state[:,:,1]-traces[:,:,1]))),
        quickStorageFlowMAE=float(np.mean(np.abs(quick_state[:,:,1]-sample[:,:,1]))),
        storageDynamicFlowMAE=float(np.mean(np.abs(sample[:,:,1]-traces[:,:,1]))))
    values=dict(dynamic=traces.tolist(),storage=sample.tolist(),quick=quick_state.tolist())
    hashes={file.relative_to(disk).as_posix():sha(file) for file in disk.glob("*/*") if file.is_file()}
    row=dict(source=sha(Path(__file__)),records=hashes,traces=values,summary=summary)
    with record.open("x",encoding="utf8") as f:
        json.dump(row,f,allow_nan=False)
    return row


def main():
    os.chdir(ROOT)
    d=arrays("drain")
    pools=dict(components(d))
    check(len(pools)==7,"Scope")
    details=[]
    for rain in (90,180):
        results={c:{} for c in pools}
        for name,levels in CASES.items():
            amount=np.zeros(len(d["a"]))
            env=np.full(len(amount),float(rain))
            for order in pools.values():
                amount[order[:len(levels)]]=levels
            world=amount,d["mid"],env,env
            net=branches(d,*world)
            quick=simulate(net,amount,{})
            for c,order in pools.items():
                results[c][name]=run_one(d,c,order,net,world,quick,rain,name)["summary"]
            print(rain,name,flush=True)
        for c,solves in results.items():
            a,b,e,f=[solves[k] for k in ("healthy","major","second","double")]
            interactions={k:round(float(f[k]-b[k]-e[k]+a[k]),6)
                          for k in ("dynamicSpill","storageSpill","quickSpill","headPeakM","outletMeanM3s")}
            details.append(dict(component=c,rain=rain,solves=solves,
                headRiseM=round(b["headPeakM"]-a["headPeakM"],5),
                outletChangeM3s=round(b["outletMeanM3s"]-a["outletMeanM3s"],6),
                interaction=interactions))
    allrows=[r for cond in details for r in cond["solves"].values()]
    summary=dict(tests=len(allrows),edgeTimes=31*sum(len(r["capacityOrder"]) for r in allrows),
        components=len(pools),dynamicPass=sum(r["dynamicPass"] for r in allrows),
        storagePass=sum(r["storagePass"] for r in allrows),
        peakUpstreamRiseM=max(r["headRiseM"] for r in details),
        maxAbsOutletChangeM3s=max(abs(r["outletChangeM3s"]) for r in details),
        linksWithCrownExceedance=sum(r["upstreamCrownCrossings"] for r in allrows),
        maxAbsDynamicInteractionM3=max(abs(r["interaction"]["dynamicSpill"]) for r in details),
        dynamicVsQuickVolumeDiffM3=round(sum(abs(r["dynamicSpill"]-r["quickSpill"]) for r in allrows),4),
        storageVsQuickVolumeDiffM3=round(sum(abs(r["storageSpill"]-r["quickSpill"]) for r in allrows),4))
    print(summary)
    report=dict(summary=summary,details=details,step=STEP,
       note="Seven selected complete components. Test cases overlap the 70 baseline solves. Synthetic only. "
            "Mixed units: SWMM upstream depth in metres; fast engine storage fullness dimensionless. "
            "Volume in m3; discharge in m3/s. Threshold is absolute routing error below 0.1% per solve. "
            "All solves, including failures, shown descriptively. No SWMM output enters any observer.")
    (ROOT/"reports/v9/flows.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
