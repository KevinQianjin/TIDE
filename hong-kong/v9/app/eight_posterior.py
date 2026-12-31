"""Drainage-only posterior refit on an observed, connected hydraulic region.

Exact Woodbury conditioning on estimated local restrictions, a healthy
hypothesis, all 100 single-site amplitudes per shortlisted link, and joint
candidate pairs. The response is simultaneous, not a sum of independent
single-incident predictions. No observation is counted twice. This posterior
only proposes where to visit. Every positive still needs the local gate.
"""
from itertools import combinations
import numpy as np
from eight_physics import lookup, gradient
from six_field import wet
from seven_inverse import components
from field_match import innovations

GRID=np.arange(1.,101.)*.01
MASS=np.full(100,.009)
MASS[:9]+=.1/9.
LOG_RISK=-np.log(30000.)
GAIN=.026**2
PAIR_BINS=np.array([0,1,2,3,5,7,9,13,18,25,33,43,53,65,76,85,92,96,98,99,100])
PAIR_MASS=np.add.reduceat(MASS,PAIR_BINS[:-1])
PAIR_GRID=np.add.reduceat(GRID*MASS,PAIR_BINS[:-1])/PAIR_MASS


def normalise(log):
    peak=float(np.max(log))
    mass=np.exp(log-peak)
    total=np.sum(mass)
    return peak+np.log(total),mass/total


def infer_scale(obs,estimate):
    """Robust independent scale estimate from the first independent frame.

    Every lag class receives the first epoch. Locations, clocks and settings
    never enter a calibration. Guard against sparse or contaminated panels.
    """
    prior=float(np.clip(estimate or 1.,.9,2.4))
    _,_,grade,y,_=obs
    if len(grade)<64:return prior
    z=y[:,0]*grade[:,None]/np.sqrt(.42**2+.77**2)
    other=float(np.median(np.abs(z))/.67448975)
    alpha=min(.75,len(grade)/16000.)
    return float(np.clip((1.-alpha)*prior+alpha*np.clip(other,prior-.09,prior+.09),.90,2.4))


def factor_template(ref,rows,active,known,levels):
    """Schur complement of known sources; exact even when they interact."""
    known=np.asarray(known,dtype='i4')
    active=np.asarray(active,dtype='i4')
    q=wet()
    sites=np.r_[known,active]
    k=lookup(sites,sites)[:,:,1]
    r=lookup(sites,rows)
    r[:,:,1]-=rows[:,None]==sites[None,:]
    r[:,:,1]*=1000.*q['conduct'][rows,None]
    h=gradient(ref,sites)
    d=len(known)
    if d==0:
        return np.zeros((len(rows),3,2)),r,h,k
    f=np.clip(np.asarray(levels,float)*.01,0.,1.)
    a=np.linalg.solve(np.eye(d)-f[:,None]*k[:d,:d],np.diag(f))
    source=a@h[:d]
    mixing=a@k[:d,d:]
    fixed=np.einsum('rsc,st->rtc',r[:,:d],source)
    r=r[:,d:]+np.einsum('rsc,sj->rjc',r[:,:d],mixing)
    return fixed,r,h[d:]+k[d:,:d]@source,k[d:,d:]+k[d:,:d]@mixing


def predict_pair(fractions,k,h):
    """Batch of two-site simultaneous physical solutions."""
    u,v=fractions[:,0],fractions[:,1]
    a=1.-u*k[0,0]
    b=-u*k[0,1]
    c=-v*k[1,0]
    d=1.-v*k[1,1]
    det=a*d-b*c
    if not np.all(det>0.):
        raise ValueError("Unstable coupled restrictions")
    x=((d*u)[:,None]*h[0]-(b*v)[:,None]*h[1])/det[:,None]
    y=((a*v)[:,None]*h[1]-(c*u)[:,None]*h[0])/det[:,None]
    return np.stack((x,y),axis=1)


def nll(y,m):
    """Per-channel -2 log likelihood, marginalising shared gain drift."""
    power=np.sum(m*m,axis=-1)
    diff=y-m
    cross=np.sum(diff*m,axis=-1)
    return np.sum(diff*diff,axis=-1)-GAIN*cross**2/(1+GAIN*power)+np.log1p(GAIN*power)


class Factor:
    """Posterior factor conditioned on public data and previous confirmations."""
    def __init__(self,ref,obs,where,active,known,scale):
        self.sites=active=np.asarray(active,dtype='i4')
        ids,lag,grade,raw,_=obs
        rows=ids[where]
        comp=components()
        if not len(active) or not len(rows) or not np.all(comp[rows]==comp[active[0]]) or not np.all(comp[active]==comp[active[0]]):
            raise ValueError('Factor outside one observed component')
        keep=np.array([i for i in known if comp[i]==comp[active[0]]],dtype='i4')
        fixed,r,self.h,self.k=factor_template(ref,rows,active,keep,[known[i] for i in keep])
        delay=lag[where].astype(int)
        slots=np.maximum(0,np.arange(3)[None,:]-delay[:,None])
        w=innovations()[0][delay]*grade[where,None,None]/scale
        self.B=np.einsum('rij,rjk->rik',w,np.eye(3)[slots])
        self.y=np.einsum('rij,rjk->rki',w,raw[where])
        self.r=r/wet()['noise'][rows,None,:]
        self.origin=np.einsum('rij,rjk->rki',self.B,fixed/wet()['noise'][rows,None,:])
        self.null=nll(self.y,self.origin)
        self.t=np.einsum('rij,kj,rkc->krci',self.B,self.h,self.r,optimize=True)
        self.log=[]
        self.entries=[]
        self.mode={}
        self.put((),0.)

    def put(self,key,w):
        self.log.append(float(w))
        self.entries.append(tuple(int(self.sites[t]) for t in key))

    def single(self,j):
        # A change in one link is scalar times a known template for each
        # severity. Sufficient statistics keep memory linear in candidates.
        pulse=self.t[j]
        lever=self.k[j,j]
        amp=GRID/(1.-GRID*lever)
        power=np.sum(pulse*pulse,axis=-1)
        use=(power*amp[-1]**2>1.e-14)
        if not np.any(use):
            return 0.,float(GRID@MASS),float(MASS[:9].sum()),0.,0.
        t=pulse[use]
        y=self.y[use]
        m=self.origin[use]
        e=power[use]
        ct=np.sum(m*t,axis=-1)
        a=amp[:,None]
        mag=np.maximum(0.,np.sum(m*m,axis=-1)+a*(2*ct+a*e))
        obs=np.sum(y*m,axis=-1)+a*np.sum(y*t,axis=-1)
        sse=np.sum(y*y,axis=-1)-2.*obs+mag
        cost=sse-GAIN*(obs-mag)**2/(1.+GAIN*mag)+np.log1p(GAIN*mag)
        change=.5*(self.null[use]-cost)
        ll=change.sum(axis=1)
        log,posterior=normalise(ll+np.log(MASS))
        mean=posterior@GRID
        top=int(np.argmax(posterior))
        # Posterior predictive fit on influential channels. A high residual
        # indicates an unexplained mode; it can trigger a pair refit only.
        ppc=float(np.average(np.maximum(0.,cost[top]-np.log1p(GAIN*mag[top])),weights=e))
        return float(log),float(mean),float(posterior[:9].sum()),ppc,float(np.max(ll))

    def joint(self,j,i):
        both=np.array([i,j])
        # A deterministic stratified quadrature, including 1%, 2%, 3%, 100%.
        f=np.stack(np.meshgrid(PAIR_GRID,PAIR_GRID,indexing='ij'),axis=-1).reshape(-1,2)
        v=predict_pair(f,self.k[np.ix_(both,both)],self.h[both])
        ln=np.log(np.outer(PAIR_MASS,PAIR_MASS).ravel())
        s=self.r[:,both]
        for start in range(0,len(self.y),32):
            sl=slice(start,start+32)
            pred=np.einsum('rij,lkj,rkc->lrci',self.B[sl],v,s[sl],optimize=True)
            ln+=.5*np.sum(self.null[sl]-nll(self.y[sl],self.origin[sl]+pred),axis=(1,2))
        return normalise(ln)[0]

    def fit(self):
        for j,i in enumerate(self.sites):
            log,mu,weak,ppc,ml=self.single(j)
            self.mode[int(i)]=dict(logEvidence=log,level=mu,weak=weak,ppc=ppc,ml=ml)
            self.put((j,),log+LOG_RISK)
        # Include rare overlapping alternatives when predictive fit is poor,
        # or when more than one local signature is individually substantial.
        best=np.argsort(-np.array(self.log[1:]),kind='stable')[:4]
        if len(best)>1:
            primary=self.mode[int(self.sites[best[0]])]
            if (primary['ppc']>5. and primary['ml']>6.) or self.log[int(best[1])+1]>-1.:
                for i,j in combinations(best,2):
                    self.put((i,j),self.joint(i,j)+2.*LOG_RISK)
        if not np.isfinite(self.log).all():raise ValueError("Invalid posterior")
        self.log=np.asarray(self.log)
        return self

    def marginal(self,negative=()):
        # Uncertain sites are excluded from further requests by the caller,
        # but only certified negative tests may rule out a candidate world.
        pruned=np.asarray([not any(i in negative for i in key) for key in self.entries])
        _,p=normalise(np.where(pruned,self.log,-np.inf))
        out={int(i):0. for i in self.sites}
        for weight,entries in zip(p,self.entries):
            for i in entries:out[i]+=float(weight)
        return out,p

    def acquisition(self,negative=()):
        # Exact expected discoveries for one or two perfect local binary
        # results inside this factor. Only a design proxy. The actual local
        # instrument below the acquisition layer remains noisy.
        marginal,p=self.marginal(negative)
        keys=list(marginal)
        hits=np.array([[k in world for k in keys] for world in self.entries],float)
        present=p@hits
        both=(hits.T*p)@hits
        absent=np.maximum(0.,present[None,:]-both)
        np.fill_diagonal(both,0.)
        np.fill_diagonal(absent,0.)
        two=present+np.max(both,axis=1)+np.max(absent,axis=1)
        return {k:dict(self.mode[k],probability=marginal[k],two=float(two[i])) for i,k in enumerate(keys)}
