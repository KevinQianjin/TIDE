"""Create a fully local Windows x64 runtime. No network and no external build dependencies."""

from pathlib import Path
import hashlib
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
import argparse

ROOT = Path(__file__).resolve().parents[1]
NAME = "TIDE-HK-v6"
ARCHIVE = "TIDE-Hong-Kong-v6-Windows-x64.zip"


def selected():
    for folder in (
        "app",
        "web",
        "runtime",
        "licenses",
        "tests",
        "docs",
        "reports",
        "data/city",
        "data/adaptive",
        "data/autonomy",
        "data/physics",
        "native",
        "ui",
    ):
        for p in (ROOT / folder).rglob("*"):
            if (
                p.is_file()
                and not p.name.startswith("development.")
                and "__pycache__" not in p.parts
                and p.suffix.lower()
                not in {".pdb", ".lib", ".pyc", ".obj", ".tmp", ".key", ".pem", ".log"}
                and not any(
                    part.startswith(".") or part == "node_modules"
                    for part in p.relative_to(ROOT).parts
                )
            ):
                if p.relative_to(ROOT).as_posix() in {
                    # Keep the external DEVB report and its raster in the private workspace.
                    "web/figure3.png",
                    "web/city.html",
                    "web/city.js",
                    "web/adaptive.html",
                    "web/adaptive.js",
                    "web/blind.html",
                    "web/blind.js",
                    "ui/app.jsx",
                    "ui/atlas.js",
                    "ui/overlays.jsx",
                    "ui/panel.jsx",
                    "ui/build.cjs",
                }:
                    continue
                yield p
    for name in (
        "START.bat",
        "JUDGE.bat",
        "VERIFY.bat",
        "README.md",
        "README.en.md",
        "data/stations.json",
        "data/index.sqlite",
        "data/rain.json",
        "data/HongKong.mbtiles",
        "data/sources.csv",
        "data/sources.json",
        "data/raw/HKO.csv",
        "data/raw/archive.csv",
        "data/raw/archive2.csv",
        "data/raw/archive3.csv",
        "data/raw/archive4.csv",
        "data/raw/gauge.json",
        "data/raw/hkoStations.json",
        "data/raw/catalog/hkoMap.json",
        "data/raw/sheets.json",
        "data/raw/b5.json",
        "data/raw/waterworks-2025.geojson",
    ):
        yield ROOT / name
    yield from (ROOT / "tools").glob("*.py")
    for name in (
        "six_check.cjs",
        "six_browser.cjs",
        "six_results.html",
        "six_report_check.cjs",
        "six_print.cjs",
        "citychallenge.cjs",
        "citylayout.cjs",
        "device_check.cjs",
        "field_check.cjs",
        "route_check.cjs",
        "scene_check.cjs",
        "package.json",
    ):
        yield ROOT / "tools" / name


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def member(p):
    if p.is_symlink() or not p.resolve().is_relative_to(ROOT):
        raise RuntimeError("Outside TIDE project")
    return NAME + "/" + p.relative_to(ROOT).as_posix()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    opt = parser.parse_args()
    if ROOT.name not in (NAME, "V6", "hong-kong-v6") or not __debug__:
        raise RuntimeError("Use an unoptimised interpreter in the TIDE-HK-2D directory")
    bundle = ROOT / ARCHIVE
    entries = sorted(selected())
    assert len(set(entries)) == len(entries)
    for p in entries:
        part = member(p)
        if p.name in {
            "GroundTruth.json",
            "Observations.jsonl",
            "Prediction.json",
            "Challenge.pdf",
        } or any(
            x in part for x in ("-private.json", "/records/", "/.work/", "/.run/", "/node_modules/")
        ):
            raise ValueError("Private session or work file")
        if p.name.lower() in {"figure3.png", "tungshinglei.pdf", "tungshinglei-trace.json"}:
            raise ValueError("Local-only reference")
    total = sum(p.stat().st_size for p in entries)
    print("Runtime", len(entries), "files", total, "bytes")
    if opt.dry_run:
        return
    manifest = ROOT / "SHA256SUMS.txt"
    manifest.write_text(
        "".join(sha(p) + "  " + member(p)[len(NAME) + 1 :] + "\n" for p in entries), encoding="utf8"
    )
    entries.append(manifest)
    temp = ROOT / ".work" / "portable.pending"
    temp.parent.mkdir(exist_ok=True)
    with ZipFile(temp, "w", compression=ZIP_DEFLATED, compresslevel=6) as package:
        for p in entries:
            typ = (
                ZIP_STORED
                if p.suffix.lower()
                in (".mbtiles", ".png", ".pdf", ".woff2", ".npz", ".zip", ".gz", ".webp")
                else ZIP_DEFLATED
            )
            package.write(p, member(p), compress_type=typ)
    with ZipFile(temp) as package:
        assert package.testzip() is None
        assert len(package.namelist()) == len(entries)
        for p in entries:
            f = member(p)
            assert package.getinfo(f).file_size == p.stat().st_size
            assert hashlib.sha256(package.read(f)).hexdigest() == sha(p)
    temp.replace(bundle)
    (ROOT / (bundle.name + ".sha256")).write_text(
        sha(bundle) + "  " + bundle.name + "\n", encoding="ascii"
    )
    print("Verified", bundle.name, bundle.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
