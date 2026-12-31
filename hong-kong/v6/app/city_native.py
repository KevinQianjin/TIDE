"""Typed bridge for the EPANET batching helper and surface solver."""

import ctypes as ct
from functools import lru_cache
import numpy as np
from common import NATIVE

P = ct.c_void_p
Integer = ct.c_int
D = ct.c_double


def arr(kind):
    return np.ctypeslib.ndpointer(dtype=np.dtype(kind), flags=("C_CONTIGUOUS", "ALIGNED"))


@lru_cache(maxsize=1)
def lib():
    c = ct.CDLL(str(NATIVE / "city.dll"))
    if c.tide_version() != 300:
        raise RuntimeError("Unexpected city solver version")
    for fn in [c.node_set, c.values]:
        fn.argtypes = [P, P, Integer, arr("i"), Integer, arr("d")]
        fn.restype = Integer
    iv = arr("i")
    fv = arr("f")
    dv = arr("d")
    bv = arr("u1")
    uv = arr("u4")
    c.route.argtypes = [Integer, Integer, Integer, iv, iv, bv, *([dv] * 8), fv, dv, dv, dv]
    c.route.restype = Integer
    c.raster.argtypes = [Integer, Integer, uv, bv]
    c.raster.restype = P
    c.destroy.argtypes = [P]
    c.destroy.restype = None
    c.overland.argtypes = [P, Integer, iv, dv, Integer, iv, D]
    c.overland.restype = Integer
    c.snapshot.argtypes = [P, Integer, uv, dv, Integer, iv, fv]
    c.snapshot.restype = Integer
    c.footprint.argtypes = [P, Integer, iv, iv]
    c.footprint.restype = Integer
    c.extremes.argtypes = [P, iv]
    c.extremes.restype = None
    return c
