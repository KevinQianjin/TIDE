"""A replay can select one supported kernel without exposing operator inputs."""
from unittest.mock import patch

import pytest

from harbour import channel


def test_incomplete_cpu_probe_keeps_native_dispatch(monkeypatch):
    from numpy._core import _multiarray_umath

    # AVX2 alone does not establish support for the full reference feature set.
    monkeypatch.setattr(_multiarray_umath, "__cpu_features__", {"AVX2": True}, raising=False)
    assert not channel.supports_reference_kernel()
    monkeypatch.delattr(_multiarray_umath, "__cpu_features__")
    assert not channel.supports_reference_kernel()


@pytest.mark.parametrize("requested,supported,expected", [
    ("Haswell", True, "Haswell"),
    ("Haswell", False, None),
    ("Haswell-operator-input", True, None),
    (None, True, None),
])
def test_worker_replay_environment(monkeypatch, requested, supported, expected):
    monkeypatch.setenv("OPERATOR_SETUP", "private")
    monkeypatch.setenv("OPENBLAS_NUM_THREADS", "8")
    if requested is None:
        monkeypatch.delenv("OPENBLAS_CORETYPE", raising=False)
    else:
        monkeypatch.setenv("OPENBLAS_CORETYPE", requested)
    monkeypatch.setattr(channel, "supports_reference_kernel", lambda: supported)

    # Inspect the launch boundary without executing a forced kernel on this CPU.
    with patch.object(channel.subprocess, "Popen") as start:
        channel.Channel("drains", isolated=True).close()
    env = start.call_args.kwargs["env"]
    assert env.get("OPENBLAS_CORETYPE") == expected
    assert env["OPENBLAS_NUM_THREADS"] == "1"
    assert "OPERATOR_SETUP" not in env
