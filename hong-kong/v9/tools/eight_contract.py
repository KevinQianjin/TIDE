from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
"""V8 judge-side fail-closed audit. Never part of the public model."""
from eight_boot import ROOT
from receipts import canonical,digest,require
from seven_validate import restore_v7, filter_arm
from seven_guard_check import inspect
from blind_judge import score
from collections import Counter
from city_map import arrays
from verify_selection import responding
from six_field import ACTIVE
from model_field import FIELD
import numpy as np

def context(c,r):
    require(r['identity']==digest(canonical(c)))
    require(all(r[k]==c[k] for k in ('j','mode','pattern','noise','pct','suite')))
    m=c['mode']
    n=len(arrays(m)['a'])
    k=len(arrays(m+'_survey')['pairs'])
    truth=c['world']['sites']
    require(r['truth']==[q[0] for q in truth] and r['levels']==[q[1] for q in truth])
    require(r['responders']==(k*c['pct']+50)//100)
    live=responding(c,r['responders'])
    require(r['response']==int(live.sum()))
    require(r['missing']==[i for i in r['truth'] if not live[i]])
    return n,k,live

def audit(c,r):
    n,k,live=context(c,r)
    for arm,a in r['arms'].items():
        require(arm in ('v7','v8','v8b'))
        # Change only the arm lookup name for the original ACTIVE verifier.
        # The locked decision, proof, threshold and all other fields are original.
        view=dict(r,arms={'v7':a})
        require(view['arms']['v7'] is a)
        restore_v7(view,'v7',n,k,live)
        inspect(a)
        check=score(c['mode'],a['decision'],c['world'])
        require(all(a[q]==check[q] for q in ('exact','matched','hits','false')))
        require(a['mae']==check['severityMAE'] and a['metres']==check['distanceMAE'])
        require(a['seconds']==sum(360 if i in (ACTIVE,FIELD) else 10 if i<0 else 12 for i in a['plan']))
        require(all(a['mobilePlan'][j-1]==i for j,i in a['foundAt']))
        require(not any(live[i] for i in a['mobilePlan']))
        if r['pct']==0:
            require(not a['detected'] and a['steps']==a['cost']==0)
        if 0<r['pct']<100:
            require(str(ACTIVE) in r['survey'] and not a['exact'])
        require(a['recovered']==len(set(a['detected'])&set(r['missing'])))
    if {'v7','v8'}<=r['arms'].keys():compare(r,r)
    return True

def compare(before,after):
    require(before['identity']==after['identity'])
    require(before['survey']==after['survey'],'Unmatched actual remote observations')
    require(all(before[k]==after[k] for k in ('mode','pct','noise','pattern','truth','levels','missing','responders','response')))
    a=before['arms']['v7']
    b=after['arms']['v8']
    require(all(a[k]==b[k] for k in ('remote','channels','shape')))
    require(all(b[k]<=a[k] for k in ('steps','visits','mobile','readings','seconds','cost')))
    require(a['visits']-a['mobile']==b['visits']-b['mobile'])
    saved=a['mobile']-b['mobile']
    require(a['steps']-b['steps']==saved and a['visits']-b['visits']==saved)
    require(a['seconds']-b['seconds']==12*saved and a['readings']-b['readings']==10*saved)
    require(abs(a['cost']-b['cost']-4.6*saved)<1.e-6)
    if before['mode']!='drain' or before['pct'] in (0,100):
        require(a==b,'Unauthorised change outside residual drainage')
        return
    sel=b['decision']['selection']
    reserved=sel['reservedVisits']
    require(a['decision']['selection']['reservedVisits']==reserved)
    require(0<=reserved<=b['mobile'])
    require(a['mobilePlan'][:reserved]==b['mobilePlan'][:reserved])
    require([x for x in a['foundAt'] if x[0]<=reserved]==[x for x in b['foundAt'] if x[0]<=reserved])
    run=sel.get('hydraulicSearch',{})
    fork=run.get('terminal')
    if not fork:
        require(filter_arm(a)==filter_arm(b),'Divergence without a funded terminal decision')
    else:
        j=b['mobile']
        require(j==fork['step'] and j>reserved)
        require(a['mobilePlan'][j-1]==fork['reference'] and b['mobilePlan'][j-1]==fork['selected'])
        require(fork['selected']!=fork['reference'] and fork['selected'] not in b['mobilePlan'][:-1])
        require(a['plan'][:b['steps']-1]==b['plan'][:-1])
        require(a['clocks'][:b['visits']]==b['clocks'])
        require([x for x in a['foundAt'] if x[0]<j]==[x for x in b['foundAt'] if x[0]<j])
        known={site for t,site in a['foundAt'] if t<j}
        require(known<=set(b['detected']))
    return True

def isolation(proofs,public,arms,count,mode,control):
    require(len(proofs)==len(arms) and set(arms)=={p['arm'] for p in proofs})
    for p in proofs:
        require(p['public']==public['public'] and p['files']==public['files'])
        require(p['controller']==(control if p['arm']=='v7' else public['code']))
        require(p['mode']==mode and p['jobLimit']==1 and p['capabilities']==0 and not p['packageOptOut'])
        require(p['cases']==count)
        for field in ('appContainer','outsideDenied','networkDenied','writeDenied','cleanExit','profileRemoved'):
            require(p[field] is True,'Isolation or cleanup failure: '+field)
