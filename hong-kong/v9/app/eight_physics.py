"""HK V8. Public drainage response and analytic derivatives, independent of the judge.

Rows and columns in the public transfer table exist only in the same
hydraulic component. Both true zero sensitivity and telemetry cutoffs are
handled explicitly. Fault levels are always candidate values in [0,100].
"""
from functools import lru_cache
from types import SimpleNamespace
import numpy as np
from common import DATA
from six_field import wet, restrictions
from seven_inverse import components


@lru_cache(maxsize=1)
def operator():
    with np.load(DATA / 'v8/drain-response.npz', allow_pickle=False) as src:
        bundle = {k:src[k] for k in src.files}
    s = SimpleNamespace(**bundle)
    n = len(components())
    g = components()
    if (len(s.edge) != n or s.offset.shape != (n+1,) or
            s.transfer.shape != (s.offset[-1],2) or not np.all(np.diff(s.offset)==s.size)
            or not np.array_equal(s.edge[s.begin+s.slot],np.arange(n))
            or not np.all(s.size == np.bincount(g)[g])
            or not np.isfinite(s.transfer).all() or not np.all((s.lever>=-1e-10)&(s.lever<1))):
        raise ValueError("Invalid public response table")
    for v in bundle.values():
        v.flags.writeable=False
    return s


def lookup(sites, rows):
    """Return mid-head and signed head difference at each row per unit source."""
    s = operator()
    g = components()
    sources = np.asarray(sites, dtype=np.int32).reshape(-1)
    rows = np.asarray(rows, dtype=np.int32).reshape(-1)
    keys = s.offset[sources][None,:]+s.slot[rows][:,None]
    match = g[sources][None,:] == g[rows][:,None]
    x = s.transfer[np.where(match,keys,0)].astype(float)
    x[~match]=0.
    i,j = np.nonzero(rows[:,None]==sources[None,:])
    x[i,j,1] = s.lever[rows[i]]
    return x


def gradient(ref,sites):
    p=wet()
    return ref[p['a'][sites]]-ref[p['b'][sites]]+p['datum'][sites]


def forward(ref,rows,sites,levels,derivative=False):
    """Simultaneous conductance changes. Derivatives are per percentage point.

    A = I - diag(f) K, X = inv(A) diag(f) h
    dX = inv(A) diag(df) (h + K X).
    """
    sites = np.asarray(sites,dtype='i4')
    rows = np.asarray(rows,dtype='i4')
    f = np.asarray(levels,dtype=float)/100.
    n=len(sites)
    if (sites.ndim!=1 or len(np.unique(sites))!=n or f.shape!=(n,) or
        not np.all((0.<=f)&(f<=1.))):
        raise ValueError("Invalid hypothetical world")
    if not n:
        x=np.zeros((len(rows),3,2))
        return (x,x[...,None][:,:,:,:0]) if derivative else x
    k=lookup(sites,sites)[:,:,1]
    h=gradient(ref,sites)
    system=np.eye(n)-f[:,None]*k
    amplitudes=np.linalg.solve(system, f[:,None]*h)
    transfer=lookup(sites,rows)
    transfer[:,:,1]-=rows[:,None]==sites[None,:]
    transfer[:,:,1]*=1000*wet()['conduct'][rows,None]
    pred=np.einsum('rkc,kt->rtc',transfer,amplitudes)
    if not derivative:
        return pred
    D=np.linalg.solve(system,np.eye(n))
    movement=(h+k@amplitudes)/100.
    J=np.einsum('ric,ij,jt->rtcj',transfer,D,movement,optimize=True)
    return pred,J


def compare_forward(ref,rows,sites,levels):
    actual=restrictions(ref,sites,levels,rows)
    pred=forward(ref,rows,sites,levels)
    unit=wet()['noise'][rows,None,:]
    return float(np.max(abs(pred-actual)/(unit+abs(actual))))


def differential_check(ref,rows,sites,levels):
    _,jac=forward(ref,rows,sites,levels,True)
    eps=1e-4
    worst=0.
    for col in range(len(sites)):
        step=np.zeros(len(sites))
        step[col]=eps
        fd=(forward(ref,rows,sites,levels+step)-forward(ref,rows,sites,levels-step))/(2*eps)
        worst=max(worst,float(np.max(abs(fd-jac[...,col]))/(1e-7+np.max(abs(fd)))))
    return worst
