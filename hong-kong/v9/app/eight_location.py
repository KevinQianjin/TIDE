"""Drainage-only localisation on an already confirmed public route.

The distance observations have already been paid for. Nothing here can
choose another link, increase confidence or provide evidence of blockage.
"""
import math
import numpy as np
from city_map import degrees, east, geometry, segment_distance
from city_meter import SIGMA_MS, PULSE_C

def route(i):
    u,v,_,start=geometry('drain')
    if not 0<=i<len(start)-1:raise ValueError('Not a public drainage link')
    a,b=start[i:i+2]
    if a>=b:raise ValueError('Missing polyline')
    return u[a:b],v[a:b]

def project(x,u,v):
    d,f=segment_distance(x,u,v)
    j=int(d.argmin())
    return u[j]+f[j]*(v[j]-u[j])

def fit(x,u,v,sigma,point_mass=0.):
    """Posterior spatial median retracted to the same polyline.

    A diffuse arclength component plus an optional weak junction component.
    Sub-metre quadrature only over portions within 8 standard deviations
    of the closest part of the link. Weights use travelled length, never
    the number of vertices. No hidden endpoint or case-specific parameters.
    """
    y=project(x,u,v)
    vec=v-u
    length=np.linalg.norm(vec,axis=1)
    total=float(length.sum())
    if total<1.e-6:return y
    unit=vec/np.maximum(1.e-15,length[:,None])
    along=np.sum((x-u)*unit,axis=1)
    lateral=np.sum((x-u)**2,axis=1)-along**2
    rad=np.sqrt(np.maximum(0.,64.*sigma*sigma+float((x-y)@(x-y))-lateral))
    lo=np.maximum(0.,along-rad)
    hi=np.minimum(length,along+rad)
    count=np.ceil(4.*np.maximum(0.,hi-lo)/sigma).astype(int)
    if not count.any():return y
    step=(hi-lo)/np.maximum(count,1)
    j=np.repeat(np.arange(len(u)),count)
    inside=np.arange(len(j))-(np.cumsum(count)-count)[j]+.5
    points=u[j]+unit[j]*(lo[j]+inside*step[j])[:,None]
    w=step[j]*((1.-point_mass)/total)
    if point_mass:
        points=np.vstack((points,u[0],v[-1]))
        w=np.r_[w,.5*point_mass,.5*point_mass]
    dist=np.sum((points-x)**2,axis=1)
    w*=np.exp((dist.min()-dist)*(.5/(sigma*sigma)))
    w/=w.sum()
    # Geometric median on a straight segment has the exact 1-D weighted
    # median solution. The projected spatial median handles curved reaches.
    if len(u)==1:
        order=np.argsort((points-u[0])@unit[0],kind='stable')
        cdf=np.cumsum(w[order])
        k=int(np.searchsorted(cdf,.5))
        if point_mass and k in (0,len(order)-1):return points[order[k]]
        t=float(np.interp(.5,cdf-.5*w[order],(points[order]-u[0])@unit[0]))
        return u[0]+t*unit[0]
    p=w@points
    for _ in range(18):
        a=w/np.maximum(.0005,np.linalg.norm(points-p,axis=1))
        nxt=(a@points)/a.sum()
        if np.linalg.norm(nxt-p)<.0005:
            p=nxt
            break
        p=nxt
    return project(p,u,v)

def sigma_for(factor,visits,level):
    """First-order standard deviation from the existing four travel times."""
    s=max(1.,float(level))
    noise=float(factor)/math.sqrt(max(1,int(visits)))
    dev=math.hypot(PULSE_C*math.hypot(SIGMA_MS,.1/math.sqrt(12))*(1.+.015/s)/math.sqrt(2.),8.*.015/s)
    return dev*noise

def matched(method,raw,u,v,sigma):
    if method=='original':return raw
    if method=='nearest':return project(raw,u,v)
    return fit(raw,u,v,sigma,{'continuous':0.,'mixed':.25,'junctions':.5}[method])

def resolve(e,factor,method):
    if not (e.get('positive') and e.get('point') and e['visits']>0 and e['p']>=.999):
        raise ValueError('Unproven link')
    raw=east(e['point'])
    u,v=route(e['i'])
    sigma=sigma_for(factor,e['visits'],e['mu'])
    xy=matched(method,raw,u,v,sigma)
    result=degrees(xy).round(7).tolist()
    if not np.isfinite(result).all():raise ValueError('Invalid fitted location')
    return result
