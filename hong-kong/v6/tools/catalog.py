"""Index retained local sources. Rebuild on the GIS workstation, without network access."""

from pathlib import Path
from datetime import datetime, timezone
import json
import hashlib
import csv
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from hk_sheets import INDEX  # noqa: E402

DATA = ROOT / "data"
RAW = DATA / "raw"
V2 = ROOT.parent / "data"


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def catalog():
    rows = []

    def add(key, file, source, dt="", sha=None):
        signature = digest(file)
        if sha and signature != sha:
            raise ValueError(f"Source changed: {file.name}")
        rows.append([key, dt, file.stat().st_size, signature, source])

    with (V2 / "sources.csv").open(encoding="utf8", newline="") as f:
        prior = csv.reader(f)
        headers = next(prior)
        for name, date, size, sha, url in prior:
            if "iB5000" in url or name == "ylwater.pdf":
                continue
            if name.startswith("catalog/") and name != "catalog/hkoMap.json":
                continue
            p = RAW / name
            if not p.exists():
                p = V2 / "raw" / name
            if p.stat().st_size != int(size):
                raise ValueError(name)
            add(name, p, url, date, sha)
    base = json.loads((RAW / "sheets.json").read_bytes())
    assert len(base) == 193
    for sheet in base:
        name = sheet["name"] + ".zip"
        p = RAW / "b5" / name
        if not p.exists():
            p = V2 / "raw" / name
        rev = datetime.fromtimestamp(sheet["revision"] / 1000, timezone.utc).date().isoformat()
        add("b5/" + name, p, sheet["url"], rev, sheet["sha256"])
    add("b5.json", RAW / "b5.json", INDEX)
    add("sheets.json", RAW / "sheets.json", "Derived, FGDB digests and sheet revisions from b5.json")
    add(
        "waterworks-2025.geojson",
        RAW / "waterworks-2025.geojson",
        "https://www.wsd.gov.hk/datagovhk/en-data/list_of_waterworks_installations_2025.geojson",
        "2025-12",
    )
    add(
        "TungShingLei-trace.json",
        RAW / "TungShingLei-trace.json",
        "Derived, interpreted Figure 3 in TungShingLei.pdf (14 links)",
        "2024-06",
    )
    assert len({row[0] for row in rows}) == len(rows)
    assert sum("productName=iB5000" in row[-1] for row in rows) == 193
    with (DATA / "sources.csv").open("w", newline="", encoding="utf8") as f:
        wr = csv.writer(f)
        wr.writerow(headers)
        wr.writerows(sorted(rows))
    (DATA / "sources.json").write_text(
        json.dumps({row[0]: row[-1] for row in sorted(rows)}, indent=2), encoding="utf8"
    )
    print(len(rows), "source records", sum(row[2] for row in rows), "bytes")


if __name__ == "__main__":
    catalog()
