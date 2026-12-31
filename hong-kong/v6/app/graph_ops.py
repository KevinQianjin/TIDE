"""Validated local CPU graph operators. Inputs never come from client buffers."""

import ctypes as ct
from functools import lru_cache
import numpy as np
from common import DATA, NATIVE


@lru_cache(maxsize=1)
def operations():
    api = ct.CDLL(str(NATIVE / "hydraulic.dll"))
    if api.version() != 401:
        raise RuntimeError("Unexpected graph ABI")
    i32 = np.ctypeslib.ndpointer(dtype="i4", flags=("C_CONTIGUOUS", "ALIGNED"))
    fp = np.ctypeslib.ndpointer(dtype="f4", flags=("C_CONTIGUOUS", "ALIGNED"))
    dp = np.ctypeslib.ndpointer(dtype="f8", flags=("C_CONTIGUOUS", "ALIGNED"))
    api.neighbours.argtypes = [ct.c_int] * 3 + [i32, i32, fp, fp]
    api.neighbours.restype = ct.c_int
    api.backsolve.argtypes = [ct.c_int] * 3 + [i32, i32, dp, dp, dp]
    api.backsolve.restype = ct.c_int
    return api


def gather(x, graph, names):
    op = operations()
    x = np.ascontiguousarray(x, dtype="f4")
    n, d = x.shape
    all_layers = [x]
    for name in names:
        ptr, idx = graph[name + "Ptr"], graph[name + "Idx"]
        h = np.empty_like(x)
        if ptr.shape != (n + 1,) or idx.ndim != 1 or op.neighbours(n, d, len(idx), ptr, idx, x, h):
            raise ValueError("Invalid public graph edges")
        all_layers.append(h)
    return np.concatenate(all_layers, axis=1)


@lru_cache(maxsize=1)
def factor():
    with np.load(DATA / "adaptive/water-operator.npz", allow_pickle=False) as f:
        return dict(f)


def solve(rhs, model=None):
    model = factor() if model is None else model
    p = model["order"]
    idx, ptr, value, diagonal = (model[k] for k in ("idx", "ptr", "value", "diagonal"))
    x = np.ascontiguousarray(rhs[p], dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    n, d = x.shape
    if (
        ptr.shape != (n + 1,)
        or idx.ndim != 1
        or value.shape != idx.shape
        or diagonal.shape != (n,)
        or operations().backsolve(n, d, len(idx), ptr, idx, value, diagonal, x)
    ):
        raise ValueError("Invalid factor")
    return x[model["perm"]].reshape(rhs.shape)
