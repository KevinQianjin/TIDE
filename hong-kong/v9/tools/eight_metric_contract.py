from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

"""Audit of M against V7. No changes to the historical grading routines."""
from eight_boot import ROOT
import copy
import numpy as np
from receipts import require,canonical,digest
from eight_contract import audit as complete
from blind_judge import score
from city_map import east,segment_distance
from eight_location import route,project,sigma_for
from eight_metric import resolve

def compare(before,after):
    require(before['identity']==after['identity'] and before['survey']==after['survey'])
    require(all(before[k]==after[k] for k in ('mode','pct','pattern','noise','levels','responders','response','missing','truth')))
    ref=before['arms']['v7']
    cur=after['arms']['v8']
    if after['mode']!='drain' or after['pct'] in (0,100):
        require(ref==cur,'Unexpected change outside a partial drainage condition')
        return
    # The original unfitted decision and limitations must be exactly
    # recoverable. This comparison never substitutes a record into scoring.
    a,b=ref['decision'],cur['decision']
    new=b['selection']['hydraulicSearch']
    require('hydraulicSearch' not in a['selection'])
    require(new['revision']==8 and new['route']=='M' and new['terminal'] is None and new['estimator']=='resolution')
    require(new['raw']==[[p['i'],p['point']] for p in a['sites']])
    require({k:v for k,v in b['selection'].items() if k!='hydraulicSearch'}==a['selection'])
    require(all(a[k]==b[k] for k in a if k not in ('sites','selection')) and set(a)==set(b))
    require(set(cur)==set(ref) and all(ref[k]==cur[k] for k in ref if k not in ('lock','metres','decision')))
    remaining=cur['mobile']-a['selection']['reservedVisits']
    require(type(new['residualVisits']) is int and new['residualVisits']==remaining and remaining>=0)
    if not remaining:
        from seven_validate import filter_arm
        require(filter_arm(ref)==filter_arm(cur),'Unchanged V6 itinerary must be exact')
    require([s[0] for s in new['fitted']]==[v[0] for v in new['raw']])
    fitted=dict(new['fitted'])
    expected=sorted(i for i in fitted if remaining and len(route(i)[0])==1)
    require(new['adopted']==expected,'Unfunded or curved-link fit')
    long=new['longReaches']
    require(long==sorted(set(long)) and set(long)<=set(expected))
    for x,y in zip(a['sites'],b['sites'],strict=True):
        require(set(x)==set(y) and all(x[k]==y[k] for k in x if k!='point'))
        proposed=fitted[y['i']]
        require(y['point']==(proposed if y['i'] in expected else x['point']))
        require(len(proposed)==2 and np.isfinite(proposed).all())
        # Reproduce the point with the V7 estimate of the noise and the
        # paid site count, never the hidden scenario's noise or location.
        i=x['i']
        # The released selection retains only three decimals. Verify either
        # rounding side if an estimate is exactly on a classification edge.
        z=float(a['selection']['noise'])
        nearest=lambda value:min((1.,1.5,2.),key=lambda w:abs(value-w))
        plausible={nearest(z+q) for q in (-.0005,.0005)}
        for factor in sorted(plausible):
            calculated,extended,straight=resolve(i,x['point'],factor,x['visits'],x['level'])
            if proposed==calculated and ((i in long)==(extended and i in expected)):break
        else:require(False,'Wrong resolution or altered on-link coordinate')
        xy=east(proposed)
        start,end=route(i)
        y0=project(east(x['point']),start,end)
        margin=.2*sigma_for(factor,x['visits'],x['level']) if extended else 0.
        require(np.linalg.norm(xy-y0)<=.01+margin,'Unexpected posterior displacement')
        d,_=segment_distance(xy,start,end)
        require(d.min()<=.02**2,'Estimate off the confirmed reach')
    meta=new['analysis']
    require(meta['scope']=='advice-only')
    require(0<=meta['unvisited']<=meta['unresolved']==a['selection']['blindLinks'])
    require(meta['unresolved']+meta['certifiedLocal']==a['unknown'])
    require(meta['unvisited']+len(set(cur['mobilePlan']))==a['unknown'])
    require(meta['noResponder']+meta['indirect']+meta['outsideActive']==meta['unresolved'])
    require(all(meta[k]>=0 for k in ('noResponder','indirect','outsideActive','certifiedLocal')))
    s=meta['screen']
    require(s['level']==[1,5,9,15,25,50,75,100] and len(s['atLeast80'])==8 and s['family']==.01 and s['coverage']==.8)
    require(s['atLeast80']==sorted(s['atLeast80']) and 0<=s['atLeast80'][0]<=s['atLeast80'][-1]<=meta['indirect'])
    advice=[q['link'] for q in meta['alternatives']]
    require(len(advice)==len(set(advice))==min(5,meta['pool']))
    require(set(advice).isdisjoint(set(cur['mobilePlan'])|set(cur['detected'])))
    for p in meta['alternatives']:
        require(0<=p['value']<=1 and 0<=p['physical']<=1 and 0<=p['twoVisit']<=2 and p['fit']>=0)
    return True

def audit(c,r):
    # Grade the exact unmodified M lock with every old threshold including
    # the original V5 and V7 checks, then verify full V7 dispatch equivalence.
    for k,x in r['arms'].items():
        complete(c,dict(r,arms={k:x}))
    if 'v7' in r['arms']:compare(r,r)
    return True
