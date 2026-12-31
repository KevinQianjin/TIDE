"""Paid checks on previously confirmed work orders, *after* a fresh blind run.

The blind ranker has already exited. This verifier takes only a public reach
number and 1-3 independent, numeric field packets. It cannot query the plant,
see the work method, or mark the rest of Hong Kong clear.
"""

import json
import sys
import subprocess
import numpy as np
from common import ROOT
from city_map import arrays, east
from city_meter import COST_STATION
from adaptive_meter import graph
from route_value import Fleet, VISIT
from sparse_observer import Confirmation, FIELD_LIMIT
from hydraulic_rank import WIDTH


def verify(mode, i, samples):
    if type(i) is not int or not 0 <= i < len(arrays(mode)["a"]) or not 1 <= len(samples) <= 3:
        raise ValueError("Invalid return visit")
    cell = Confirmation(mode, i)
    for raw in samples:
        if len(raw) != 10 or any(type(v) is not int or abs(v) > 1e14 for v in raw):
            raise ValueError("Invalid field values")
        r = np.array(raw, dtype=float)
        record = cell.update(r[:3] * 1e-6, r[3:7] * 0.1, r[7:] * 0.1)
    return record


def evaluate(mode, i, samples):
    packet = json.dumps([mode, i, samples], allow_nan=False).encode("ascii")
    import os

    result = subprocess.run(
        [sys.executable, "-I", "-B", "-X", "utf8", "-m", "work_review"],
        input=packet,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
        cwd=ROOT,
        timeout=20,
        env={
            k: os.environ[k]
            for k in (
                "SYSTEMROOT",
                "WINDIR",
                "TEMP",
                "TMP",
                "PATH",
                "OPENBLAS_NUM_THREADS",
                "OMP_NUM_THREADS",
            )
            if k in os.environ
        },
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return json.loads(result.stdout)


class ReturnVisits:
    def __init__(self, job, work):
        self.job = job
        self.mode = job.driver.mode
        self.work = sorted(set(work))
        self.report = job.report
        self.blind = True
        self.readings = {}

    def close(self):
        self.job.close()

    def step(self):
        if not self.report.get("pending"):
            return self.report
        if self.blind:
            self.report = self.job.step()
            if self.report["pending"]:
                return self.report
            self.blind = False
            r = self.report
            f = r["fleet"]
            self.fleet = Fleet(arrays(self.mode + "_survey")["mid"])
            # At this boundary no assignments remain. Resume at the five
            # last reported positions without refunding travel or visit cost.
            self.fleet.at = east(np.array([u["point"] for u in f["units"]]))
            self.fleet.raw = np.array([u["km"] for u in f["units"]]) * 1000 / 1.28
            self.fleet.count = np.array([u["visits"] for u in f["units"]])
            self.fleet.elapsed = f["elapsed"]
            self.fleet.rounds = f["replans"]
            self.rows = {e["i"]: e for e in r["evidence"]}
            self.remaining = [i for i in self.work if i not in self.rows]
            self.base = r["visits"]
            r["blindStatus"] = r["status"]
        else:
            r = self.report
            pending = r["pending"]
            i = pending["site"]
            burst = self.job.driver.read(i)
            if len(burst) != 10 + WIDTH - 1:
                raise ValueError("Instrument width changed")
            samples = self.readings.get(i, []) + [burst[:10].tolist()]
            record = evaluate(self.mode, i, samples)
            self.readings[i] = samples
            self.rows[i] = record
            self.fleet.complete(pending)
            if record["verdict"] != "ambiguous" or len(samples) == 3:
                self.remaining.remove(i)
            r["history"].append(
                dict(
                    pending,
                    reading=(burst[:3] * 1e-6).round(5).tolist(),
                    probability=record["p"],
                    verdict=record["verdict"],
                )
            )
            r["steps"] += 1
            r["visits"] += 1
            r["channels"] += 3
            r["seconds"] += 12
            r["cost"] = round(r["cost"] + 3 * COST_STATION + VISIT, 2)
            r["evidence"] = sorted(self.rows.values(), key=lambda a: (not a["positive"], -a["p"], a["i"]))
            r["points"] = sorted(i for i, x in self.rows.items() if x["positive"])
            r["evaluated"] = len(self.rows)
            r["localConfidence"] = (
                float(np.prod([x["p"] for x in self.rows.values() if x["positive"]]))
                if r["points"]
                else 0.0
            )
            r["ambiguous"] = sum(x["verdict"] == "ambiguous" for x in self.rows.values())
            r["checked"] = len(self.rows) - r["ambiguous"]
            r["unvisited"] = r["links"] - len(self.rows)
            r["unknown"] = r["links"] - r["checked"]
            layout = graph(self.mode)
            visible = np.r_[self.job.driver.ids, list(self.rows)].astype(int)
            r["scope"]["activeZones"] = len(np.unique(layout["zone"][visible]))
            r["scope"]["activeGroups"] = len(np.unique(layout["group"][visible]))
            r["unseenZones"] = r["scope"]["zones"] - r["scope"]["activeZones"]
        r["workReview"] = dict(
            total=len(self.work),
            extraVisits=r["visits"] - self.base,
            **{
                name: sum(self.rows.get(i, {}).get("verdict") == name for i in self.work)
                for name in ("positive", "negative", "ambiguous")
            },
            unmeasured=sum(i not in self.rows for i in self.work),
        )
        if self.remaining and r["steps"] < FIELD_LIMIT:
            r["status"] = "inspecting"
            r["pending"] = self.fleet.schedule([(i, "postcheck", 0.0, 0.0, 1.0) for i in self.remaining])
        else:
            r["status"] = "partial" if r["points"] else "uncertain"
            r["pending"] = None
        r["visitBudget"] = min(FIELD_LIMIT - 1, max(r["visitBudget"], r["visits"] + len(self.remaining)))
        r["fleet"] = self.fleet.report()
        return r


if __name__ == "__main__":
    print(json.dumps(verify(*json.loads(sys.stdin.buffer.read(8193))), allow_nan=False))
