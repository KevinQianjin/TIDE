"""Build an explicitly labelled local demo from the verified v6 archive and Git.

Never modifies the source release archive, its manifest or checkout web bundles.
"""
import argparse
from contextlib import contextmanager
import hashlib
import io
import json
import os
import tempfile
from pathlib import Path, PurePosixPath
import subprocess
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parents[1]
V6_PREFIX = "hong-kong/v6/"
OVERLAY_FOLDERS = {"app", "web", "licenses", "tests", "docs", "reports", "data", "native", "ui", "tools"}
OVERLAY_ROOT_FILES = {"START.bat", "JUDGE.bat", "VERIFY.bat"}
BASE_SHA = "69a98f5ec3b856741075224395abc183679044edfbf8b5409d805af914a9d619"
PREFIX = "TIDE-HK-development/"
PREVIEW = ("tide.js", "blindRemote.js", "adaptive.css", "blind.css")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def select_overlays(tracked):
    """Only V6 source areas; never recurse through the independent V9 edition."""
    overlays = {}
    for name in tracked:
        if not name.startswith(V6_PREFIX):
            continue
        relative = name[len(V6_PREFIX):]
        parts = PurePosixPath(relative).parts
        if not parts or ".." in parts or "\\" in relative:
            raise ValueError("Invalid V6 source path")
        if (len(parts) == 1 and relative in OVERLAY_ROOT_FILES
                or len(parts) > 1 and parts[0] in OVERLAY_FOLDERS):
            overlays[relative] = ROOT / relative
    return overlays


def _write_archive(release, output, overlays, additions):
    output.parent.mkdir(parents=True, exist_ok=True)
    hashes = {}
    with ZipFile(release) as base, ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=6) as bundle:
        files = {}
        for entry in base.infolist():
            if entry.is_dir():
                continue
            if not entry.filename.startswith("TIDE-HK-v6/"):
                raise ValueError("Unexpected release archive root")
            name = entry.filename[len("TIDE-HK-v6/"):]
            if PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts or "\\" in name or name in files:
                raise ValueError("Invalid or duplicate release member")
            if name == "SHA256SUMS.txt":
                name = "RELEASE-SHA256SUMS.txt"
            if name != "GET-ASSETS.cmd":
                files[name] = entry
        for name in sorted(set(files) | set(overlays) | set(additions)):
            if name in overlays and (overlays[name].is_symlink() or not overlays[name].resolve().is_relative_to(ROOT)):
                raise ValueError("Source overlay outside V6")
            typ = ZIP_STORED if Path(name).suffix.lower() in {".mbtiles", ".npz", ".gz", ".zip", ".png", ".pdf", ".webp", ".woff2"} else ZIP_DEFLATED
            source = io.BytesIO(additions[name]) if name in additions else overlays[name].open("rb") if name in overlays else base.open(files[name])
            h = hashlib.sha256()
            info = ZipInfo(PREFIX + name)
            info.compress_type = typ
            with source, bundle.open(info, "w", force_zip64=True) as dest:
                while chunk := source.read(1024 * 1024):
                    dest.write(chunk)
                    h.update(chunk)
            hashes[name] = h.hexdigest()
        bundle.writestr(PREFIX + "DEVELOPMENT-SHA256SUMS.txt", "".join(f"{value}  {name}\n" for name, value in sorted(hashes.items())))
    with ZipFile(output) as bundle:
        for name, expected in hashes.items():
            with bundle.open(PREFIX + name) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError("Packaged file differs: " + name)
    return len(hashes) + 1


def _publish_archive(pending, output):
    if os.name == "nt":
        # Windows rename is atomic on this volume and refuses an existing name.
        pending.rename(output)
    else:
        os.link(pending, output)


def validate_outputs(output, with_report=False):
    if output.suffix.lower() != ".zip":
        raise ValueError("Development output must have a .zip suffix")
    for path in (output, output.with_suffix(".json")) if with_report else (output,):
        if path.exists():
            raise FileExistsError(path)


@contextmanager
def staged_archive(release, output, overlays, additions):
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix="." + output.stem + "-", suffix=".pending", dir=output.parent, delete=False) as stream:
        pending = Path(stream.name)
    try:
        count = _write_archive(release, pending, overlays, additions)
        yield count, pending
    finally:
        pending.unlink(missing_ok=True)


def assemble_archive(release, output, overlays, additions):
    """Publish only a verified archive; an existing destination is never replaced."""
    validate_outputs(output)
    with staged_archive(release, output, overlays, additions) as (count, pending):
        _publish_archive(pending, output)
    return count


def publish_development(release, output, overlays, additions, source_commit):
    """Protect ZIP and JSON destinations, including concurrent creation."""
    validate_outputs(output, with_report=True)
    report_path = output.with_suffix(".json")
    with staged_archive(release, output, overlays, additions) as (count, pending):
        result = dict(archive=str(output), sourceCommit=source_commit, baseSha256=BASE_SHA,
                      sha256=sha(pending), files=count, bytes=pending.stat().st_size)
        data = (json.dumps(result, indent=2) + "\n").encode("utf8")
        report_pending = None
        try:
            with tempfile.NamedTemporaryFile(prefix="." + output.stem + "-report-", suffix=".pending", dir=output.parent, delete=False) as stream:
                report_pending = Path(stream.name)
                stream.write(data)
            identity = report_pending.stat()
            _publish_archive(report_pending, report_path)
            try:
                _publish_archive(pending, output)
            except BaseException:
                # Remove only our own unchanged report if the ZIP lost a race.
                # Preserve any report another process replaced or edited.
                try:
                    current = report_path.lstat()
                    if (not report_path.is_symlink() and (current.st_dev, current.st_ino) == (identity.st_dev, identity.st_ino)
                            and report_path.read_bytes() == data):
                        report_path.unlink()
                except OSError:
                    pass
                raise
        finally:
            if report_pending is not None:
                report_pending.unlink(missing_ok=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=ROOT / "TIDE-Hong-Kong-v6-Windows-x64.zip")
    parser.add_argument("--output", type=Path, default=ROOT / ".work/development/TIDE-HK-development.zip")
    opt = parser.parse_args()
    output = opt.output.resolve()
    if not output.is_relative_to((ROOT / ".work").resolve()):
        parser.error("output must be a new ZIP inside hong-kong/v6/.work")
    try:
        validate_outputs(output, with_report=True)
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
    if sha(opt.release) != BASE_SHA:
        raise ValueError("Release archive checksum does not match the pinned v6 base")
    repo = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, text=True).strip()).resolve()
    if (repo / V6_PREFIX).resolve() != ROOT.resolve():
        raise ValueError("Build from the hong-kong/v6 source checkout")
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=normal", "--", V6_PREFIX], cwd=repo).strip():
        raise ValueError("Commit the V6 source changes before packaging")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    subprocess.run(["node", str(ROOT / "ui/bundle-blind.cjs"), "--preview"], cwd=ROOT, check=True)
    sources = subprocess.check_output(["git", "ls-files", "--full-name", "-z", "--", V6_PREFIX], cwd=repo).decode().split("\0")
    overlays = select_overlays(sources)
    for name in PREVIEW:
        path = ROOT / ".work/preview" / name
        if not path.is_file():
            raise ValueError("Build the preview first")
        overlays["web/" + name] = path
    start = ('@echo off\r\nsetlocal\r\ncd /d "%~dp0"\r\n'
             'title TIDE Hong Kong - DEVELOPMENT BUILD\r\n'
             'echo DEVELOPMENT BUILD - not an official release. Read DEVELOPMENT.md.\r\n'
             'set OPENBLAS_NUM_THREADS=1\r\nset OMP_NUM_THREADS=1\r\nset MKL_NUM_THREADS=1\r\n'
             'runtime\\python\\python.exe -I -B -X utf8 -m metropolis %*\r\nexit /b %errorlevel%\r\n').encode()
    additions = {
        "START.bat": start, "START-DEVELOPMENT.cmd": start,
        "VERIFY.bat": b"@echo off\r\necho Development build: use VERIFY-DEVELOPMENT.cmd for file checks.\r\nexit /b 1\r\n",
        "VERIFY-DEVELOPMENT.cmd": b'@echo off\r\ncd /d "%~dp0"\r\nruntime\\python\\python.exe -I -B -X utf8 tools\\verify_development.py\r\nexit /b %errorlevel%\r\n',
        "DEVELOPMENT.md": (
            "# TIDE Hong Kong development demo\n\n"
            f"Source commit: `{commit}`. Base release SHA-256: `{BASE_SHA}`.\n\n"
            "Extract the entire ZIP to a short writable Windows x64 path and run "
            "START-DEVELOPMENT.cmd. Use Chrome or Edge. The original runtime, native "
            "engines, maps, models and licences are retained. This build overlays "
            "committed source and newly built UI assets.\n\n"
            "This is an unofficial development build, not a new certified release. "
            "VERIFY-DEVELOPMENT.cmd checks hashes and manifest completeness. Root "
            ".run, .work, records and test-records directories are mutable runtime "
            "outputs and excluded from that check. The original "
            "release manifest is retained as RELEASE-SHA256SUMS.txt for provenance; "
            "it does not describe this modified build. Published historical scores "
            "remain historical. The SWMM continuity failure is unresolved; do not use "
            "this demo for operational flood warnings or field decisions.\n"
        ).encode(),
    }
    result = publish_development(opt.release, output, overlays, additions, commit)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
