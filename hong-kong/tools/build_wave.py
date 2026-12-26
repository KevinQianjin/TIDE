"""Build an optional research DLL, separate from the stock engine. No network access.

Put the unmodified src/solver tree from US EPA SWMM tag v5.2.4 in
.work/swmm-source/src/solver and supply the path to Zig via --zig.
Only dynwave.c in the staging area is extended. No link momentum, mass
accounting, output or threshold source is edited.
"""

from common import ROOT
from pathlib import Path
import argparse
import hashlib
import subprocess
import json


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(zig):
    src = ROOT / ".work/swmm-source/src/solver"
    out = ROOT / ".work/cvsrc"
    out.mkdir(parents=True, exist_ok=True)
    patch = ROOT / "native/control_volume.inc"
    target = ROOT / ".work/tide_cv.dll"
    files = sorted(p for p in src.rglob("*") if p.suffix in (".c", ".h"))
    if not files or not (src / "include/swmm5.h").exists():
        raise ValueError("Missing US EPA SWMM 5.2.4 solver")
    original = (src / "dynwave.c").read_text(encoding="utf8")
    if "Build 5.2.4" not in original:
        raise ValueError("Unsupported upstream version")
    f = original
    for a, b in [
        ("void dynwave_init()", '#include "control_volume.inc"\n\nvoid dynwave_init()'),
        ("    FREE(Xnode);", "    tide_close();\n    FREE(Xnode);"),
        (
            "    if ( ErrorCode ) return 0;\n    Steps = 0;",
            "    if ( ErrorCode ) return 0;\n    if ( TideMode ) return tide_execute(tStep);\n    Steps = 0;",
        ),
    ]:
        if f.count(a) != 1:
            raise ValueError("Unexpected upstream structure")
        f = f.replace(a, b)
    (out / "dynwave.c").write_text(f, encoding="utf8")
    flags = [
        "cc",
        "-target",
        "x86_64-windows-gnu",
        "-ffp-contract=off",
        "-march=x86_64",
        "-shared",
        "-O3",
        "-s",
        "-fno-sanitize=undefined",
        "-Wno-deprecated-non-prototype",
        "-I.work/swmm-source/src/solver",
        "-I.work/swmm-source/src/solver/include",
        "-Inative",
    ]
    args = [
        (out / p.name if p.name == "dynwave.c" else p).relative_to(ROOT).as_posix()
        for p in files
        if p.suffix == ".c" and p.parent == src
    ]
    subprocess.run([zig, *flags, *args, "-o", str(target.relative_to(ROOT))], cwd=ROOT, check=True)
    meta = dict(
        source="https://github.com/USEPA/Stormwater-Management-Model/tree/v5.2.4/src/solver",
        zig=subprocess.check_output([zig, "version"], text=True).strip(),
        flags=flags,
        inputs={p.relative_to(src).as_posix(): digest(p) for p in files},
        extension=digest(patch),
        staged=digest(out / "dynwave.c"),
        binary=digest(target),
    )
    (out / "provenance.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
    print("TIDE research build", len(args), meta["binary"])


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("--zig", type=Path, required=True)
    main(arg.parse_args().zig)
