"""Masked GraphSAGE acquisition scorer. Pure NumPy, drainage only.

Rivals communicate in proportion to their squared template correlation.
The local verifier never sees these numbers. No location identifiers are
features. The evidence-trained baseline is a separate, reproducible branch.
"""
from functools import lru_cache
import numpy as np
from common import DATA
from eight_bank import WIDTH

BRANCHES=('physics','self','sage','ensemble')
DIM=64
LAYERS=dict(enc=(WIDTH,DIM),local=(DIM,1),joint=(3*DIM,DIM),value=(DIM,1))
MODEL=DATA/'v8/drain-sage.npz'

def validate(w):
    sizes=dict(mean=(WIDTH,),inv=(WIDTH,),cal=(len(BRANCHES),2),choice=())
    for key,(a,b) in LAYERS.items():
        sizes[key+'W']=(a,b)
        sizes[key+'B']=(b,)
    if set(w)!=set(sizes) or not 0<=int(w['choice'])<len(BRANCHES):
        raise ValueError('Invalid model structure')
    for k,v in w.items():
        if v.shape!=sizes[k] or not np.isfinite(v).all():
            raise ValueError('Invalid calibration or weights')
        v.flags.writeable=False
    if not np.all(w['inv']>0) or not np.all(w['cal'][:,0]>0):
        raise ValueError('Invalid acquisition scale')
    return w

@lru_cache(1)
def weights():
    with np.load(MODEL,allow_pickle=False) as d:
        return validate(dict(d))

def physical(x):
    z=np.minimum(x[...,0],-1.e-6)
    return np.clip(z-np.log(-np.expm1(z)),-18.,13.)

def forward(x,g,w):
    if x.shape[-1]!=WIDTH or g.shape!=x.shape[:-1]+(x.shape[-2],):
        raise ValueError('Incorrect node or relation dimensions')
    def affine(k,t):
        return t@w[k+'W']+w[k+'B']
    norm=np.clip((x-w['mean'])*w['inv'],-7.,7.)
    h=np.tanh(affine('enc',norm))
    local=affine('local',h)[...,0]
    edges=g.astype('f4')**2
    edges/=np.maximum(1.,edges.sum(-1,keepdims=True))
    m=edges@h
    y=np.tanh(affine('joint',np.concatenate((h,m,h*m),-1)))
    graph=affine('value',y)[...,0]
    base=physical(x)
    return np.stack((base,base+local,base+graph,base+.35*local+.65*graph),axis=-1)

def scores(x,g,branch=None):
    w=weights()
    k=int(w['choice']) if branch is None else BRANCHES.index(branch)
    a,b=w['cal'][k]
    logits=forward(x,g,w)[...,k]*a+b
    return 1./(1.+np.exp(-np.clip(logits.astype(float),-35.,35.)))
