"""Fixed pre-registration fixtures, real packet transport and forecast inputs.

This checks projection integration. It does not select the default, fit a
parameter, or access a blind acceptance draw.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import os
import gc
import json
import numpy as np
from collections import Counter
from eight_boot import ROOT
from nine_smoke import control
from nine_default import OBSERVER
from nine_public import install
from seven_pair import Pair
from blind_engine import Broker
from city_plans import inferred
import lowbox
import nine_forecast
from receipts import digest, canonical, require
from nine_stages import export, PUBLIC


def test(item):
    m=item["mode"]
    judge=Pair(item,"network")
    stream=[]
    decisions=[]
    engine=Broker(m,"adaptive",selection="seven")
    counts=Counter()
    try:
        while engine.request:
            q=engine.request
            i=q["site"]
            raw=judge.receive(q,counts[i])
            counts[i]+=1
            stream.append(dict(request=q,values=raw,index=len(stream)))
            decisions.append(engine.submit(raw))
        locked=engine.locked
        require(locked["isolation"]["code"]==OBSERVER and locked["isolation"]["profileRemoved"])
    finally:
        engine.close()
    require(not lowbox.LIVE and not lowbox.OWNED)
    args=(m,"adaptive",stream,decisions,locked["sites"])
    before=digest(canonical([stream,decisions,locked]))
    plain=nine_forecast.original(*args)
    candidate=nine_forecast.measurements(*args)
    used=locked["selection"].get("hydraulicSearch",{}).get("analysis",{}).get("v9",{}).get("severity",[])
    if m!="drain" or not used:
        require(plain==candidate)
    a=inferred(m,plain)
    b=inferred(m,candidate)
    require(all(np.array_equal(v,w) for v,w in zip(a[1:],b[1:],strict=True)))
    changed=np.flatnonzero(a[0]!=b[0]).tolist()
    require(changed==sorted(s["link"] for s in used if s["estimate"]!=s["measured"]))
    for v in used:
        require(b[0][v["link"]]==v["estimate"] and a[0][v["link"]]==v["measured"])
    for side in ("lo","hi"):
        require(all(np.array_equal(v,w) for v,w in zip(inferred(m,plain,side),inferred(m,candidate,side),strict=True)))
    result=dict(mode=m,visits=locked["visits"],projected=len(used),changed=len(changed),
                unchangedBounds=True,unchangedLocations=True,profileRemoved=True)
    if used:
        # Only evidence is passed. The observer has exited; no judge is involved.
        from city_plans import Outlook
        import outlook_packet
        del judge
        bodies=[]
        for report in (plain,candidate):
            plan=Outlook(m,report).solve()
            packets={name:[digest(outlook_packet.encode(value,t)) for t in range(31)]
                     for name,value in plan.results.items()}
            bodies.append((packets,digest(canonical(plan.summary()))))
            del plan
            gc.collect()
        expected={"wait","jet","rod","pump","priority"}
        upper=[q["hi"] for q in plain["evidence"] if q["positive"]]
        if min(upper)<=56.0<max(upper):
            expected.add("tailored")
        require(bodies[0][0].keys()==bodies[1][0].keys()==expected)
        result["actions"]=sorted(expected)
        result["series"]=len(bodies[0][0])
        result["frameDifferences"]=sum(x!=y for k in bodies[0][0] for x,y in
                                      zip(bodies[0][0][k],bodies[1][0][k],strict=True))
        require(result["frameDifferences"]>0)
    require(before==digest(canonical([stream,decisions,locked])) and counts.total()==len(stream))
    return result


if __name__=="__main__":
    os.chdir(ROOT)
    lowbox.enable_cleanup()
    require(install()==OBSERVER)
    rows=[]
    fixtures=list(control())
    for item in (fixtures[1],fixtures[2],fixtures[-1]):
        rows.append(test(item))
        print(rows[-1],flush=True)
    require(rows[1]["projected"]==3 and not rows[0]["changed"] and not rows[2]["changed"])
    export(PUBLIC/"preview.json",dict(observer=OBSERVER,scenarios=rows,extraReadings=0))
