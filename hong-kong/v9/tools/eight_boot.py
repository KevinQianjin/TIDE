"""Local research bootstrap. The sealed agents never load this module."""
from pathlib import Path
import os
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"app"), str(ROOT/"tools")]
import common
if "TIDE_V8_TEMP" in os.environ:
    private_temp = Path(os.environ["TIDE_V8_TEMP"])
    if not private_temp.is_dir() or private_temp.is_junction() or private_temp.is_symlink():
        raise ValueError("A local development scratch directory is required")
    for name in ("TEMP", "TMP", "TMPDIR"):
        os.environ[name] = str(private_temp)
    tempfile.tempdir = str(private_temp)
OUT = ROOT/"reports/v8"
STUDY = ROOT/"evidence"
MODELS = ROOT/"data/v8"
TRAIN = STUDY/"development"
for entry in (OUT, STUDY, MODELS, TRAIN):
    entry.mkdir(exist_ok=True, parents=True)

def torch_device():
    # Reuse the read-only local development installation. Nothing is fetched.
    import numpy as np
    import torch
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    if not torch.cuda.is_available():
        raise RuntimeError("This research run needs the local GPU")
    return torch, dict(name=torch.cuda.get_device_name(0),cuda=torch.version.cuda,version=torch.__version__,numpy=np.__version__)
