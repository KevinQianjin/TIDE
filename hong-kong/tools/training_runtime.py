"""Local training only. The distributable runtime never imports torch."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
for key, folder in [
    ("TORCH_HOME", "torch-home"),
    ("CUDA_CACHE_PATH", "cuda"),
    ("TRITON_CACHE_DIR", "triton"),
    ("TORCHINDUCTOR_CACHE_DIR", "inductor"),
    ("TORCH_EXTENSIONS_DIR", "torch-ext"),
]:
    os.environ.setdefault(key, str(ROOT / ".work" / folder))
if (ROOT / ".work/torch/torch").is_dir():
    sys.path.insert(0, ("\\\\?\\" if os.name == "nt" else "") + str(ROOT / ".work/torch"))


# Use the distributable NumPy/OpenBLAS build. The development environment
# also contains an alternate MKL runtime which cannot share torch's OpenMP DLL.
if (ROOT / "runtime/lib/numpy").is_dir():
    sys.path.insert(0, str(ROOT / "runtime/lib"))


def acceleration():
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA device required for the accelerated replication")
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    return torch, dict(
        device=torch.cuda.get_device_name(0),
        version=torch.__version__,
        cuda=torch.version.cuda,
        cc=list(torch.cuda.get_device_capability()),
    )
