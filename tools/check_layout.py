"""Offline checks for a TIDE Git checkout. Requires Python 3.10+ and Git."""

from hashlib import sha256
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
CITY = "virtual-city"
REPLAYS = ("FLOOD", "MAPS", "REPRODUCE", "RESEARCH", "SERVICE")
LINK = re.compile(r'\]\(([^)\n]+)\)|(?:href|src)="([^"]+)"')
# Only these V6 paths may be supplied by GET-ASSETS.cmd after checkout.
RESTORED = re.compile(
    r"(?:runtime/.*|data/(?:city/.*|physics/.*|autonomy/drain-(?:test|witness)\.npz|"
    r"adaptive/drain-transfer\.npz|HongKong\.mbtiles|index\.sqlite)|web/(?:atlas|hk-scene)\.bin)"
)


def check(files, read):
    """Inspect exact Git path casing and file bytes without executing an edition."""
    files = set(files)
    errors = []
    folded = {p.casefold() for p in files}
    if len(folded) != len(files):
        errors.append("Case collision on Windows")
    targets = files | {str(d) for p in files for d in PurePosixPath(p).parents}
    required = {
        "README.md", "README.en.md", "CONTRIBUTING.md", "LICENSE",
        "hong-kong/README.md", "hong-kong/README.en.md", "hong-kong/docs/SOURCES.md",
        "hong-kong/v6/GET-ASSETS.cmd", "hong-kong/v6/START.bat", "hong-kong/v6/VERIFY.bat",
        "hong-kong/v9/Build-V9.ps1", "hong-kong/v9/TIDE-V9.bat", "hong-kong/v9/VERIFY-V9.bat",
        f"{CITY}/scripts/environment.cmd", f"{CITY}/experiments/README.md", f"{CITY}/reports/README.md",
    }
    for path in sorted(required - files):
        errors.append(f"Missing {path}")
    for name in sorted(files):
        if name.startswith("hong-kong/") and name.split("/")[1] not in {
            "v6", "v9", "docs", "README.md", "README.en.md", ".gitignore", ".gitattributes",
        }:
            errors.append(f"Check the edition for {name}")
        if name.startswith("hong-kong/") and any(
            part in {".work", ".run", "records", "test-records", "evidence", "TIDE-HK-v9"}
            for part in name.split("/")
        ):
            errors.append(f"Local Hong Kong output tracked at {name}")

    links = 0
    for name in sorted(files):
        if not name.endswith(".md"):
            continue
        content = re.sub(r"~~~[\s\S]*?~~~|```[\s\S]*?```", "", read(name).decode("utf-8-sig"))
        for match in LINK.finditer(content):
            url = urlsplit(match[1] or match[2])
            if url.scheme or url.netloc or not url.path:
                continue
            path = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path)))
            if path not in targets:
                errors.append(f"{name} -> {path}")
            links += 1

    launchers = [f"{name}.bat" for name in ("START", "START-EN", "START-RTX", "PHONE", "VERIFY")]
    launchers += [f"experiments/{name}.bat" for name in REPLAYS] + ["scripts/INSTALL.bat"]
    for launcher in launchers:
        path = f"{CITY}/{launcher}"
        if path not in files:
            errors.append(f"Missing {path}")
            continue
        code = read(path).decode("utf-8-sig")
        call = re.search(r'(?im)^call "%~dp0([^"]+)"', code)
        env = posixpath.normpath(posixpath.join(posixpath.dirname(path), call[1].replace("\\", "/"))) if call else ""
        if env != f"{CITY}/scripts/environment.cmd":
            errors.append(f"{path} does not call the shared environment")
        for script in re.findall(r"(?:scripts|experiments)\\[\w-]+\.py\b", code):
            if f"{CITY}/" + script.replace("\\", "/") not in files:
                errors.append(f"{path} -> {script}")
        if "/" in launcher and f"{CITY}/{posixpath.basename(path)}".casefold() in folded:
            errors.append(f"Duplicate launcher for {path}")

    verified = deferred = 0
    for edition, count in (("v6", 1066), ("v9", 135)):
        root = f"hong-kong/{edition}/"
        manifest = root + "SHA256SUMS.txt"
        if manifest not in files:
            errors.append(f"Missing {manifest}")
            continue
        seen = set()
        for line in read(manifest).decode("utf-8-sig").splitlines():
            digest, _, member = line.partition("  ")
            path = root + member
            if not re.fullmatch("[0-9a-f]{64}", digest) or not member or member in seen:
                errors.append(f"Invalid or duplicate entry in {manifest} for {member}")
                continue
            seen.add(member)
            if edition == "v6" and path not in files and RESTORED.fullmatch(member):
                deferred += 1
            elif path not in files or sha256(read(path)).hexdigest() != digest:
                errors.append(f"Missing or changed release file {path}")
            else:
                verified += 1
        if len(seen) != count:
            errors.append(f"{manifest} expected {count} entries, found {len(seen)}")
    if errors:
        raise ValueError("\n".join(errors))
    return (f"{len(files)} tracked files, {links} local links, {len(launchers)} launchers, "
            f"{verified} matching checksums, {deferred} V6 assets deferred to GET-ASSETS.cmd")


def main():
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    files = tracked.decode("utf-8").rstrip("\0").split("\0")
    for name in files:
        path = ROOT / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Expected a regular file at {name}")
    print(check(files, lambda name: (ROOT / name).read_bytes()))


if __name__ == "__main__":
    main()
