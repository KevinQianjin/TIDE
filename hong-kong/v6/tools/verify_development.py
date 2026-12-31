"""Check development package file hashes, not frozen release or field accuracy."""
import hashlib
import os
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "DEVELOPMENT-SHA256SUMS.txt"
RUNTIME_OUTPUTS = {".run", ".work", "records", "test-records"}


def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def packaged_files(root):
    actual = set()

    def failed(error):
        raise error

    for folder, directories, files in os.walk(root, followlinks=False, onerror=failed):
        folder = Path(folder)
        for name in directories[:]:
            path = folder / name
            if linked(path):
                raise ValueError("Unexpected development directory link: " + str(path.relative_to(root)))
            if folder == root and name in RUNTIME_OUTPUTS:
                directories.remove(name)
        for name in files:
            path = folder / name
            if linked(path):
                raise ValueError("Unexpected development file link: " + str(path.relative_to(root)))
            relative = path.relative_to(root).as_posix()
            if relative != MANIFEST:
                actual.add(relative)
    return actual


def verify(root):
    root = Path(root).resolve()
    seen, folded = set(), set()
    for line in (root / MANIFEST).read_text(encoding="utf8").splitlines():
        expected, name = line.split("  ", 1)
        path = root / name
        if (not re.fullmatch(r"[0-9a-f]{64}", expected) or name.casefold() in folded
                or not path.is_file() or linked(path) or "\\" in name or ":" in name
                or not path.resolve().is_relative_to(root) or path.relative_to(root).as_posix() != name
                or ".." in Path(name).parts or name == MANIFEST
                or Path(name).parts[0] in RUNTIME_OUTPUTS):
            raise ValueError("Invalid development entry: " + name)
        seen.add(name)
        folded.add(name.casefold())
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise ValueError("Changed development file: " + name)
    if not seen:
        raise ValueError("Empty development manifest")
    actual = packaged_files(root)
    if actual != seen:
        raise ValueError("Development file set differs: unexpected=" + repr(sorted(actual - seen))
                         + "; missing=" + repr(sorted(seen - actual)))
    return len(seen)


def main():
    count = verify(ROOT)
    print(f"Verified {count} development files and manifest completeness. This is not release or physics certification.")


if __name__ == "__main__":
    main()
