"""Unaltered service.trial fixtures, decision, dispatch and scoring.

Instantiate both sides of the original comparison with a matching instrument
model. Do not overwrite any of the pre-existing reports or scorekeepers.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import io
import json
from pathlib import Path
import sys
import time
from types import FunctionType

sys.path.insert(0, str(Path(__file__).resolve().parent))
import service
from harbour.flood.metered import PulsedJob, LimitedJob
from harbour.flood.economy import Acquisition, Limited


def bind(original, namespace):
    return FunctionType(original.__code__, namespace, original.__name__, original.__defaults__, original.__closure__)


def rig(job, observer):
    # The original functions look up hardware and policy classes at module
    # scope. Bind the two dependencies locally without mutating the module.
    namespace = dict(vars(service), DrainJob=job, DrainObserver=observer)
    namespace["random_visits"] = bind(service.random_visits, namespace)
    return bind(service.trial, namespace)


TRIAL = {"pulsed": rig(PulsedJob, Acquisition), "limited": rig(LimitedJob, Limited)}


def run(key):
    version, group, i = key
    row = TRIAL[version]((group, i))
    assert row["visits"] == 1 + len(row["scans"].split()) <= 15
    assert abs(row["cost"] - (3.6 + 3.4 * (row["visits"] - 1))) < 1.e-6
    assert row["balance"] < .001
    assert not row["abstain"] or (not row["exact"] and row["option"] == "wait")
    return row


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workers", type=int, choices=range(1,13), default=6)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    t = time.perf_counter()
    out = dict(seed=service.SEED, synthetic=True)
    data = []
    with (service.ROOT/"reports/service.csv").open(encoding="utf8", newline="") as f:
        reference = [r for r in csv.DictReader(f) if r["task"]=="light"]
    with ProcessPoolExecutor(args.workers) as pool:
        for version in TRIAL:
            rows = []
            for row in pool.map(run, ((version, "light", i) for i in range(service.SETS["light"])), chunksize=2):
                old = reference[len(rows)]
                assert all(str(row[k]) == old[k] for k in ("id","sites","loss","cells","origins"))
                rows.append(row)
                if len(rows) % 32 == 0:
                    print(version, len(rows), round(time.perf_counter()-t, 1), flush=True)
            out[version] = service.summary(rows)
            data.extend(dict(policy=version, **r) for r in rows)
            print(version, out[version]["exact"], out[version]["meanVisits"], flush=True)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(data[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    for ext, body in (("csv", buf.getvalue()), ("json", json.dumps(out, indent=2)+"\n")):
        path = service.ROOT/"reports"/f"economy-service.{ext}"
        if args.write:
            path.write_bytes(body.encode())
        assert path.read_bytes() == body.encode()


if __name__ == "__main__":
    main()
