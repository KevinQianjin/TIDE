"""Compare the new run with frozen tables. Do not silently accept numerical drift."""
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def check():
    good = True
    for name in ("district.json", "district.csv"):
        published = (ROOT / "reports" / name).read_bytes()
        fresh = (ROOT / ".work" / "replication" / name).read_bytes()
        print(name, hashlib.sha256(fresh).hexdigest())
        if fresh != published:
            print(f"DIFFERENT {name}. See .work/replication and reports. Platform rounding can affect exact comparisons.")
            good = False
    if good:
        print("PASS  Both district files match byte for byte. 兩個檔案逐位元組一致。")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(check())