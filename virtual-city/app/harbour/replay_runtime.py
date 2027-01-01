"""Select the OpenBLAS kernel used to reproduce the archived district and city runs."""
from __future__ import annotations


def supports_reference_kernel() -> bool:
    # The bundled NumPy wheel checks both CPU features and OS vector-state support.
    # Never force AVX2/FMA instructions when the feature probe is unavailable.
    try:
        from numpy._core._multiarray_umath import __cpu_features__
    except ImportError:
        return False
    return bool(__cpu_features__.get("X86_V3"))


if __name__ == "__main__":
    if not supports_reference_kernel():
        print("Replay uses native OpenBLAS dispatch. Exact reference values may differ.")
        raise SystemExit(3)
    print("Replay uses the OpenBLAS Haswell kernel (x86-64-v3).")
