"""V8-M. Fit only after the last V7 decision, in units of sensor resolution.

Transverse projection does not generate evidence. On a short reach we
retain exactly that projection, without shrinkage to either junction.
"""
import math
import numpy as np
from eight_safe import Protected
from eight_location import route,project,sigma_for
from city_map import east,degrees
from seven_release import Controller as Incumbent

MIN_LENGTH=8.0
ROOT_TWO=math.sqrt(2.)

def correction(t):
    # Two times the CDF displacement for a single boundary. A unit
    # length-density prior has a junction mass sigma * sqrt(pi / 2).
    return .5*(math.erfc(t/ROOT_TWO)-math.exp(-.5*t*t))

def section(along,length,sigma):
    if not (math.isfinite(along) and 0.<=length<math.inf and 0.<sigma<math.inf):
        raise ValueError('Invalid measured length')
    if along<=0.:return 0.
    if along>=length:return length
    if length<MIN_LENGTH*sigma:return along
    a=along/sigma
    b=(length-along)/sigma
    shift=correction(a)-correction(b)
    if abs(shift)<1.e-14:return along
    # The median lies in the segment unless a junction has half the
    # posterior mass. Bisection on the segment implements both cases.
    lo,hi=max(-a,-1.),min(b,1.)
    for _ in range(45):
        z=.5*(lo+hi)
        if math.erf(z/ROOT_TWO)<shift:lo=z
        else:hi=z
    return max(0.,min(length,along+sigma*.5*(lo+hi)))

def estimate(x,u,v,sigma):
    if len(u)!=1:return project(x,u,v),False
    d=v[0]-u[0]
    length=float(np.linalg.norm(d))
    if length<MIN_LENGTH*sigma or length<1.e-6:
        return project(x,u,v),False
    unit=d/length
    s=section(float((x-u[0])@unit),length,sigma)
    return u[0]+s*unit,True

def resolve(i,raw,factor,visits,level):
    if visits<=0:raise ValueError('A paid measurement is required')
    u,v=route(i)
    sigma=sigma_for(factor,visits,level)
    point,extended=estimate(east(raw),u,v,sigma)
    return degrees(point).round(7).tolist(),extended,len(u)==1

class Resolved(Protected):
    def report(self):
        row=super().report()
        if self.extension is None:return row
        if self.pending or self.interrupted:raise RuntimeError('Unfinished plan')
        sel=row['selection']
        prefix=sel['reservedVisits']
        if not 0<=prefix<=self.mobileCount:raise RuntimeError('Inconsistent paid itinerary')
        notes=sel['hydraulicSearch']
        raw=dict(notes['raw'])
        proposed={}
        used=set()
        long=set()
        evidence=[]
        for e in row['evidence']:
            i=e['i']
            if i in raw:
                if not e['positive'] or e['p']<.999 or i not in row['points']:
                    raise ValueError('Attempted to change a non-positive link')
                proposed[i],extended,straight=resolve(i,raw[i],self.base.factor,e['visits'],e['mu'])
                if self.mobileCount>prefix and straight:
                    used.add(i)
                    if extended:long.add(i)
                e=dict(e,point=proposed[i] if i in used else raw[i])
            evidence.append(e)
        if set(proposed)!=set(raw):raise RuntimeError('Incomplete measure ledger')
        notes.update(route='M',estimator='resolution',residualVisits=int(self.mobileCount-prefix),
                     fitted=[[int(k),proposed[k]] for k in sorted(proposed)],adopted=sorted(used),
                     longReaches=sorted(long))
        row['evidence']=evidence
        return row

def Controller(mode):
    if mode=='drain':return Resolved()
    if mode=='supply':return Incumbent('supply')
    raise ValueError('Invalid public network')
