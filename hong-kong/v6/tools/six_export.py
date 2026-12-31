"""Run our own downloaded synthetic archive in a clean, offline work tree.

Verify each executable/data member against the local installation *before*
using the new interpreter. No general third-party bundle launcher.
"""

import argparse
import sys
import tempfile
import json
import subprocess
import zipfile
from pathlib import Path
from common import ROOT
from blind_export import dependencies, RECORDS
from receipts import require, digest
from chamber import fingerprint

sys.path.insert(0, str(ROOT / "tools"))
from six_openings import checks  # noqa: E402


def check(name):
    require(name.replace("-", "").isalnum())
    src = ROOT / ".work" / ("v6-blind-" + name)
    saved = src.with_name(src.name + "-private.json")
    note = json.loads(saved.read_bytes())
    audit = src.with_suffix(".zip")
    with tempfile.TemporaryDirectory(dir=ROOT / ".work", prefix="receipt-") as folder:
        cwd = Path(folder).resolve()
        with zipfile.ZipFile(audit) as z:
            files = z.namelist()
            require(len(files) == len(set(files)) and z.testzip() is None)
            meta = json.loads(z.read("PublicNetwork.json"))
            require(meta["observer"] == fingerprint(selection="six"))
            allowed = set(dependencies(meta["mode"], meta["hardware"] == "sparse"))
            require(
                set(files)
                == allowed
                | set(RECORDS)
                | {"Verify.bat", "READ-ME.txt", "Challenge.pdf", "Forecast.json"}
            )
            z_opened = z.read("Observations.jsonl").splitlines()
            for k in files:
                name_in_archive = Path(k)
                require(k == name_in_archive.as_posix() and ".." not in name_in_archive.parts)
                target = (cwd / k).resolve()
                require(target.is_relative_to(cwd))
                raw = z.read(k)
                if k in allowed:
                    require(raw == (ROOT / k).read_bytes(), "Untrusted export member " + k)
                if k == "Challenge.pdf":
                    require(raw.startswith(b"%PDF") and raw.rstrip().endswith(b"%%EOF"))
                target.parent.mkdir(exist_ok=True, parents=True)
                target.write_bytes(raw)
        args = [
            str(cwd / "runtime/python/python.exe"),
            "-I",
            "-B",
            "-X",
            "utf8",
            "-m",
            "blind_verify",
            ".",
            "--receipt",
            str(saved),
        ]
        p = subprocess.run(
            args, cwd=cwd, stdout=subprocess.PIPE, encoding="utf8", timeout=260, check=True
        )
        require("PASS | Exact signed lock retained" in p.stdout and "PASS | Commitments" in p.stdout)
        require(note["hash"] in p.stdout)
        cross = checks(cwd, saved)
        require(cross["unchanged"] and len(cross["rejected"]) >= 33 and cross["mode"] == meta["mode"])
        sites = [json.loads(line)["request"]["site"] for line in z_opened]
        channel = next((site for site in sites if site in (-6, -7)), None)
        labels = set(cross["rejected"])
        require(len(labels) == len(cross["rejected"]) and len(labels) >= 42)
        if channel is not None:
            require({"hydraulic-channel", "hydraulic-epoch"} <= labels and len(labels) >= 44)
        print(
            meta["mode"],
            channel,
            "receipt replayed,",
            len(files),
            "members,",
            len(labels),
            "changed copies rejected",
            flush=True,
        )
        return dict(
            mode=meta["mode"],
            case=name,
            channel=channel,
            sources={
                f: digest((ROOT / f).read_bytes())
                for f in ("tools/six_openings.py", "tools/six_export.py")
            },
            observer=meta["observer"],
            files=len(files),
            sealed=note["hash"],
            archive=digest(audit.read_bytes()),
            receipt=digest(saved.read_bytes()),
            replayed=True,
            negativeTests=cross["rejected"],
        )


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("trials", nargs="+")
    args.add_argument("--write", action="store_true")
    args.add_argument(
        "--standard",
        action="store_true",
        help="Store the ordinary survey-only control bundles separately",
    )
    opt = args.parse_args()
    trials = [check(name) for name in opt.trials]
    if opt.write:
        require({r["mode"] for r in trials} == {"supply", "drain"})
        if opt.standard:
            require(len(trials) == 2 and all(t["channel"] is None for t in trials))
            name = "exports-standard.json"
        else:
            require(
                {(t["mode"], t["channel"]) for t in trials}
                == {(m, c) for m in ("supply", "drain") for c in (-6, -7)}
            )
            name = "exports.json"
        (ROOT / "reports/autonomy" / name).write_text(
            json.dumps(trials, indent=2) + "\n", encoding="utf8"
        )
