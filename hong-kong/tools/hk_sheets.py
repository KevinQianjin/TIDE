"""Download published Hong Kong iB5000 FGDB sheets, reusing verified local sources."""

from pathlib import Path
import re
import sys
import zipfile
import time
import json
import urllib.request
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data" / "raw"
OLD = ROOT.parent / "data" / "raw"
INDEX = "https://portal.csdi.gov.hk/server/rest/services/common/landsd_rcd_1637224243141_96556/MapServer/0/query?where=1%3D1&outFields=*&outSR=2326&returnGeometry=true&f=json"


def download(item):
    name = item["SHEETNO"]
    link = item["FGDB"]
    assert (
        re.fullmatch(r"\d{1,2}-[NS][EW]-[A-D]", name)
        and link
        == "https://open.hkmapservice.gov.hk/OpenData/directDownload?productName=iB5000&sheetName=T"
        + name
        + "&productFormat=FGDB"
    )
    for path in (D / "b5" / (name + ".zip"), OLD / (name + ".zip")):
        if path.exists():
            return check(path, item)
    tmp = ROOT / ".work" / (name + ".pending")
    for attempt in range(5):
        try:
            req = urllib.request.Request(link, headers={"User-Agent": "TIDE 2D research GIS import"})
            with urllib.request.urlopen(req, timeout=95) as response, tmp.open("wb") as file:
                if response.status != 200:
                    raise IOError("HTTP " + str(response.status))
                while chunk := response.read(1024 * 512):
                    if file.tell() > 125_000_000:
                        raise ValueError("Bad size")
                    file.write(chunk)
            result = check(tmp, item)
            out = D / "b5" / (name + ".zip")
            if not out.exists():
                tmp.replace(out)
            return result
        except (OSError, zipfile.BadZipFile, ValueError) as e:
            print("Retry", name, repr(e)[:120], flush=True)
            if getattr(e, "code", 0) in (403, 404):
                break
            time.sleep(2 + 2**attempt)
    raise ValueError("Failed " + name)


def check(path, item):
    with zipfile.ZipFile(path) as z:
        if not any(".gdb/" in s for s in z.namelist()) or z.testzip() is not None:
            raise ValueError("Invalid FGDB")
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    return dict(
        name=item["SHEETNO"],
        bytes=path.stat().st_size,
        url=item["FGDB"],
        sha256=digest,
        revision=item["REVISIONDATE"],
    )


def main():
    (D / "b5").mkdir(exist_ok=True)
    (ROOT / ".work").mkdir(exist_ok=True)
    if not (D / "b5.json").exists():
        (D / "b5.json").write_bytes(urllib.request.urlopen(INDEX, timeout=60).read())
    items = [row["attributes"] for row in json.loads((D / "b5.json").read_bytes())["features"]]
    results = []
    missing = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {pool.submit(download, item): item["SHEETNO"] for item in items}
        for job in as_completed(jobs):
            try:
                results.append(job.result())
            except Exception as exc:
                missing.append(jobs[job])
                print(jobs[job], repr(exc)[:120], flush=True)
            if len(results) % 8 == 0:
                print(
                    len(results),
                    len(items),
                    sum(q["bytes"] for q in results) // 1000000,
                    "MB",
                    flush=True,
                )
    print("Final", len(results), len(items), sum(q["bytes"] for q in results), missing, flush=True)
    (D / "sheets.json").write_text(
        json.dumps(sorted(results, key=lambda q: q["name"]), indent=1), encoding="utf8"
    )
    if missing:
        sys.exit(1)


if __name__ == "__main__":
    main()
