"""Check development package file hashes, not frozen release or field accuracy."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    seen = set()
    for line in (ROOT / "DEVELOPMENT-SHA256SUMS.txt").read_text(encoding="utf8").splitlines():
        expected, name = line.split("  ", 1)
        path = ROOT / name
        if (name in seen or not path.is_file() or path.is_symlink()
                or not path.resolve().is_relative_to(ROOT) or path.relative_to(ROOT).as_posix() != name
                or ".." in Path(name).parts):
            raise ValueError("Invalid development entry: " + name)
        seen.add(name)
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise ValueError("Changed development file: " + name)
    if not seen:
        raise ValueError("Empty development manifest")
    print(f"Verified {len(seen)} development files. This is not release or physics certification.")


if __name__ == "__main__":
    main()
