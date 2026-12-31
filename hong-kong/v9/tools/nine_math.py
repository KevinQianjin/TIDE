"""Independent numerical checks. Synthetic calibration only, no world files."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import json
import math
from types import SimpleNamespace
import numpy as np
from eight_boot import ROOT
from nine_topology import check
from nine_evidence import one_visit, log_readout
from eight_posterior import GRID, GAIN
from field_match import innovations
from six_probe import response
from autonomous import MobileCheck
from observer import AXIS
from city_observer import PRIOR
from protocol import LOCAL_SIGMA
from city_map import arrays


def likelihood():
    # Evaluate the original likelihood with full determinants and matrix solves
    # in received units, without invoking the optimized rank-one expression.
    rng=np.random.default_rng(58911)
    worst=0.
    vectors=0
    for n in (1,3,71):
        lev=.69
        w=innovations()[0]
        y,t,baseline=[],[],[]
        raw=[]
        for i in range(n):
            lag=i%3
            size=3-lag
            line=np.arange(size,dtype=float)
            grade=rng.uniform(.35,1.)
            scale=rng.choice([1.,1.5,2.])
            u=1.+.08*line
            cov=(.42**2+.21**2*np.outer(line,line)+.77**2*np.eye(size))*np.outer(u,u)*(scale/grade)**2
            B=w[lag]*grade/scale
            z=B[:,lag:]
            check(np.allclose(z@cov@z.T,np.diag([1.]*size+[0.]*lag),atol=2.e-14),"Noise whitening")
            repeat=np.maximum(0,np.arange(3)-lag)
            check((B[:,:lag]==0).all(),"Buffered copies duplicated")
            a,b,c=rng.normal(size=(3,size))
            y.append(B@a[repeat])
            t.append(B@b[repeat])
            baseline.append(B@c[repeat])
            raw.append((a,b,c,cov))
        case=SimpleNamespace(y=np.asarray(y),t=np.asarray(t)[None],origin=np.asarray(baseline),k=np.array([[lev]]))
        candidate=log_readout(case)
        ll=np.zeros(100)
        for r in range(100):
            mult=GRID[r]/(1.-GRID[r]*lev)
            for a,b,c,cov in raw:
                m=c+mult*b
                matrix=cov+GAIN*np.outer(m,m)
                ll[r]-=.5*(np.linalg.slogdet(matrix)[1]+(a-m)@np.linalg.solve(matrix,a-m))
                vectors+=1
        worst=max(worst,float(np.max(abs(ll-ll.max()-candidate))))
    check(worst<1.e-9,"Joint likelihood differs from dense raw likelihood")
    return dict(channelFits=vectors,maxLogError=worst,lagCases=[0,1,2])


def verify_power():
    """Cross-check sufficient conditions against the unmodified mobile verdict.

    These calibration samples do not involve a search, case or training set.
    The Monte Carlo tolerance tests gross inconsistency, not a probability proof.
    """
    rng=np.random.default_rng(15778)
    s=arrays("drain_survey")["scale"]
    points=[float(x) for x in np.quantile(s,[0,.1,.5,.9,1])]
    noise_draws=rng.standard_normal((4096,3))
    total=trials=0
    worst=-1.
    tables=[]
    for noise in (1.,1.5,2.):
        for scale in points:
            sigma=noise*LOCAL_SIGMA
            expected=response(scale,AXIS,4)
            unit=expected[1]/np.linalg.norm(expected[1])
            power=one_visit(scale,noise)
            check(power.shape==(100,) and np.all((power>=0)&(power<=1)),"Power out of range")
            evidence=[]
            for j in (0,1,2,4,5,9,15,30,75,100):
                z=expected[j]+noise_draws*sigma
                measured=np.rint(10.*z)/10.
                check(np.max(abs(measured))<=1000.,"Saturated calibration reading")
                # Evaluate original posterior including the healthy hypothesis.
                rss=np.sum(((expected[None]-measured[:,None])/sigma)**2,axis=2)
                log=np.log(PRIOR)[None]-.5*rss
                w=np.exp(log-log.max(axis=1,keepdims=True))
                p=w[:,1:].sum(1)/w.sum(1)
                ok=(rss.min(1)<=87.)&(p>=.999)&((measured@unit)/sigma>=4.75)
                if j:
                    worst=max(worst,float(power[j-1]-np.mean(ok)))
                    evidence.append([j,round(float(power[j-1]),6),round(float(np.mean(ok)),6)])
                for idx in range(0,4096,257):
                    obj=MobileCheck("drain",1,scale,np.array([836000.,814000.]),noise)
                    obj.predicted=expected/noise
                    packet=np.rint(10.*measured[idx]).astype(int).tolist()+[5000]*4+[450]*3
                    obj.sample(packet)
                    check((obj.verdict=="confirmed")==bool(ok[idx]),"Mobile proof mismatch")
                    total+=1
                trials+=len(ok)
            tables.append(dict(scale=scale,noise=noise,levels=evidence))
    check(worst<.05,"Power estimate inconsistent with calibration")
    return dict(mobileVerdicts=total,gaussianReadings=trials,largestBoundMinusEmpirical=worst,
                drawsPerSetting=4096,tables=tables)


if __name__=="__main__":
    record=dict(likelihood=likelihood(),power=verify_power())
    (ROOT/"reports/v9/math.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")
    print(record["likelihood"],{k:v for k,v in record["power"].items() if k!="tables"})
