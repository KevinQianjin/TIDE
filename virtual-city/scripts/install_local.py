"""Stage a relocatable Windows AMD64 CPython and verified dependencies, offline."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from bootstrap import package_info,verify_or_download

BUNDLE="python-3.14.6-embed-amd64.zip"
DIGEST="df901e84a896ff1ee720ad03377e0c8d8c2244fda79808aeeaff6316df1cb75c"
RUNTIME=ROOT/"runtime"
EXE=RUNTIME/"python"
LIB=RUNTIME/"lib"
PTH=b'python314.zip\n.\n..\\lib\n..\\..\\app\n'
def extract(f:Path,dest:Path):
    count=0
    with zipfile.ZipFile(f) as archive:
        for item in archive.infolist():
            target=(dest/item.filename).resolve()
            if not target.is_relative_to(dest.resolve()) or not target.is_relative_to(ROOT):
                raise RuntimeError("Unexpected archive member")
            if item.is_dir():
                continue
            data=archive.read(item)
            if target.is_file() and data==target.read_bytes():
                continue
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
            count+=1
    return count

def main():
    if os.name!='nt' or sys.version_info[:2]!=(3,14) or sys.maxsize<=2**32:
        raise SystemExit("Windows x64, Python 3.14 required for this build")
    if '--stage-python' in sys.argv:
        f=RUNTIME/BUNDLE
        if hashlib.sha256(f.read_bytes()).hexdigest()!=DIGEST:
            raise RuntimeError("Python archive mismatches python.org SHA-256")
        extract(f,EXE)
        (EXE/'python314._pth').write_bytes(PTH)
        print("CPython 3.14.6 embedded, isolated search paths.")
    if not (EXE/'python.exe').is_file() or (EXE/'python314._pth').read_bytes()!=PTH:
        raise RuntimeError("Missing embedded Python. Restore the runtime folder from the original package.")
    files=[Path(verify_or_download(row)) for row in package_info()]
    changed=sum(extract(f,LIB) for f in files)
    print(f"Offline check passed. Verified {len(files)} wheels, restored {changed} files.")
if __name__=="__main__":
    main()