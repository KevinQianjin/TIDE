from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
"""Local paired trials with immutable schedules and closed-profile receipts.

Host workers receive only their own case stream. The AppContainer children
receive a fixed public mode plus signed int32 measurement packets. No item, id,
seed, case length, budget or previous decision is on their input channel.
"""
from eight_boot import ROOT,STUDY,OUT
import concurrent.futures, json, gzip, time, subprocess, argparse, os
from pathlib import Path
from contextlib import ExitStack
from seven_pair import Pair,prior,verify_source
from receipts import canonical,digest,require
import chamber,lowbox
from nine_wall import tree,prepare,Remote,SLOTS
from eight_contract import isolation
from nine_contract import audit
from eight_trials import block_key,saving,code_hash as official_runner
from nine_stages import parts, schedule, permit, CHUNK
import numpy as np


RUNS=STUDY/'v9'/'trials'

def code_hash():
    return digest(canonical([official_runner(),{p:digest((ROOT/'tools'/p).read_bytes()) for p in (
      'nine_trials.py','nine_contract.py','nine_wall.py','nine_batch.py','nine_stages.py',
      'eight_metric_contract.py','nine_score.py')}]))


def check_tree():
    _,manifest,key,folder,code=tree()
    return dict(folder=folder.name,code=code,public=digest(canonical(manifest)),files=len(manifest))

def check_block(path,task,job,stamp,public,ctrl,recheck=True):
    with gzip.open(path,'rb') as f:
        header=json.loads(f.readline())
        require(header['task']==task and header['stamp']==stamp and header['block']==block_key(job))
        require(header['count']==len(job['items']) and header['mode']==job['mode'] and header['name']==job['name'])
        isolation(header['proof'],public,job['arm'],len(job['items']),job['mode'],ctrl)
        out=[]
        for item,line in zip(job['items'],f,strict=True):
            row=json.loads(line)
            require(row['identity']==digest(canonical(item)))
            require(set(row['arms'])==set(job['arm']))
            require(row['isolation']=={p['arm']:p['controller'] for p in header['proof']})
            if recheck:audit(item,row)
            out.append(row)
        return header,out

def consume(index):
    lowbox.enable_cleanup()
    stream=sys.stdin.buffer
    cfg=json.loads(stream.readline())
    pub=check_tree()
    require(pub==cfg['public'] and cfg['control']==chamber.fingerprint(selection='seven'))
    require(cfg['runner']==code_hash())
    folder=RUNS/cfg['run']
    require(folder.resolve().is_relative_to(RUNS.resolve()) and not folder.is_symlink() and not folder.is_junction())
    for line in stream:
        task,job=json.loads(line)
        require(task in cfg['blocks'] and cfg['blocks'][task]==block_key(job))
        start=time.monotonic()
        mode=job['mode']
        outputs=[]
        with ExitStack() as guard:
            pipes={}
            for arm in job['arm']:
                remote=Remote(mode,arm,index)
                guard.callback(remote.close)
                pipes[arm]=remote
            for case in job['items']:
                require(case['mode']==mode)
                referee=Pair(case,job['suite'])
                referee.factory=lambda mode,arm:pipes[arm].make(mode,arm)
                record=referee.paired(tuple(pipes))
                record['isolation']={k:w.proof['controller'] for k,w in pipes.items()}
                audit(case,record)
                outputs.append(record)
        require(not lowbox.LIVE and not lowbox.OWNED)
        proof=[v.proof for v in pipes.values()]
        isolation(proof,pub,job['arm'],len(job['items']),mode,cfg['control'])
        path=saving(folder,task,job,proof,outputs,time.monotonic()-start,cfg['stamp'])
        print(task,len(outputs),path.stat().st_size,round(time.monotonic()-start,2),flush=True)

def configuration(names,public,blocksize):
    verify_source()
    settings={name:schedule(name) for name in names}
    queue=parts(settings,blocksize)
    core=dict(public=public,settings=settings,runner=code_hash(),control=chamber.fingerprint(selection='seven'),
              blocks={name:block_key(job) for name,job in queue.items()},size=blocksize,names=names)
    mark=digest(canonical(core))
    return dict(core,stamp=mark,run=names[0]+'-'+mark[:13]),queue

def run(names,workers,first):
    require(workers>=1 and first>=0 and first+workers<=SLOTS)
    require(all(n.replace('-','').isalnum() for n in names))
    permit(names)
    public=prepare()
    ctrl=chamber.fingerprint(selection='seven')
    meta,blocks=configuration(names,public,CHUNK[names[0]])
    folder=RUNS/meta['run']
    folder.mkdir(parents=True,exist_ok=True)
    require(not folder.is_junction() and not folder.is_symlink() and folder.resolve().is_relative_to(STUDY.resolve()))
    recipe=folder/'recipe.json'
    if recipe.exists():require(json.loads(recipe.read_bytes())==meta)
    else:
        with recipe.open('x',encoding='ascii') as stream:stream.write(canonical(meta)+'\n')
    pending=[]
    for task,job in blocks.items():
        path=folder/(task+'.jsonl.gz')
        if path.exists():check_block(path,task,job,meta['stamp'],public,ctrl)
        else:pending.append((task,job))
    print(meta['run'],'pending',sum(len(j['items']) for _,j in pending),'workers',workers,flush=True)
    start=time.monotonic()
    # Long partial blocks start first. Reverse the tails in alternating
    # passes to avoid stranding a large final band on one CPU.
    import queue,threading
    todo=queue.Queue()
    for task,job in pending:todo.put((task,job))
    abort=threading.Event()
    def launch(slot):
        log=folder/('slot-%02d.log'%slot)
        cmd=[sys.executable,'-B','-I','-u','-X','utf8',__file__,'--slot',str(slot)]
        with log.open('ab') as errors:
            child=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=errors,
                  creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            try:
                child.stdin.write((canonical(meta)+'\n').encode('ascii'))
                child.stdin.flush()
                while not abort.is_set():
                    try:key,work=todo.get_nowait()
                    except queue.Empty:break
                    child.stdin.write((canonical([key,work])+'\n').encode('ascii'))
                    child.stdin.flush()
                    ack=child.stdout.readline()
                    require(ack and ack.decode('ascii').split()[0]==key,'Study worker exited: '+log.name)
                    print(meta['run'],slot,ack.decode('ascii').strip(),flush=True)
            except BaseException:
                abort.set()
                raise
            finally:
                child.stdin.close()
                code=child.wait()
                child.stdout.close()
                require(code==0,'Worker failed. See '+log.name)
    if pending:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(launch,range(first,first+workers)))
    require(prepare()==public)
    count=0
    summary={}
    for task,job in blocks.items():
        path=folder/(task+'.jsonl.gz')
        head,rows=check_block(path,task,job,meta['stamp'],public,ctrl,False)
        summary[task]=dict(count=len(rows),sha256=digest(path.read_bytes()),seconds=head['seconds'])
        count+=len(rows)
    delivery=dict(run=meta['run'],stamp=meta['stamp'],blocks=summary,cases=count,workers=workers)
    result=folder/'complete.json'
    if result.exists():
        require(json.loads(result.read_bytes())['blocks']==summary)
    else:
        with result.open('x',encoding='ascii') as f:f.write(canonical(delivery)+'\n')
    print('verified closure and receipt',count,'elapsed',round(time.monotonic()-start,1),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--names',nargs='+',default=[])
    p.add_argument('--slot',type=int)
    p.add_argument('--first',type=int,default=0)
    p.add_argument('--workers',type=int,default=5)
    a=p.parse_args()
    if a.slot is not None:consume(a.slot)
    else:
        require(a.names and len(set(a.names))==len(a.names))
        for name in a.names:run([name],a.workers,a.first)
