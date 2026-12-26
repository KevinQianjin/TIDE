"""Reproduce the two-stage ranking and expert calibration in a private scratch copy.

Run with the packaged interpreter. The example generator never reads the
live record folder. Existing model files and verification results stay intact.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import mkdtemp

from common import ROOT
from receipts import digest, require

TRAINER = r"""import sys,runpy
from pathlib import Path
source=Path(sys.argv.pop(1))
if (source/"torch").is_dir():
    sys.path.insert(0,str(source))
sys.path.insert(0,"tools")
runpy.run_path(sys.argv.pop(1),run_name="__main__")
"""
SAMPLE = r"""from common import ROOT
import sys
sys.path.insert(0,str(ROOT/"tools"))
from model_examples import STUDY,MODES,catalogue,np,create
from priority_examples import capture
for m in MODES:
    (STUDY/m).mkdir(parents=True,exist_ok=True)
    links=catalogue(m)["links"]
    eligible=np.array([i for i,d in enumerate(links) if d["k"] not in ("tie","reservoir")],dtype="i4")
    for split,n in (("train",12),("validation",4)):
        for j in range(n):
            create(m,split,j,eligible)
    for split in ("train","validation","calibration"):
        capture(m,split,0)
    print(m,"pilot inputs OK",flush=True)
(STUDY/"generated.json").write_text('{"smoke":true}',encoding="ascii")
"""
CHECK = r"""from common import ROOT
import sys
sys.path.insert(0,str(ROOT/"tools"))
from verify_selection import weights
for m in ("supply","drain"):
    weights(m)
    print(m,"training reports and parameter files agree",flush=True)
"""


def workspace():
    base = ROOT / ".work"
    base.mkdir(exist_ok=True)
    require(base.resolve().parent == ROOT and not base.is_symlink())
    folder = Path(mkdtemp(prefix="fit-", dir=base))
    # Use exactly the distributable source files. Keep the private record
    # archive, training caches and held-out data out of this project copy.
    required = [
        "data/city/projection.json",
        "data/rain.json",
        "data/stations.json",
        "data/physics/ratings.npz",
        "data/adaptive/water-operator.npz",
        "data/adaptive/drain-reference.npz",
        "data/adaptive/supply-eligible.npz",
        "data/adaptive/drain-transfer.npz",
    ]
    for mode in ("supply", "drain"):
        required.extend(
            "data/city/" + mode + suffix for suffix in (".npz", ".json.gz", "_survey.npz")
        )
        required.extend(
            "data/adaptive/" + mode + suffix
            for suffix in ("-gnn.npz", "-graph.npz", "-selection.npz")
        )
    selected = [ROOT / f for f in required]
    selected.extend((ROOT / "app").rglob("*.py"))
    selected.extend((ROOT / "tools").glob("*.py"))
    selected.extend(
        p
        for p in (ROOT / "runtime").rglob("*")
        if p.is_file()
        and p.suffix not in (".pyc", ".pdb", ".obj", ".lib")
        and "__pycache__" not in p.parts
    )
    for p in selected:
        require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(ROOT))
        to = folder / p.relative_to(ROOT)
        to.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(p, to)
    (folder / "reports/selection").mkdir(parents=True)
    return folder


def install(folder, mode, kind):
    base = folder / ".work/selection-train/trained"
    wt = base / (mode + "-" + ("selection" if kind == "training" else kind) + ".npz")
    evidence = base / (mode + "-" + kind + ".json")
    row = json.loads(evidence.read_bytes())
    require(row["mode"] == mode and digest(wt.read_bytes()) == row["weights"])
    # Only the fresh scratch copy is changed.
    shutil.copyfile(wt, folder / "data/adaptive" / wt.name)
    shutil.copyfile(evidence, folder / "reports/selection" / evidence.name)


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--cuda-python",
        required=True,
        type=Path,
        help="64-bit CPython 3.14 with CUDA-enabled PyTorch",
    )
    p.add_argument("--workers", type=int, default=5, choices=range(1, 7))
    p.add_argument(
        "--smoke", action="store_true", help="Tiny local GPU and generator check, no fitted release"
    )
    args = p.parse_args()
    train = args.cuda_python.resolve(strict=True)
    require(train.is_file() and train.name.lower() in ("python.exe", "python3.exe", "python3.14.exe"))
    folder = workspace()
    print("Independent copy", folder, flush=True)
    env = os.environ.copy()
    env.update(
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1",
        TIDE_HK_ROOT=str(folder),
    )
    py = folder / "runtime/python/python.exe"
    common = ["-I", "-B", "-X", "utf8", "-u"]

    def execute(*parts):
        subprocess.run(parts, env=env, cwd=folder, check=True)

    def cpu(*parts):
        execute(py, *common, *parts)

    def gpu(*parts):
        execute(train, *common, "-c", TRAINER, ROOT / ".work/torch", *parts)

    execute(train, *common, "-c", "import sys;sys.exit(0 if sys.version_info[:2]==(3,14) else 1)")
    if args.smoke:
        cpu("-c", SAMPLE)
        for mode in ("supply", "drain"):
            gpu("tools/fit_selection.py", mode, "--epochs", "2", "--smoke")
        print("Pilot only. No deployment or comparison scores.", flush=True)
        return
    jobs = ["--workers", str(args.workers)]
    cpu("tools/model_examples.py", *jobs)
    for mode in ("supply", "drain"):
        gpu("tools/fit_selection.py", mode, "--epochs", "36")
        install(folder, mode, "training")
        cpu("tools/priority_examples.py", mode, *jobs)
        gpu("tools/fit_priority.py", mode, "--epochs", "40")
        install(folder, mode, "priority")
        cpu("tools/fit_policy.py", mode)
        install(folder, mode, "policy")
    cpu("-c", CHECK)
    print("Compare this run with the shipped weights under", folder / "reports/selection", flush=True)


if __name__ == "__main__":
    main()
