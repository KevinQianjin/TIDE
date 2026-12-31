"""Reproduce the original v5 verification, including its source audit.

Only the earlier source/packaging files need a separate copy. Every restored
byte, including the historical verifier, is checked against the original
manifest before any code from the isolated temporary tree runs.
"""

from pathlib import Path
import tempfile
import argparse
import subprocess
import sys
import hashlib
import shutil
import zipfile
from common import ROOT
from receipts import require, digest

sys.path.insert(0, str(ROOT / "tools"))
from six_protocol import ORIGINAL  # noqa: E402

RELEASE_SHA = "6c8140c6d149c3e82d3e6c03f329608abf4e457b57c55eede38ee5d4969fea4a"
PACK = ROOT / "reports/autonomy/v5-originals.zip"
FILE = "SHA256SUMS.txt"


def hashed(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked(blob):
    require(digest(blob) == ORIGINAL, "Different v5 reference manifest")
    names = {FILE: ORIGINAL}
    for line in blob.decode("utf8").splitlines():
        value, name = line.split("  ", 1)
        p = Path(name)
        require(not p.is_absolute() and not p.drive and ".." not in p.parts and p.as_posix() == name)
        require(name not in names)
        names[name] = value
    require(len(names) == 971)
    return names


def prepare(reference):
    require(hashed(reference) == RELEASE_SHA)
    prefix = "TIDE-AI/"
    temp = ROOT / ".work/v5-originals.pending"
    temp.parent.mkdir(exist_ok=True, parents=True)
    PACK.parent.mkdir(exist_ok=True, parents=True)
    with (
        zipfile.ZipFile(reference) as old,
        zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as out,
    ):
        names = checked(old.read(prefix + FILE))
        require(len(old.namelist()) == len(names))
        for name, expected in names.items():
            # Store the entire previous source tree plus the original manual,
            # changed web assets and launch files. Never capture any .run data.
            if (
                name == FILE
                or name.startswith(("app/", "ui/", "tools/", "tests/"))
                or name.endswith((".md", ".bat", ".html", ".js", ".css"))
                or hashed(ROOT / name) != expected
            ):
                raw = old.read(prefix + name)
                require(digest(raw) == expected)
                entry = zipfile.ZipInfo(name, (2026, 12, 26, 0, 0, 0))
                out.writestr(entry, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        print("Archived prior versions", len(out.namelist()))
    temp.replace(PACK)


def restore(folder):
    with zipfile.ZipFile(PACK) as originals:
        names = checked(originals.read(FILE))
        included = set(originals.namelist())
        require(len(included) == len(originals.infolist()) and included <= names.keys())
        for name, expected in names.items():
            dst = folder / name
            require(dst.resolve().is_relative_to(folder))
            dst.parent.mkdir(exist_ok=True, parents=True)
            if name in included:
                dst.write_bytes(originals.read(name))
            else:
                src = ROOT / name
                require(src.is_file() and not src.is_symlink() and src.resolve().is_relative_to(ROOT))
                shutil.copyfile(src, dst)
            require(hashed(dst) == expected, "Changed v5 material " + name)
    return len(names)


def check():
    directory = ROOT / ".run"
    directory.mkdir(exist_ok=True)
    require(not directory.is_symlink() and directory.resolve().is_relative_to(ROOT))
    with tempfile.TemporaryDirectory(dir=directory, prefix="ref-") as base:
        folder = Path(base).resolve() / "TIDE-AI"
        count = restore(folder)
        print("Original v5 manifest pinned, restored", count, "files.", flush=True)
        subprocess.run(
            [
                str(folder / "runtime/python/python.exe"),
                "-I",
                "-B",
                "-X",
                "utf8",
                "-u",
                "tools/verify.py",
            ],
            cwd=folder,
            check=True,
        )
    print("All prior release checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", type=Path)
    opt = parser.parse_args()
    if opt.prepare:
        prepare(opt.prepare)
    else:
        check()
