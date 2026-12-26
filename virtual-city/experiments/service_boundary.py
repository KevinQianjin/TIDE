"""Paired black-box checks at the pressure and drain sensor ports.

Replay the same admissible readings against different hidden simulators.
Every public byte outside the random session identifier must stay identical
until the operator confirms a physical action. Verification must then differ.
"""
from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch
import argparse
import json
import numpy as np

from harbour.session import Settings
from harbour.channel import Channel
from harbour.supply import SupplyJob, Instruments
from harbour.hydraulics import SITES
from harbour.flood.dispatch import DrainJob, ObservationPort
from harbour.flood.hydro import Case, Pulse, XZ

ROOT=Path(__file__).resolve().parents[1]
PAIRS=64


def public(job):
    data=job.snapshot()
    data.pop("episode")
    return json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")


def water(i):
    # Disjoint sites and a different emitter grade, demand and noise seed.
    if i<0:
        return Settings(mode="map",site="J03+J07+J11",load=1.12,levels={"J03":0,"J07":1,"J11":2})
    rng=np.random.default_rng((16341,i))
    other=[s for s in SITES[:-1] if s not in ("J03","J07","J11")]
    n=(1,2,4,5,6,7,8,9,10,11)[i%10]
    sites=rng.choice(other,n,replace=False).tolist()
    return Settings(mode="map",site="+".join(sites),load=(.88,1.)[i%2],
                    levels={key:int(rng.integers(3)) for key in sites})


def drains(i):
    if i<0:
        return (Pulse(147,11,((1,124),(6,95),(11,147)),((1,-23,-75),(6,37,7))),
                Case.from_points(((1,82),(6,73))))
    rng=np.random.default_rng((25801,i))
    other=[s for s in range(12) if s not in (1,6)]
    n=(0,1,3,4,5,6,7,8,9,10)[i%10]
    case=Case.from_points((int(k),int(rng.integers(1,70))) for k in rng.choice(other,n,replace=False))
    sites=[s for s in other if s!=11]
    count=(0,1,2,4,7,9)[i%6]
    cells=tuple(sorted((int(k),int(rng.integers(1,90))) for k in rng.choice(sites,count,replace=False)))
    origins=tuple((k,int(XZ[k,0])+int(rng.integers(-30,31)),int(XZ[k,1])+int(rng.integers(-27,28))) for k,_ in cells)
    return (Pulse(cells[0][1],cells[0][0],cells,origins) if cells else Pulse(i%68),case)


def play_supply(i,archive=None):
    packets=[]
    real=Instruments.observe
    states=[]
    def observe(port,probe):
        if archive is None:
            value=real(port,probe)
        else:
            target,value=archive[len(packets)]
            assert target==probe
        assert len(value)==(3 if packets else 10)
        packets.append((probe,value.copy()))
        return value.copy()

    with patch.object(Instruments,"observe",observe):
        job=SupplyJob(water(i),seed=26 if i<0 else 7700+i)
        states.append(public(job))
        assert job.channel.process is not None
        while job.available:
            job.commit(job.recommend["probe"])
            states.append(public(job))
            job.run()
            states.append(public(job))
        assert job.result is None
        if archive is not None:
            assert len(archive)==len(packets)
        assert job.channel.closed and job.channel.process.poll()==0
        job.repair()
        assert job.result["replay"]
    return packets,states,job.result["truth"]["key"],job.result["verification"]["remaining"]


def play_drains(i,archive=None):
    packets=[]
    states=[]
    real=ObservationPort.measure
    outbound=[]
    send=Channel.send
    def trace(channel,values):
        assert channel.process and not channel.closed
        assert len(values) in (0,3,57) and all(type(v) is int for v in values)
        outbound.append(values)
        return send(channel,values)
    def measure(port,proposal):
        if archive is None:
            value=real(port,proposal)
        else:
            other,value=archive[len(packets)]
            assert other==proposal
        packets.append((proposal,value))
        return value

    with patch.object(Channel,"send",trace),patch.object(ObservationPort,"measure",measure):
        job=DrainJob(*drains(i),seed=26 if i<0 else 4200+i)
        states.append(public(job))
        assert job.report["count"]==job.report["spent"]==0
        assert all(not job.report[k] for k in ("gauges","paired","losses","passive","points","rainRates"))
        assert not packets and not outbound and job.pending.district
        while job.pending:
            job.inspect()
            states.append(public(job))
        if archive is not None:
            assert len(archive)==len(packets)
        job.predict()
        states.append(public(job))
        assert len(job.forecast.options)==4
        for method in ("wait","jet","pump","mechanical"):
            job.preview(method)
            assert job.validation is None
            states.append(public(job))
        assert job.channel.closed and job.channel.process.poll()==0
        job.execute("mechanical")
        assert list(map(len,outbound))==[57]+[3]*(len(packets)-1)+[0]
    return packets,states,job.validation["points"],job.validation["remaining"]


def cohort(arg):
    group,first,count=arg
    play=play_supply if group=="supply" else play_drains
    inputs,reference,answer,rest=play(-1)
    assert not rest
    differences=changed=checks=residuals=0
    for i in range(first,first+count):
        _,result,other,left=play(i,inputs)
        assert len(result)==len(reference)
        differences+=sum(a!=b for a,b in zip(result,reference,strict=True))
        checks+=len(reference)
        changed+=int(other!=answer)
        residuals+=int(bool(left))
        assert len(left)==(len(water(i).site.split("+")) if group=="supply" else len(drains(i)[1].points))
    assert differences==0 and changed==count
    return group,dict(pairs=count,identicalInputs=len(inputs)*count,preDecisionComparisons=checks,
                       differences=differences,distinctAnswersAfterDispatch=changed,
                       missedSitesNotRepaired=residuals)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--workers",type=int,choices=range(1,7),default=3)
    args=cli.parse_args()
    output=dict(synthetic=True,separateProcess=True,blankOpening=True,ignored=["episode"],control="fixed sensor packets / different hidden worlds")
    groups=("supply","drains")
    with ProcessPoolExecutor(args.workers) as pool:
        jobs=[(g,k,8) for g in groups for k in range(0,PAIRS,8)]
        for group,row in pool.map(cohort,jobs):
            data=output.setdefault(group,{})
            for k,v in row.items():
                data[k]=data.get(k,0)+v
            print(group,data["pairs"],flush=True)
    for k in groups:
        assert output[k]["pairs"]==PAIRS
        print(k,output[k])
    file=ROOT/"reports"/"service-boundary.json"
    content=(json.dumps(output,indent=2)+"\n").encode()
    if args.write:
        file.write_bytes(content)
    assert file.read_bytes()==content
    print("PASS service-boundary.json")

if __name__=="__main__":
    main()
