"""Public-only HK drainage matched filters and competing neighbourhoods.

All rows correspond to paid ACTIVE replies. Locations are used as topology
indices only. No fitted feature encodes a location, calendar, challenge
identity, user input or test distribution. Scores are NOT local evidence.
"""
import numpy as np
from field_match import innovations
from field_design import eligible
from six_field import wet
from seven_inverse import value, components
from seven_candidates import integrate
from eight_physics import operator, gradient

KEEP = 48
WIDTH = 36
EPS = 1.e-14


def sequence(start, size):
    return np.repeat(start-np.cumsum(size,dtype=np.int64)+size,size) + np.arange(size.sum())


def first_top(x, k):
    """Higher is better, then public array order. Defined even across ties."""
    valid=np.flatnonzero(np.isfinite(x))
    if len(valid)>k:
        cut=np.partition(x[valid],-k)[-k]
        best=np.flatnonzero(x>cut)
        valid=np.r_[best,np.flatnonzero(x==cut)[:k-len(best)]]
    return valid[np.lexsort((valid,-x[valid]))]


class Panel:
    """One sensor-response geometry. Reusable across independent sensor errors."""
    def __init__(self, live, rows, ref):
        self.rows = rows = np.asarray(rows, dtype='i4')
        self.hidden = remain = eligible('drain') & ~live
        if not len(rows) or not np.all(live[rows]) or np.any(np.diff(rows)<=0):
            raise ValueError('Invalid responder panel')
        self.n = n = len(live)
        s = operator()
        p = wet()
        self.lever = s.lever
        self.ref = ref
        groups = components()
        self.count = np.bincount(groups[rows],minlength=int(groups.max())+1)
        self.dark = self.count[groups]==0
        self.hidden_count = int(remain.sum())
        # Every missing link in a monitored component, not just one-hop neighbours.
        num = s.size[rows].astype(np.int64)
        a = s.edge[sequence(s.begin[rows],num)]
        ok = remain[a]
        a = a[ok]
        r = np.repeat(np.arange(len(rows),dtype='i4'),num)[ok]
        b = rows[r]
        k = s.transfer[s.offset[a]+s.slot[b]].astype(float)
        k[:,1] *= 1000.*p['conduct'][b]
        k /= p['noise'][b]
        h = self.h = gradient(ref,np.arange(n))
        # Compute worst-case full-amplitude channel energy before a numerical
        # support cut. Sum of excluded energies is retained for audit.
        f = np.sum(k*k,axis=1) * (np.max(abs(h),axis=1)/(1.-self.lever))[a]**2
        keep = f > 1.e-8
        self.omitted = float(np.bincount(a[~keep],f[~keep],minlength=n).max(initial=0.))
        r,a,k = r[keep],a[keep],k[keep]
        order = np.argsort(a,kind='stable')
        self.r, self.a = r[order], a[order]
        self.k = k[order].astype('f4')
        self.ind = np.r_[0,np.cumsum(np.bincount(self.a,minlength=n))]
        self.keys=np.flatnonzero(self.ind[1:]>self.ind[:-1])
        self.dense = np.searchsorted(self.keys,self.a).astype('i4')
        self.counts = np.diff(self.ind)[self.keys]
        self.by_lag = np.empty((3,len(self.a),7),dtype='f4')
        # Repeated delayed frames have zero independent weight.
        for lag,w in enumerate(innovations()[0]):
            v = h[:,np.maximum(0,np.arange(3)-lag)] @ w.T
            col = (v[self.a,:,None]*self.k[:,None,:]).reshape(-1,6)
            self.by_lag[lag,:,:6]=col
            self.by_lag[lag,:,6]=np.einsum('ij,ij->i',col,col)
        self.i = np.arange(len(self.a))

    def project(self, obs, scale, known=None):
        """Fast marginal scores. Full covariance is used for the later refit."""
        ids, lag, grade, raw, _ = obs
        if not np.array_equal(ids,self.rows):
            raise ValueError("Mismatched sensor geometry")
        lag=np.asarray(lag,dtype=np.int32)
        z = np.asarray(grade,dtype=float)/scale
        w = innovations()[0][lag]
        y=np.einsum('rij,rjc->ric',w,raw if known is None else raw-known).reshape(-1,6)
        weight = z**2
        if known is not None:
            # Conservative screening when a known strong source still has gain error.
            drift = np.einsum('rij,rjc->ric',w,known)
            weight /= 1.+(.026*z)**2*np.max(np.sum(drift**2,axis=1),axis=1)
        raw6 = self.by_lag[lag[self.r],self.i]
        e = raw6[:,6]*weight[self.r]
        cross = np.einsum('ij,ij->i',raw6[:,:6],(y*weight[:,None])[self.r])
        mag = np.sqrt(np.maximum(EPS,np.bincount(self.dense,e,minlength=len(self.keys))))
        score = np.bincount(self.dense,cross,minlength=len(self.keys))/mag
        limit = mag/(1.-self.lever[self.keys])
        return score, limit, raw6, weight, cross, e, y, lag

    def bank(self, obs, scale, known=None, excluded=()):
        """A ranked graph with explicit healthy mass and within-component rivals."""
        score,limit,raw6,w,cross,e,y,lag = self.project(obs,scale,known)
        good = limit>.01
        if len(excluded):
            good &= ~np.isin(self.keys,list(excluded))
        gain = value(score,limit)
        pool = first_top(np.where(good & (score>0), gain, -np.inf), 960)
        if not len(pool):
            return np.empty(0,'i4'),np.empty((0,WIDTH),'f4'),np.empty((0,0),'f4')
        h0 = self.keys[pool]
        z,cap,lever = score[pool],limit[pool],self.lever[h0]
        ll,mean,sd,weak,peak = integrate(z,cap,lever)
        grp = components()[h0]
        _,comp = np.unique(grp,return_inverse=True)
        comp=comp.ravel()
        best = np.full(len(pool),-np.inf)
        np.maximum.at(best,comp,ll)
        diff = ll-best[comp]
        relative = np.exp(np.clip(diff,-80.,0.))
        logsum = np.log(np.bincount(comp,weights=relative)[comp])
        # Healthy baseline, then alternatives. This is a modelling prior, not
        # the actual count or availability of any challenge.
        prior = np.log(30000.)
        logany = -np.logaddexp(0.,prior-best[comp]-logsum)
        merit = logany+diff-logsum
        top = first_top(merit,KEEP)
        iv = pool[top]
        ids = self.keys[iv]
        u = len(ids)
        v = np.repeat(np.arange(u),self.counts[iv])
        sel = sequence(self.ind[ids],self.counts[iv])
        r = self.r[sel]
        share = e[sel]/np.maximum(EPS, (cap[top]*(1.-lever[top]))[v]**2)
        def total(data):
            return np.bincount(v,data,minlength=u)
        strongest = np.zeros(u)
        np.maximum.at(strongest,v,share)
        local = cross[sel]/np.sqrt(np.maximum(e[sel],EPS))
        residual = local - z[top][v]*np.sqrt(share)
        ppc = total(share*residual**2)
        coherence = total(share*(local>0))
        independent = total(share*(3.-lag[r]))
        log_eff = -np.log(np.maximum(EPS,total(share**2)))
        pulse = raw6[sel,:6].astype(float)*np.sqrt(w[r,None])
        pulse /= np.maximum(1.e-10,(cap[top]*(1.-lever[top]))[v,None])
        # Exact pair correlations in the whitened screening metric.
        _,meter=np.unique(r,return_inverse=True)
        a = np.zeros((u,int(np.max(meter,initial=-1))+1,6),'f4')
        a[v,meter.ravel()] = pulse
        matrix = a.reshape(u,-1)
        link = np.clip(matrix@matrix.T,-1.,1.)
        np.fill_diagonal(link,0.)
        rival = (comp[top,None]==comp[None,top]) & ~np.eye(u,dtype=bool)
        angle=np.max(np.abs(link),axis=1)
        peer = np.max(np.where(rival,ll[top][None,:],-20.),axis=1)
        # The same six features describe model fit for weak and strong sources.
        gradient_ratio = abs(self.h[ids,0]+self.h[ids,1])/(1.e-9+np.linalg.norm(self.h[ids],axis=1))
        x = np.column_stack((
            np.clip(merit[top],-30.,0.),np.clip(ll[top]-prior,-25,25),
            np.clip(diff[top],-30,0),logsum[top],np.log1p(np.sqrt(gain[iv])),
            np.log1p(cap[top]),np.arcsinh(z[top]),np.clip(z[top]-cap[top],-8,8),
            mean[top],np.log(.001+sd[top]),weak[top],peak[top],lever[top],
            log_eff,strongest,np.log1p(ppc),coherence,independent,
            np.log1p(self.count[grp[top]]),np.log1p(self.counts[iv]),
            np.log1p(eligible('drain').size)*np.ones(u)-np.log1p(self.hidden_count),
            total(share*w[r]), np.full(u,scale),np.clip(z[top]/cap[top],0.,3.),
            np.log1p(.05*cap[top]*(1.-lever[top])/(1.-.05*lever[top])),
            np.clip(peer-ll[top],-15,15),angle,np.log1p(rival.sum(1)),
            np.clip(z[top]-cap[top]*mean[top]*(1.-lever[top])/(1.-mean[top]*lever[top]),-8,8),
            np.log1p(total(share*np.sum(y[r]**2,axis=1)*w[r])),
            gradient_ratio,np.full(u,np.log1p(np.count_nonzero(gain[good]>16.))),
            np.full(u,np.log1p(good.sum())), np.clip(logany[top],-30,0),
            np.log1p(np.max(abs(self.h[ids]),axis=1)),
            np.clip(np.log1p(cap[top]) - np.log1p(z[top]),-8.,8.)
        )).astype('f4')
        if x.shape != (u,WIDTH) or not np.isfinite(x).all():
            raise ValueError("Non-finite graph")
        return ids.astype('i4'),x,link
