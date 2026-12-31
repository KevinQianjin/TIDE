"""Post-observation diagnostic support for drainage.

Only paid survey and local readings and fixed public physics enter here.
No grade, verdict, location or action depends on these diagnostic indicators.
"""
from statistics import NormalDist
from types import SimpleNamespace
import numpy as np
from seven_inverse import components
from eight_policy import Board

LEVELS=(1,5,9,15,25,50,75,100)
POWER=.80
FAMILY=.01
GAIN=.026

def norm_data(panel,obs,scale):
    """Single-source nominal whitened norm and random gain variance.

    A calibration term is shared between the distinct epochs in one channel.
    Power sums over the hidden link, drift sums squared channel powers.
    Delayed repeated observations enter only once.
    """
    ids,lag,grade,_,_=obs
    if not np.array_equal(panel.rows,ids):raise ValueError('Invalid field')
    delayed=np.asarray(lag,dtype=int)[panel.r]
    z=grade[panel.r].astype(float)/scale
    v=panel.by_lag[delayed,panel.i,:6].astype(float).reshape(-1,3,2)
    energy=np.sum(v*v,axis=1)*np.square(z[:,None])
    count=len(panel.keys)
    total=np.bincount(panel.dense,energy.sum(axis=1),minlength=count)
    gain=np.bincount(panel.dense,(energy*energy).sum(axis=1),minlength=count)
    drift=np.divide(gain,total,out=np.zeros_like(gain),where=total>0)*GAIN**2
    return np.sqrt(total),drift

def detection(panel,obs,scale,open_sites):
    """Diagnostic sensitivity to one isolated restriction in a nominal network.

    Unknown positions form one family. The nominal false-alarm cutoff
    includes all missing sites before any data-dependent filtering.
    This is not a bound for a multi-fault incident or a diagnosis.
    """
    if np.any(open_sites&~panel.hidden):raise ValueError('Expected a silent link')
    norm,drift=norm_data(panel,obs,scale)
    k=panel.keys
    t=NormalDist().inv_cdf(1.-FAMILY/max(1,panel.hidden_count))
    z=NormalDist().inv_cdf(POWER)
    curves=[]
    for q in LEVELS:
        a=q/(100.-q*panel.lever[k])
        resolved=(a*norm-t)>=z*np.sqrt(1.+a*a*drift)
        curves.append(int(np.count_nonzero(resolved&open_sites[k])))
    if curves!=sorted(curves) or curves[-1]>int((open_sites&~panel.dark).sum()):
        raise ValueError('Inconsistent sensitivity curve')
    return dict(level=list(LEVELS),atLeast80=curves,threshold=round(t,6),family=FAMILY,
          coverage=POWER,gain=GAIN,assumption='nominal-single-source',unit='links')

def describe(policy):
    if policy.pending or policy.interrupted or not policy.use_pulse or not policy.field:
        raise ValueError('Expected a completed partial survey')
    src=policy.field
    p=src.proposal
    ref=p.reference if hasattr(p,'reference') else p.ref
    done={i for i,m in policy.mobile.items() if m.verdict in ('confirmed','negative')}
    negatives={i for i,m in policy.mobile.items() if m.verdict=='negative'}
    # Copy the paid evidence into an advisory view. Never call dispatch.
    view=SimpleNamespace(route=policy.selector,confirmed=policy.supported(),
           negative=negatives,excluded=set(policy.mobile),pool=src.pool.copy(),
           proposal=SimpleNamespace(obs=p.obs,reference=ref))
    board=Board(view)
    ranking=board.rank(view)
    panel=board.geometry
    g=components()
    live=policy.selector.live
    off=np.bincount(g,weights=live)[g]==0
    unresolved=panel.hidden.copy()
    if done:unresolved[list(done)]=False
    total=int(unresolved.sum())
    eligible=unresolved&~panel.dark
    absent=int((unresolved&off).sum())
    orphan=int((unresolved&panel.dark&~off).sum())
    indirect=int(eligible.sum())
    if total!=absent+orphan+indirect or any(not eligible[r[1]] for r in ranking):
        raise ValueError('Unresolved coverage inconsistency')
    # These are acquisition scores, conditional on a finite shortlist.
    # No candidate is included in the report's local positive evidence.
    take=[dict(link=i,value=round(value,8),physical=round(posterior,8),
               fit=round(ppc,5),twoVisit=round(two,8))
          for value,i,posterior,two,ppc,_ in ranking[:5]]
    info=board.summary()
    info.pop('proposals')
    info.update(scope='advice-only',unresolved=total,certifiedLocal=len(done),
        unvisited=int(panel.hidden_count-len(policy.mobile)),noResponder=absent,
        outsideActive=orphan,indirect=indirect,
        screen=detection(panel,p.obs,board.scale,unresolved),
        alternatives=take,pool=len(ranking))
    return info
