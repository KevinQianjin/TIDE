from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
"""V8 host. Fixed, read-only observer installation. No challenge state in IPC."""
from eight_boot import ROOT
import chamber, lowbox, eight_public
from common import WORK
from receipts import canonical,digest,require
from seven_wall import validate,Remote as Transport
import queue,threading,shutil
from functools import lru_cache

SLOTS=10

@lru_cache(2)
def tree(study='A'):
    require(study in ('A','B'))
    eight_public.verify_entry()
    files=eight_public.public_sources(selection='seven')
    stock=chamber.manifest(selection='seven')
    require(set(files)==set(stock)|set(eight_public.EXTRA))
    actual={k:chamber.digest(v) for k,v in files.items()}
    require(all(actual[k]==v for k,v in stock.items() if k!=eight_public.ENTRY))
    code=digest(canonical(actual))
    if study=='A':
        # Only the version-selection imports differ from the pinned IPC body.
        src=ROOT/'tools/eight_batch.py'
        orig=(ROOT/'tools/seven_batch.py').read_text('utf8')
        expect=orig.replace('from seven_release import Controller as Policy','from eight_policy import Controller as Policy')
        expect=expect.replace('from six_observer import Investigator as Policy','from seven_release import Controller as Policy')
        require(src.read_text('utf8').strip()==expect.strip())
    else:
        src=ROOT/'tools/eight_wave_batch.py'
        files['app/eight_wave.py']=ROOT/'app/eight_wave.py'
        files['app/seven_wave.py']=ROOT/'tools/seven_wave.py'
        files['app/eight_experiment.py']=ROOT/'app/eight_experiment.py'
    files['app/seven_batch.py']=src
    for key,path in files.items():
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(ROOT))
        require(not key.startswith(('reports/','evidence/','tools/','web/','.run/')))
    public={k:chamber.digest(v) for k,v in files.items()}
    if study=='B':code=digest(canonical(public))
    identity=digest(canonical(['HK8-local-blind-v1',str(ROOT),study,public]))
    folder=WORK/'chamber'/('e'+identity[:10])
    return files, public, identity, folder, code

def name(token,index,version):
    require(type(index) is int and 0<=index<SLOTS and version in ('v7','v8','v8b'))
    return digest(canonical([token,index,version]))[:26]

def prepare(study='A'):
    paths,public,key,folder,code=tree(study)
    require(folder.resolve().is_relative_to(WORK.resolve()) and
            not any(p.is_symlink() or p.is_junction() for p in [WORK,folder,folder.parent]))
    folder.mkdir(exist_ok=True,parents=True)
    probe=folder.parent/'outside-probe'
    if not probe.exists():
        with probe.open('xb') as f:f.write(b'read access must be denied')
    require(not probe.is_symlink() and probe.read_bytes()==b'read access must be denied')
    if not any(folder.iterdir()):
        # No access is granted to V8 itself. Only this new, empty directory.
        for slot in range(SLOTS):
            for arm in (('v7','v8') if study=='A' else ('v8b',)):
                lowbox.grant(folder,name(key,slot,arm))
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
        paths,pub,key,folder,version=tree('B' if arm=='v8b' else 'A')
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
