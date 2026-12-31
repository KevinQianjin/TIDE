from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
"""V9 host. Fixed, read-only observer installation. No challenge state in IPC."""
from eight_boot import ROOT
import chamber, lowbox, nine_public as public_policy
from common import WORK
from receipts import canonical,digest,require
from seven_wall import validate,Remote as Transport
import queue,threading,shutil
from functools import lru_cache

SLOTS=10

@lru_cache(1)
def tree(study='V9'):
    require(study=='V9')
    public_policy.verify_entry()
    files={key:public_policy.source(key,False) for key in public_policy.files('seven')}
    stock=chamber.manifest(selection='seven')
    require(set(files)==set(stock)|set(public_policy.EXTRA))
    hashes={k:chamber.digest(v) for k,v in files.items()}
    require(all(hashes[k]==v for k,v in stock.items() if k!=public_policy.ENTRY))
    code=digest(canonical(hashes))
    src=ROOT/'tools/nine_batch.py'
    expect=(ROOT/'tools/eight_batch.py').read_text('utf8').replace(
        'from eight_policy import Controller as Policy','from nine_observer import Controller as Policy')
    require(src.read_text('utf8').strip()==expect.strip())
    files['app/seven_batch.py']=src
    for key,path in files.items():
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(ROOT))
        require(not key.startswith(('reports/','evidence/','tools/','web/','.run/')))
    public={k:chamber.digest(v) for k,v in files.items()}
    identity=digest(canonical(['HK9-isolated-windows',str(ROOT),study,public]))
    return files,public,identity,WORK/'chamber'/('n'+identity[:10]),code

def name(token,index,version):
    require(type(index) is int and 0<=index<SLOTS and version in ('v7','v8'))
    return digest(canonical([token,index,version]))[:26]

def prepare(study='V9'):
    paths,public,key,folder,code=tree(study)
    require(folder.resolve().is_relative_to(WORK.resolve()) and
            not any(p.is_symlink() or p.is_junction() for p in [WORK,folder,folder.parent]))
    folder.mkdir(exist_ok=True,parents=True)
    probe=folder.parent/'outside-probe'
    if not probe.exists():
        with probe.open('xb') as f:f.write(b'read access must be denied')
    require(not probe.is_symlink() and probe.read_bytes()==b'read access must be denied')
    if not any(folder.iterdir()):
        # No access is granted to V9 itself. Only this new, empty directory.
        for slot in range(SLOTS):
            for arm in (('v7','v8')):
                lowbox.grant(folder,name(key,slot,arm))
        # On hosts where an outer sandbox virtualises ACL changes, stop
        # before copying a single file into a tree the observer cannot read.
        import subprocess, os
        shown=subprocess.run([str(Path(os.environ['SYSTEMROOT'])/'System32'/'icacls.exe'),
                              str(folder)],check=True,capture_output=True,
                             creationflags=subprocess.CREATE_NO_WINDOW).stdout
        require(shown.count(b'(RX)')>=2*SLOTS, 'Missing AppContainer read-only access')
        (folder/'.run').mkdir()
        for k,path in paths.items():
            dst=folder/k
            require(dst.resolve().is_relative_to(folder))
            dst.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(path,dst)
    validate(folder,public)
    return dict(folder=folder.name,code=code,public=digest(canonical(public)),files=len(public))

class Remote(Transport):
    """Only int32 vectors in, standard decisions out, one child per OS job."""
    def __init__(self,mode,arm,slot):
        self.mode,self.arm=mode,arm
        paths,pub,key,folder,version=tree()
        self.checked=0
        self.queue=queue.Queue()
        self.error=bytearray()
        slotid=name(key,slot,arm)
        require(folder.exists())
        self.proc=lowbox.Process(folder,slotid,mode,'six_batch' if arm=='v7' else 'seven_batch')
        self.profile=self.proc.profile
        self.proof=dict(self.proc.proof,public=digest(canonical(pub)),arm=arm,mode=mode,
            controller=chamber.fingerprint(selection='seven') if arm=='v7' else version,files=len(pub))
        def stdout():
            try:
                for line in iter(self.proc.stdout.readline,b''):self.queue.put(line)
            finally:self.queue.put(None)
        def stderr():
            for line in iter(self.proc.stderr.readline,b''):
                if len(self.error)<4000:self.error.extend(line)
        self.reader=threading.Thread(target=stdout,daemon=True)
        self.errors=threading.Thread(target=stderr,daemon=True)
        self.reader.start()
        self.errors.start()
        try:
            checks=self.receive()
            require(checks==dict(outsideDenied=True,networkDenied=True,writeDenied=True))
            self.proof.update(checks)
        except BaseException:
            self.proc.close()
            raise
