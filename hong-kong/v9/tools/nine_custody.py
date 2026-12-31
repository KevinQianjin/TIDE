from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

"""Exercise the unchanged challenge protocol on synthetic drainage fixtures."""
from eight_boot import ROOT,STUDY,OUT
from nine_desktop import prepare,ADAPTER
from nine_public import EXTRA
from nine_default import OBSERVER
OUT=ROOT/"reports/v9"
OUT.mkdir(exist_ok=True,parents=True)
def protocol():return {"public":{"code":OBSERVER}}
from receipts import require,digest,canonical
import chamber,lowbox
import time,json,zipfile

def run():
    s=protocol()
    code=prepare()
    require(code==s['public']['code'])
    # Import the original custody driver only after version installation.
    import seven_custody as test
    import blind_verify, blind_export
    from nine_reforecast import check
    import os
    os.chdir(ROOT)
    from blind_room import ROOMS
    require(not ROOMS)
    lowbox.enable_cleanup()
    chamber.INSTANCE=''
    test.WORK=STUDY/'v9/signed'
    root=test.WORK/'custody-test'
    root.mkdir(parents=True,exist_ok=True)
    require(root.resolve().is_relative_to(STUDY.resolve()) and not root.is_symlink() and not root.is_junction())
    previous=[]
    for path in sorted(root.iterdir()):
        require(path.is_dir() and path.resolve().parent==root.resolve())
        if not (path/'Verification.json').is_file():continue
        pred=json.loads((path/'Prediction.json').read_bytes())
        proof=blind_verify.verify_run(path,replay=True)
        require(proof['verification'] and proof['reproduced'] and proof['forecast']=='ready')
        require(bool(pred['unknown'])==('hydraulicSearch' in pred['selection']))
        prior=dict(folder=path.name,verification=proof)
        z=path/'Challenge.zip'
        if z.exists():
            with zipfile.ZipFile(z) as package:
                keys=set(package.namelist())
                require(len(keys)==len(package.namelist()) and package.testzip() is None)
                require(set(ADAPTER+EXTRA)<=keys)
                require(package.read('Verify.bat').count(b'-m nine_replay ')==2)
                for k in set(blind_export.dependencies('drain',False)):
                    require(digest(package.read(k))==digest((ROOT/k).read_bytes()))
                prior.update(package=digest(z.read_bytes()),members=len(keys))
        previous.append(prior)
        print('prior signed evidence verified',path.name,flush=True)
    rows=[]
    outputs=[]
    for declared,measured in [('A','A'),('B','A'),('B','B')]:
        before=set(root.iterdir())
        r=test.trial('drain',declared,measured)
        rows.append(r)
        diff=set(root.iterdir())-before
        require(len(diff)==1 and not lowbox.OWNED and not lowbox.LIVE)
        path=diff.pop()
        require(path.is_dir() and path.resolve().parent==root.resolve())
        if not r['verified']:
            require(not (path/'Verification.json').exists())
            outputs.append(dict(folder=path.name,rejected=True))
            continue
        prediction=json.loads((path/'Prediction.json').read_bytes())
        if measured=='A':
            require(prediction['selection']['hydraulicSearch']['route']=='M')
            require(prediction['unknown']>0 and prediction['confidence'] is None)
        else:
            require(prediction['unknown']==0 and 'hydraulicSearch' not in prediction['selection'])
        result=check(path)
        require(result['routing']['recalculated'] and result['routing']['frames']>0)
        require(result['verification'] and result['reproduced'] and result['forecast']=='ready')
        require(result['room']==path.name and not lowbox.LIVE and not lowbox.OWNED)
        entry=dict(folder=path.name,verification=result)
        if len(rows)==1 and not any('package' in x for x in previous):
            # Retain a single opened, portable synthetic evidence package.
            z=blind_export.artifact(path.name,'zip')
            with zipfile.ZipFile(z) as archive:
                keys=set(archive.namelist())
                require(len(keys)==len(archive.namelist()) and archive.testzip() is None)
                needed=set(ADAPTER)|set(EXTRA)|set(blind_export.RECORDS)|{'Forecast.json','app/seven_worker.py'}
                require(needed<=keys)
                require(not any(k.startswith(('reports/','tools/','evidence/','.run/','records/','web/')) for k in keys))
                for k in set(blind_export.dependencies('drain',False)):
                    require(digest(archive.read(k))==digest((ROOT/k).read_bytes()))
                require(archive.read('Verify.bat').count(b'-m nine_replay ')==2)
                entry.update(package=digest(z.read_bytes()),members=len(keys))
        print('replayed',path.name,result['observations'],result['forecast'],flush=True)
        outputs.append(entry)
    test.check(rows)
    for f in ('firstRequest','packets','decisions','lock','forecast'):
        require(rows[0]['trace'][f]==rows[1]['trace'][f])
    require(not lowbox.LIVE and not lowbox.OWNED)
    doc=dict(observer=code,records=outputs,trials=rows,forecastBeforeOpening=True,isolatedReplay=2,
             preserved=previous,priorReplay=len(previous),
             profileCleanup=True,invalidOpeningRejected=True,identicalUntilOpening=True)
    name=OUT/'signed.json'
    if name.exists():name=STUDY/'v9/signed'/(outputs[0]['folder']+'.json')
    with name.open('x',encoding='ascii') as f:f.write(json.dumps(doc,indent=2,allow_nan=False)+'\n')
    print('PASS',len(rows),'signed challenges',name.name,flush=True)

if __name__=='__main__':run()
