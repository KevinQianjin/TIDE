"""Independent, fail-closed comparison of completed drain traces.

Only the host runs this code, after both answers are locked. Site zero is
valid. Each local visit has a sampling program (not a timestamp) and raw
readings are represented by a billable count. A repeat consumes a new slot.
"""
from collections import Counter
from math import isfinite
from receipts import require
from route_value import VISIT
from blind_engine import LIMIT
from selection import MOBILE_LIMIT


def inspect(a):
    plan=a["plan"]
    path=a["mobilePlan"]
    clocks=a["clocks"]
    local=[i for i in plan if i>=0]
    require(all(type(i) is int for i in plan+path+clocks))
    require(len(plan)==a["steps"]<=LIMIT==204 and len(path)==a["mobile"]<=MOBILE_LIMIT==24)
    require(len(local)==len(clocks)==a["visits"] and all(i>=0 for i in path))
    require(max(Counter(local).values(),default=0)<=3)
    require(plan[len(plan)-len(path):]==path and set(path).isdisjoint(plan[:len(plan)-len(path)]))
    require(clocks[len(clocks)-len(path):]==[4]*len(path))
    cert=dict(a["signal"])
    names=set(a["detected"])
    require(len(cert)==len(a["signal"])==len(names)==len(a["detected"]) and set(cert)==names)
    require(all(i in local and type(i) is int and isfinite(cert[i]) and cert[i]>=4.75 for i in names))
    when=a["foundAt"]
    require(len(when)==a["recovered"]==len(set(x for x,_ in when))==len(set(i for _,i in when)))
    require(when==sorted(when))
    for at,link in when:
        require(type(at) is int and type(link) is int and 1<=at<=len(path))
        require(path[at-1]==link and link in names)
    return cert


def compare(old,new,reserved):
    """Protect the entire incumbent schedule including its final recheck."""
    before,after=inspect(old),inspect(new)
    b=old["mobile"]
    require(type(reserved) is int and reserved==b,"Incorrect incumbent visit count")
    extra=new["mobile"]-b
    require(extra>=0)
    for key in ("plan","clocks","mobilePlan"):
        require(len(new[key])==len(old[key])+extra and new[key][:len(old[key])]==old[key],
                "Incumbent trace changed: "+key)
    require(new["remote"]==old["remote"] and new["channels"]==old["channels"])
    require(new["readings"]-old["readings"]==10*extra)
    require(new["seconds"]-old["seconds"]==12*extra)
    require(abs(new["cost"]-old["cost"]-VISIT*extra)<1.e-6 and VISIT==4.6)
    require(all(after.get(i)==z for i,z in before.items()),"Lost or altered confirmed evidence")
    require([x for x in new["foundAt"] if x[0]<=b]==old["foundAt"])
    added=new["mobilePlan"][b:]
    require(not set(added).intersection(old["mobilePlan"]),"Reserved visits re-billed")
    require(set(after)-set(before)<=set(added))
    require(new["hits"]-old["hits"]==new["recovered"]-old["recovered"]>=0)
    require(new["false"]>=old["false"])
    if not extra:
        require(old==new,"Unchanged path must reproduce the same result")
