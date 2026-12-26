"""Private gravity-flow plant and its metered ports. Never imported by the AI."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np

from .blind import CREDITS,LIMIT,SECONDS,Request
from .hydro import A, FULL, START, HORIZON, N, Case, rain_line, route
from .drawdown import District, LOCAL_SD, PAIR_SD, NORMAL, RAIN_SD, WEATHER_AT, pooled, response
from .drawdown import REGULATED, STANDARD, regulated
from .inference import SDS,PASSIVE
from .terrain import streets


@dataclass(slots=True)
class Plant:
    cases:tuple
    pipes:object
    surface:object
    boundary:np.ndarray

    @classmethod
    def build(cls,weather,case):
        boundary=rain_line(weather,START+LIMIT+HORIZON)
        pipes=route((case,),boundary[:START+LIMIT+1],catchment=A*weather.weights())
        return cls((case,),pipes,streets(pipes),boundary)

    def loggers(self):
        pipes=self.pipes
        rates=pipes.rain[list(WEATHER_AT),None]*pipes.catchment/A
        trunk=np.array([100*pipes.depths(START)[0,3],1000*pipes.flow[START,0,8],
                        1000*pipes.flow[START,0,10]])
        return rates,trunk,pooled(response(self.cases)[0])

    def pressure_test(self,site,mode=STANDARD):
        if mode == REGULATED:
            return regulated(self.cases,site)[0]
        if mode != STANDARD:
            raise ValueError("Unknown drawdown setting")
        return response(self.cases,(site,))[0,0]


class ObservationPort:
    """The operator cannot choose a test site or inject a reading. The
    controller opens the port only after accepting a request from a policy.
    """
    def __init__(self,trial,seed):
        self.__plant=trial
        self.__at=START
        self.__left=CREDITS
        self.__count=np.zeros(N,int)
        self.__gauges,self.__meter,self.__trunk,local,self.__post=(
            np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(5))
        self.__noise=local.normal(0.,LOCAL_SD,(3,N,3))

    def measure(self,plan):
        if (type(plan) is not Request or self.__at+SECONDS!=plan.at or plan.at>START+LIMIT or
                plan.price>self.__left or (self.__at==START)!=plan.district):
            raise ValueError("Meter unavailable")
        if plan.district:
            rates,trunk,combined=self.__plant.loggers()
            gauges=np.maximum(0.,self.__gauges.normal(rates,RAIN_SD))
            value=District(np.round(gauges,1),np.round(self.__trunk.normal(trunk,SDS[PASSIVE]),1),
                           np.round(self.__meter.normal(combined,PAIR_SD),1))
        else:
            i=plan.site
            if not 0<=i<N or self.__count[i]>=3:
                raise ValueError("Meter unavailable")
            levels=self.__plant.pressure_test(i,plan.mode)
            value=tuple(map(float,np.round(levels+self.__noise[self.__count[i],i],1)))
            self.__count[i]+=1
        self.__at=plan.at
        self.__left-=plan.price
        return value

    def recheck(self,after):
        """After dispatch, make independent tests of all remaining physical
        restrictions. Verification readings are never sent to an observer.
        """
        loss=np.maximum(0.,100.*(1.-after/FULL))
        case=Case.from_points((k,float(v)) for k,v in enumerate(loss) if v>1e-5)
        sample=np.round(self.__post.normal(response((case,))[0],LOCAL_SD),1)
        z=(NORMAL-sample)/LOCAL_SD
        # One-sided matched filter for anomalously slow drawdown.
        direction=NORMAL/LOCAL_SD
        score=(z*direction).sum(1)/np.linalg.norm(direction,axis=1)
        return sample.tolist(),np.flatnonzero(score>=3.5).tolist()
