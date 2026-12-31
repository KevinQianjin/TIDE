"""Offline file and observer verification. No network or challenge inputs."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hashlib import file_digest
import json
import os


ROOT=Path(__file__).resolve().parents[1]


def check_files(root):
    manifest=json.loads((root/"V9-LOCK.json").read_bytes())
    if manifest["version"]!=9 or not manifest["files"]:
        raise ValueError("Invalid V9 installation manifest")
    for k,expected in manifest["files"].items():
        path=root/k
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            raise ValueError("Missing file or external path "+k)
        with path.open("rb") as f:
            if file_digest(f,"sha256").hexdigest()!=expected:
                raise ValueError("Unexpected bytes in "+k)
    # Never allow extra Python modules to shadow a pinned dependency in
    # a reconstructed public installation. The development copy has more tools.
    if manifest["edition"]=="distribution":
        for path in (root/"app").rglob("*.py"):
            if path.relative_to(root).as_posix() not in manifest["files"]:
                raise ValueError("Untracked application module")
    return manifest


def main():
    os.chdir(ROOT)
    m=check_files(ROOT)
    from nine_default import OBSERVER, USE_PROJECTION
    from nine_desktop import prepare
    if not (m["observer"]==OBSERVER==prepare() and m["projection"] is USE_PROJECTION):
        raise ValueError("Wrong public observer or forecast rule")
    print("PASS   TIDE HK V9",m["edition"],len(m["files"]),"files")
    print("Observer",OBSERVER)
    print("Central estimate for verified silent drainage links",USE_PROJECTION)


if __name__=="__main__":
    main()
