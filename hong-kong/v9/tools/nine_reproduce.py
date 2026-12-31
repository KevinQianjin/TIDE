"""Repeat the public experiment in a newly built Windows distribution.

No historical private worlds or results are required. Each installation
commits its own draw. The publication receipts are not used to select a case.
"""
from pathlib import Path
import argparse
import contextlib
import json
import os
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/"reports/v9"
PRIVATE=ROOT/"evidence/v9"
ORDER=("pilot","screen","development","qualification","fresh")


def read(path):
    return json.loads(path.read_bytes())


def run(name,*args):
    command=[sys.executable,"-I","-B","-X","utf8","-u",str(ROOT/"tools"/("nine_"+name+".py")),*args]
    print("Running","nine_"+name,*args,flush=True)
    subprocess.run(command,cwd=ROOT,check=True)


@contextlib.contextmanager
def exclusive():
    # The kernel releases the lock if the host exits mid-study. Keep the
    # zero-length lock file in the private study directory across resumes.
    import msvcrt
    PRIVATE.mkdir(exist_ok=True,parents=True)
    with (PRIVATE/"study.lock").open("a+b") as f:
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)


def study(args):
    if not (PUBLIC/"locked.json").exists():
        # Desktop smoke tests can precede registration. They contain the
        # hashes of static assets only and never reserve a trial or a draw.
        seen={p.name for p in PUBLIC.glob("*.json")}
        if any(PRIVATE.glob("*.json")) or seen-{"asset-check.json","launch-check.json"}:
            raise RuntimeError("Incomplete pre-registration. Preserve these files for review.")
        run("topology")
        run("design")
        run("smoke")
        run("stages","--freeze")
    else:
        run("stages")
    run("controls")
    if not (PUBLIC/"boundary.json").exists():
        run("boundary")
    if not (PUBLIC/"impact-plan.json").exists():
        run("impact","--register")
    for stage in ORDER[1:ORDER.index(args.through)+1]:
        if not (PUBLIC/(stage+".json")).is_file():
            run("trials","--names",stage,"--workers",str(args.workers))
        run("score",stage)
        record=read(PUBLIC/(stage+".json"))
        if stage=="qualification" or stage=="fresh":
            run("action",stage)
        if stage=="fresh":
            run("findings")
            run("impact")
        if record["go"] is not True:
            raise SystemExit("Stop at "+stage+". The conditional estimator did not pass this draw.")
    print("Completed through",args.through,"in",PUBLIC)
    print("No release configuration was changed.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--through",choices=ORDER,default="pilot")
    p.add_argument("--workers",type=int,choices=range(1,11),default=2)
    args=p.parse_args()
    if os.name!="nt" or read(ROOT/"V9-LOCK.json")["edition"]!="distribution":
        raise RuntimeError("Use the assembled Windows distribution, never a development archive")
    for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[k]="1"
    run("verify")
    with exclusive():
        study(args)


if __name__=="__main__":
    main()
