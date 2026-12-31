from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

"""Independent negative controls on development receipts. Never train on these."""
from eight_boot import ROOT
from nine_stages import PUBLIC as OUT,PRIVATE as STUDY,export,read,LOCK
def check():return read(LOCK)
from nine_wall import tree
from eight_metric_contract import compare
from nine_contract import validate
from receipts import require,digest,canonical
from copy import deepcopy
import json

def controls():
    plan=check()
    path=STUDY/('nine-pilot-'+tree()[2][:12]+'.json')
    require(digest(path.read_bytes())==plan['pilot'])
    trials=json.loads(path.read_bytes())['tests']
    base=next(q for q in trials if q['mode']=='drain' and q['pct']==37)
    compare(base,base)
    failed=[]
    def reject(title,fn,original=base):
        r=deepcopy(original)
        b=r['arms']['v8']
        s=b['decision']['selection']
        h=s.get('hydraulicSearch')
        fn(b,h)
        # A consistent summary or an updated digest alone cannot replace the
        # original proofs and the exact placement, sequence and cost audit.
        b['lock']=digest(canonical(dict(decision=b['decision'],limitations=b['reasons'])))
        try:
            compare(original,r)
            if h is not None:validate(b,r['missing'])
        except ValueError:failed.append(title)
        else:raise AssertionError('Unexpected acceptance: '+title)
    def reverse(a,h):
        a['plan'][-2:]=a['plan'][-2:][::-1]
    reject('changed requested order',reverse)
    reject('changed local count',lambda a,h:a.update(visits=a['visits']+1))
    reject('changed duration',lambda a,h:a.update(seconds=a['seconds']+1))
    reject('changed charge',lambda a,h:a.update(cost=a['cost']-.1))
    reject('hidden extra reading',lambda a,h:a.update(readings=a['readings']+1))
    reject('changed measured channels',lambda a,h:a.update(channels=a['channels']+1))
    reject('changed local clock',lambda a,h:a['clocks'].__setitem__(0,3))
    reject('lower posterior',lambda a,h:a['decision']['sites'][0].update(p=.99899))
    reject('lower contrast',lambda a,h:a['signal'][0].__setitem__(1,4.749))
    reject('changed severity',lambda a,h:a['decision']['sites'][0].update(level=.7))
    reject('unverified extra location',lambda a,h:a['detected'].append(2**28))
    reject('erased original coordinate',lambda a,h:h['raw'].pop())
    reject('annotation used as a decision',lambda a,h:h['analysis'].update(scope='confirmed'))
    reject('claimed full confidence',lambda a,h:a['decision'].update(confidence=.9999))
    reject('changed segment',lambda a,h:a['decision']['sites'][0].update(i=130001))
    reject('position off confirmed link',lambda a,h:a['decision']['sites'][0].update(point=[110.,22.]))
    reject('changed verification status',lambda a,h:a.update(exact=True))
    reject('changed lost classification',lambda a,h:h['analysis'].update(noResponder=0))
    reject('invalid sensitivity',lambda a,h:h['analysis']['screen'].update(atLeast80=[200000]*8))
    reject('altered empty case',lambda a,h:a.update(mobile=1),trials[0])
    reject('altered full case',lambda a,h:a.update(mobile=1),trials[1])
    reject('altered supply',lambda a,h:a.update(visits=0),trials[-1])
    reject('incorrect residual count',lambda a,h:h.update(residualVisits=99))
    reject('missing advisory location',lambda a,h:h['fitted'].pop())
    reject('advisory off the reach',lambda a,h:h['fitted'][0].__setitem__(1,[110.,22.]))
    reject('unearned position upgrade',lambda a,h:h['adopted'].append(200000))
    reject('forged length classification',lambda a,h:h['longReaches'].append(200000))
    reject('misspecified position law',lambda a,h:h.update(estimator='mixed'))
    def new(fn):
        return lambda a,h:fn(h['analysis']['v9'])
    reject('unpaid observation',new(lambda v:v.update(additionalReadings=1)))
    reject('unverified strength',new(lambda v:v['severity'][0].update(link=2**27)))
    reject('out of interval',new(lambda v:v['severity'][0].update(estimate=0)))
    reject('changed local level',new(lambda v:v['severity'][0].update(measured=.1)))
    reject('altered level order',new(lambda v:v['severity'].reverse()))
    reject('fake rival',new(lambda v:v['contrast']['candidates'][0]['competitor'].__setitem__(0,500000)))
    reject('fake paid panel',new(lambda v:v['contrast']['candidates'][0].update(paidRows=17000)))
    reject('changed yield',new(lambda v:v['contrast']['candidates'][0].update(projectedYield=2)))
    reject('altered order',new(lambda v:v['priority'].reverse()))
    reject('false claim',new(lambda v:v.update(scope='direct-confirmation')))
    reject('changed model version',new(lambda v:v.update(version=7)))
    reject('impossible separation',new(lambda v:v['contrast']['candidates'][0]['nearestSigma'].__setitem__(0,-1)))
    reject('modified margin',new(lambda v:v['contrast'].update(nominalCut=.1)))
    return dict(fixture=plan['pilot'],independent=True,controls=len(failed),rejected=failed)

if __name__=='__main__':
    result=controls()
    export(OUT/'negative-controls.json',result)
    print('rejected',result['controls'],'mutations')
