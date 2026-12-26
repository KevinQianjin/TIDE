"""Boot checks: every module imports; stubs name their rung; verify() runs."""

from __future__ import annotations

import ast
import importlib
import re

import pytest

from bbx.verify import MODULES as VERIFIED_MODULES
from bbx.verify import ROOT, self_check, verify


MODULES = ["bbx.contracts", "bbx.sim", "bbx.family", "bbx.changes", "bbx.belief",
           "bbx.selectors", "bbx.identify", "bbx.loop", "bbx.metrics", "bbx.evals", "bbx.cli"]


@pytest.mark.parametrize("name", MODULES)
def test_import(name):
    importlib.import_module(name)


def test_stub_names_its_rung():
    for path, _, _ in VERIFIED_MODULES:
        source = (ROOT / path).read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source, filename=path)):
            if not isinstance(node, ast.Raise):
                continue
            match node.exc:
                case ast.Call(
                    func=ast.Name(id="NotImplementedError"),
                    args=[ast.Constant(value=str() as message), *_],
                ):
                    assert re.match(r"R-[0-9]+\b", message), f"{path}:{node.lineno}: {message!r}"
                case ast.Call(func=ast.Name(id="NotImplementedError")) | ast.Name(id="NotImplementedError"):
                    pytest.fail(f"{path}:{node.lineno}: stub must name its rung in a literal message")


def test_verify_runs():
    self_check()
    assert verify() == 0
