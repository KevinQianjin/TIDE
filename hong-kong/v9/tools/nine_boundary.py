from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
"""Exercise the actual V9 desktop broker and paired hidden-world invariance."""
from eight_boot import ROOT
from nine_stages import PUBLIC as OUT,PRIVATE as STUDY,export
from receipts import require,digest,canonical
from seven_pair import Pair
from eight_trials import jobs,schedule
from nine_smoke import control
from nine_wall import tree
from seven_inverse import components
from blind_engine import Broker
from collections import Counter
import hashlib,copy,json
import chamber,nine_public as eight_public,lowbox
import numpy as np

def play(case,code):
    judge=Pair(case,'network')
    engine=Broker(case['mode'],'adaptive',selection='seven')
    counts=Counter()
    record=hashlib.sha256()
    try:
        while engine.request:
            q=engine.request
            i=q['site']
            raw=judge.receive(q,counts[i])
            counts[i]+=1
            record.update(canonical(q).encode('ascii'))
            record.update(np.asarray(raw,'<i4').tobytes())
            engine.submit(raw)
        locked=engine.locked.copy()
        proof=locked.pop('isolation')
    finally:
        engine.close()
    require(not lowbox.LIVE and not lowbox.OWNED)
    require(proof['code']==code and proof['appContainer'] and proof['profileRemoved'])
    require(proof['capabilities']==0 and proof['jobLimit']==1 and not proof['packageOptOut'])
    for field in ('writeDenied','networkDenied','outsideDenied'):require(proof[field])
    return dict(instrument=proof,ledger=record.hexdigest(),decision=digest(canonical(locked)),
        steps=locked['actions'],visits=locked['visits'],status=locked['status']),locked

def main():
    lowbox.enable_cleanup()
    data=json.loads((STUDY/('nine-pilot-'+tree()[2][:12]+'.json')).read_bytes())
    cases=list(control())
    known={digest(canonical(c)):a['arms']['v8'] for c,a in zip(cases,data['tests'],strict=True)}
    zero,full,alt,*_,supply=cases
    pilot=jobs('pilot',schedule('pilot'))
    dark=None
    for x in pilot:
        if x['pattern']!='cluster' or not x['world']['sites']:continue
        m=Pair(x,'network')
        comp=components()
        black=np.bincount(comp,weights=m.online)
        cand=[k for k,entry in enumerate(x['world']['sites']) if not black[comp[entry[0]]]]
        if cand:
            dark=x
            undisclosed=copy.deepcopy(x)
            del undisclosed['world']['sites'][cand[0]]
            break
    require(dark is not None)
    zero,full,*_,supply=control()
    zero2=copy.deepcopy(zero)
    zero2['world']=copy.deepcopy(alt['world'])
    zero2['noise']=150 if zero['noise']!=150 else 200
    zero2['world']['weather']=219 if zero['world']['weather']!=219 else 0
    code=tree()[4]
    baseline=chamber.fingerprint(selection='seven')
    base_empty,prior_zero=play(zero,baseline)
    require(not prior_zero['actions'] and not prior_zero['sites'] and prior_zero['unknown']==135248)
    require(eight_public.install()==code)
    manifest=chamber.manifest(selection='seven')
    require(all(not k.startswith(('tools/','evidence/','reports/','web/','.run/')) for k in manifest))
    require(not any('judge' in k or 'challenge_sensor' in k or 'city_plant' in k or
                    'eight_boot' in k or 'bench' in k for k in manifest))
    tests={}
    for tag,v in (('partial',alt),('dark',dark),('darkTwin',undisclosed),
                  ('empty',zero),('emptyTwin',zero2),('complete',full),('supply',supply)):
        r,details=play(v,code)
        tests[tag]=r
        print(tag,r['status'],r['steps'],flush=True)
        if tag in ('partial','empty','complete','supply'):
            expect=dict(known[digest(canonical(v))]['decision'])
            expect.pop('isolation')
            if tag=='empty':
                # The unchanged broker closes before ever sending an empty
                # array. The batch channel sends [] to end that trial. The
                # stock desktop and the new desktop must still match exactly.
                require(details==prior_zero)
                require(expect['selection']['stage']=='probe' and expect['selection']['blindLinks']==135248)
                require(details['selection']['stage']=='stopped' and details['selection']['blindLinks']==0)
                expected_desktop=dict(expect,selection=dict(expect['selection'],stage='stopped',blindLinks=0))
                require(details==expected_desktop)
            else:
                require(details==expect,'Public desktop and study differ')
            if tag=='partial':
                require(details['selection']['hydraulicSearch']['route']=='M')
            else:
                require('hydraulicSearch' not in details['selection'])
    for a,b in [('dark','darkTwin'),('empty','emptyTwin')]:
        require(digest(canonical(tests[a]))==digest(canonical(tests[b])))
    doc=dict(observer=code,publicFiles=len(manifest),tests=tests,twins=2,identical=True,
             desktopEqualsBatchWithResponses=True,allProfilesRemoved=not lowbox.LIVE,
             noResponse=dict(baseline=base_empty,identicalToStockDesktop=True,
                 actions=0,confirmed=0,unknown=prior_zero['unknown'],
                 differentMetadataFromBatch={'stage':['stopped','probe'],'blindLinks':[0,135248]}))
    export(OUT/'boundary.json',doc)
    print('BOUNDARY PASS',len(tests),len(manifest),code)

if __name__=='__main__':main()
