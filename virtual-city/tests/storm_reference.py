"""Binary double-precision reference exported to tests/storm.mjs over stdout."""
import json
import sys
import numpy as np
from harbour.flood.hydro import A, Case, CLEAR, D, Pulse, route, rain_line


def sample(event):
    cells=tuple((v["site"],v["rain"]) for v in event.get("cells",()))
    case=Case(event["site"],event["clog"]) if event["clog"] else Case(CLEAR,0)
    if "points" in event:
        case=Case.from_points((q["site"],q["clog"]) for q in event["points"])
    origins=tuple((v["site"],*v["at"]) for v in event.get("cells",()) if v.get("at"))
    cell=Pulse(event["rain"],event.get("centre",CLEAR),cells,origins)
    rain=rain_line(cell,900)
    p=route((case,),rain,catchment=A*cell.weights())
    depth=p.depths(slice(None))
    ratio=np.minimum(depth/D,1.)
    full=np.broadcast_to(p.capacity,p.volume.shape)
    fields=np.stack((depth,ratio,p.flow,full,p.spill,p.volume),axis=-1)
    return fields.astype("<f8").tobytes()


if __name__=="__main__":
    for scenario in json.load(sys.stdin):
        sys.stdout.buffer.write(sample(scenario))
