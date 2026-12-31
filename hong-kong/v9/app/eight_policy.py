"""HK V8-A. Same readings, same proof rules, a pathwise inspection guard.

Only the drainage residual search is replaced. Preserve the entire v6
chronology. While actions coincide with v7, the public state is identical.
One terminal substitution is allowed AFTER v7 has requested a paid visit.
The retained visit may itself be inconclusive. No further visits then.
"""
import copy
from types import SimpleNamespace
import numpy as np
from selection import MOBILE_LIMIT
from seven_release import Controller as Incumbent
from seven_observer import Acquisition
from seven_inverse import known_response, components
from eight_bank import Panel
from eight_graph import scores,BRANCHES,weights
from eight_posterior import Factor,infer_scale

# These are acquisition rules only. No threshold in the verification chain
# may read these values. A neural score never updates a measurement posterior.
# Terminal acquisition calibration, derived from the held-out commissioning
# panels in tools/eight_tune.py. The posterior still caps the logit correction.
RATIO=1.25
IMMEDIATE=4.
FLOOR=.001
NEURAL_SHARE=1.


def odds(p):
    p=np.clip(p,1.e-12,1.-1.e-12)
    return np.log(p)-np.log1p(-p)


class Board:
    """An advisory posterior on the *same* already paid, public observations."""
    def __init__(self,field):
        p=field.proposal
        self.obs=p.obs
        self.reference=p.reference
        self.geometry=Panel(field.route.live,p.obs[0],p.reference)
        self.scale=infer_scale(self.obs,field.route.noise)
        self.version=None
        self.first=None
        self.regions=0
        self.models=0
        self.updates=0
        self.rebuild(field)

    def rebuild(self,field):
        stamp=tuple(sorted(field.confirmed.items()))
        if self.version==stamp:return
        self.version=stamp
        known=known_response('drain',self.obs,self.reference,field.confirmed)
        keys,x,g=self.geometry.bank(self.obs,self.scale,known,field.excluded)
        self.prob=dict(zip(map(int,keys),map(float,scores(x,g)))) if len(keys) else {}
        self.groups={}
        self.updates+=1
        order=list(dict.fromkeys([*map(int,keys),*map(int,field.pool[:24])]))
        eligible=[i for i in order if not self.geometry.dark[i] and i not in field.excluded]
        self.candidates=eligible
        if self.first is None:self.first=eligible
        topology=components()
        rows=topology[self.obs[0]]
        for i in eligible:
            c=int(topology[i])
            self.groups.setdefault(c,[]).append(i)
        self.factors=[]
        for c,pool in self.groups.items():
            region=Factor(self.reference,self.obs,np.flatnonzero(rows==c),pool,field.confirmed,self.scale).fit()
            self.factors.append(region)
            self.regions+=1
            self.models+=len(region.entries)

    def rank(self,field):
        self.rebuild(field)
        out=[]
        for fac in self.factors:
            for i,e in fac.acquisition(field.negative).items():
                if i in field.excluded:
                    continue
                p=e['probability']
                # Calibrated advice on one candidate. Convex interpolation on
                # logits (never multiplying two likelihoods for the same data).
                net=self.prob.get(i,p)
                margin=float(np.clip(odds(net)-odds(p),-2.5,2.5))
                vote=float(1./(1.+np.exp(-np.clip(odds(p)+NEURAL_SHARE*margin,-32.,32.))))
                cost=1.+.35*e['weak']*np.clip(self.scale-1.,0.,1.)
                value=vote/cost
                out.append((float(value),i,float(p),float(e['two']),float(e['ppc']),float(net)))
        return sorted(out,key=lambda a:(-round(a[0],12),a[1]))

    def summary(self):
        return dict(proposals=self.first,solver='components',head=BRANCHES[int(weights()['choice'])],
            support=int(len(self.geometry.keys)),offPanel=int((self.geometry.dark&self.geometry.hidden).sum()),
            factors=self.regions,hypotheses=self.models,updates=self.updates,
            scale=round(float(self.scale),5))


def if_negative(field,site):
    """Planning counterfactual only. Never a certificate of future resources."""
    hypothetical=copy.copy(field)
    hypothetical.negative=field.negative|{site}
    hypothetical.excluded=field.excluded|{site}
    hypothetical.route=SimpleNamespace(attempted=field.route.attempted+1)
    hypothetical.prob=field.prob.copy()
    hypothetical.score=field.score.copy()
    Acquisition.reweight(hypothetical)
    return int(hypothetical.listed[0]) if len(hypothetical.listed) else None


class Guard(Acquisition):
    def __init__(self,incumbent):
        # Continue the exact state that already passed the v6 prefix.
        self.__dict__.update(vars(incumbent))
        self.board=None
        self.fork=None
        self.end=False
        self.evaluated=0
        self.route_trace=[]

    def reweight(self):
        if self.end:
            raise RuntimeError('No funding beyond a terminal replacement')
        super().reweight()
        if not len(self.listed):
            return
        i=int(self.listed[0])
        if self.board is None:self.board=Board(self)
        ranked=self.board.rank(self)
        if not ranked:
            return
        current=next((e for e in ranked if e[1]==i),None)
        if current is None:
            # Out of the explicit factor graph, keep the incumbent.
            return
        self.evaluated+=1
        best=ranked[0]
        nxt=None if self.route.attempted+1>=MOBILE_LIMIT else if_negative(self,i)
        # If continuation has material value, keep the option to continue.
        # Early deviation must dominate ALL remaining ranked possibilities.
        late=nxt is None
        hurdle=max(FLOOR,RATIO*current[0])
        if not late:
            hurdle=max(.04,IMMEDIATE*sum(x[0] for x in ranked[1:]))
        change=best[1]!=i and best[0]>=hurdle
        self.route_trace.append([int(self.route.attempted),i,best[1],round(current[0],8),
            round(best[0],8),bool(late),bool(change)])
        if not change:return
        j=best[1]
        if (self.route.live[j] or j in self.excluded or self.board.geometry.dark[j] or self.route.attempted>=MOBILE_LIMIT):
            raise RuntimeError("Unfunded or ineligible visit")
        self.fork=dict(step=int(self.route.attempted)+1,reference=i,selected=j,
            physical=round(best[2],8),planning=round(best[0],8),reason='terminal')
        self.end=True
        self.listed=np.array([j],dtype='i4')
        self.prob[j]=best[0]
        self.score[j]=np.log(best[0])
        self.lead=[[x[1],round(x[0],6)] for x in ranked[:8]]
        self.opportunity=dict(acquire=round(best[2],9),value=round(best[0],9),
                              issued=int(self.route.attempted),contrast=0.)

    def billing(self):
        out=super().billing()
        info=dict(revision=8,route='A',evaluations=self.evaluated,terminal=self.fork)
        if self.board is not None:
            info.update(self.board.summary())
        if self.route_trace:
            info['choices']=self.route_trace
        out['hydraulicSearch']=info
        return out


class Drain(Incumbent):
    """One numeric observer. No case options, cap, known answers or history."""
    def __init__(self):
        super().__init__('drain')

    def recompute(self):
        super().recompute()
        if type(self.field) is Acquisition:
            if self.prefix is None or self.preserving or not self.use_pulse:
                raise RuntimeError('Unfinished mandatory work')
            self.field=Guard(self.field)
            self.base.fleet.field=self.field

    def dispatch(self):
        if isinstance(self.field,Guard) and self.field.end:
            self.active=self.pending=None
            self.field.listed=np.empty(0,dtype='i4')
            self.field.lead=[]
            return
        super().dispatch()


def Controller(mode):
    # Preserve the exact public v7 class for water supply. Drainage that has
    # no missing responses never enters the new post-prefix branch.
    if mode=='drain':return Drain()
    if mode=='supply':return Incumbent(mode)
    raise ValueError('Unknown network')
