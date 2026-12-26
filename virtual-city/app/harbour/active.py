"""Shared active-sensing operations for the two BLACK BOX physical worlds.

A sensor supplies a three-vector of possible readings for each candidate. Both
domains use the same Gaussian update in bbx.belief.ExactBelief. This module
scores those candidates at plug-in outcomes before any live sensor is polled.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np

def entropy(p):
    mask=p>0
    return float(-p[mask] @ np.log2(p[mask]))

@dataclass(frozen=True)
class Reading:
    values: tuple[float,...]
    def vector(self):
        return np.asarray(self.values,dtype=float)


@dataclass(frozen=True)
class Predictive:
    """Gaussian-mixture law locked before a sensor can be queried."""
    weights: np.ndarray
    candidates: np.ndarray
    sigma: np.ndarray

    def moments(self):
        mean = self.weights @ self.candidates
        variance = self.weights @ np.square(self.candidates-mean) + self.sigma**2
        return mean, np.sqrt(variance)

    def central90(self):
        """Invert the exact scalar mixture CDF for each channel."""
        w, means = self.weights, self.candidates
        limits=[]
        for j in range(3):
            std=self.sigma[j]
            vals=means[:,j]
            ends=[]
            for quantile in (.05,.95):
                lo=float(vals.min()-9*std)
                hi=float(vals.max()+9*std)
                for _ in range(34):
                    m=(lo+hi)/2.
                    cdf=sum(p*.5*math.erfc((mu-m)/(math.sqrt(2)*std)) for mu,p in zip(vals,w,strict=True) if p>1e-16)
                    if cdf<quantile: lo=m
                    else: hi=m
                ends.append((lo+hi)*.5)
            limits.append(ends)
        return limits


def information(probs, whitened, base=None):
    """Expected reduction in bits and the corresponding hypothetical weights.

    Inputs are public candidate rows, whitened by the sensor's standard deviation.
    Branches with negligible prior mass may be omitted by the caller for ranking.
    """
    p = probs
    x = whitened
    if base is None:
        base = entropy(p)
    delta=x[:,None,:]-x[None,:,:]
    kernel=np.exp(-.5*np.einsum("ijk,ijk->ij",delta,delta))
    post=kernel*p[None,:]
    post/=post.sum(1,keepdims=True)
    logq=np.log2(post,where=post>0,out=np.zeros_like(post))
    after=-np.einsum("ij,ij->i",post,logq)
    ig=max(0.,base-float(p@after))
    return ig, post
