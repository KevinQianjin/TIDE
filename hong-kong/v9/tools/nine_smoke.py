from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
"""Pre-freeze exercise of numeric IPC, budgets and shutdown on new development draws."""
from eight_boot import ROOT,STUDY,OUT
import sys,json,os,gzip,time
from receipts import require,digest,canonical
from contextlib import ExitStack
from seven_pair import Pair,verify_source
from eight_metric_contract import audit
from seven_validate import restore_v7,filter_arm
from seven_guard_check import inspect
from nine_wall import Remote,prepare,tree
import lowbox
from six_bench import jobs
import chamber
import numpy as np

def control():
    cases=jobs('network',823531773,1)
    for mode,pct,j in [('drain',0,0),('drain',100,1),('drain',37,6),
                       ('drain',50,7),('drain',10,4),('drain',90,5),
                       ('supply',37,6)]:
        yield next(q for q in cases if (q['mode'],q['pct'],q['j'])==(mode,pct,j))

def demo():
    verify_source()
    lowbox.enable_cleanup()
    clock=time.monotonic()
    print('Preparing public only',prepare(),flush=True)
    cases=list(control())
    results=[]
    proofs=[]
    for mode in ('drain','supply'):
        with ExitStack() as guard:
            pipes={}
            for name in ('v7','v8'):
                channel=Remote(mode,name,0)
                guard.callback(channel.close)
                pipes[name]=channel
            for item in cases:
                if item['mode']!=mode:continue
                judge=Pair(item,'network')
                judge.factory=lambda mode,arm:pipes[arm].make(mode,arm)
                row=judge.paired(tuple(pipes))
                audit(item,row)
                a,b=row['arms'].values()
                if not (mode=='drain' and 0<row['pct']<100):require(a==b)
                for arm in ('v7','v8'):
                    act=row['arms'][arm]
                    # Original verifier recognises ACTIVE only by its historical
                    # arm key. Only the lookup name changes, no record fields.
                    restore_v7(dict(row,arms={'v7':act}),'v7',len(judge.online),len(judge.dev.plant.pairs),judge.online)
                    inspect(act)
                require(a['plan']==b['plan'] and a['visits']==b['visits'] and a['cost']==b['cost'] and a['detected']==b['detected'])
                print(mode,row['pct'],a['mobile'],b['mobile'],b['decision']['selection'].get('hydraulicSearch',{}).get('route'),flush=True)
                results.append(row)
        require(not lowbox.LIVE and not lowbox.OWNED)
        proofs.extend(t.proof for t in pipes.values())
    doc=dict(seconds=time.monotonic()-clock,proof=proofs,tests=results)
    key=tree()[2][:12]
    with (STUDY/('v9/nine-pilot-'+key+'.json')).open('x',encoding='ascii') as f:f.write(canonical(doc)+'\n')
    print('PASSED',len(results),len(proofs),'profiles closed',round(doc['seconds'],1),flush=True)

if __name__=='__main__':demo()
