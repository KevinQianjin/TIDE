"""V7 adapter to the frozen numeric v6 judge.

The loop below differs only in observer construction. verify_source
checks the complete loop against the retained v6 study. The new observer
never gets an item, label, seed, response percentage or scenario setting.
"""
import inspect
import sys
from pathlib import Path
from collections import Counter
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"app"), str(ROOT/"tools")]
from receipts import canonical, digest, require
from seven_release import Controller as Search
from six_field import ACTIVE
from model_field import FIELD, MAX_FIELD
from six_probe import program
from city_meter import COST_STATION
from route_value import VISIT
from selection import MOBILE_LIMIT
from blind_limits import explain
from blind_engine import ask, check_packet, LIMIT, reading_count, prediction
from blind_judge import score
import six_bench as prior


def make(mode, arm):
    if arm == "v7":
        return Search(mode)
    return prior.make(mode, arm)


class Pair(prior.Match):
    factory = staticmethod(make)

    def fit(self, arm):
        worker = self.factory(self.mode, arm)
        row = worker.report()
        visits, ordinal = Counter(), Counter()
        events = []
        remote = []
        chronology = []
        mobile = []
        clocks = []
        readings = channels = 0
        ranked = []
        shape = []
        profile = "six" if arm != "v5" else True
        while worker.pending:
            req = ask(row)
            i = req["site"]
            require(len(chronology) < LIMIT and visits[i] < 3)
            raw = self.receive(req, ordinal[i])
            ordinal[i] += 1
            check_packet(self.mode, "adaptive", req, raw, selection=profile)
            events.append(dict(request=req, values=raw))
            if not raw:
                row = worker.accept(raw)
                break
            if i < 0:
                nr = (
                    (len(self.dev.plant.pairs) if self.dev.online is None else len(self.dev.online))
                    if i == -1
                    else len(req["ask"])
                )
                channels += nr
                remote.append([i, nr, reading_count(self.mode, i, raw)])
                shape.append(len(raw))
                if i in (FIELD, ACTIVE):
                    require(np.all(self.online[req["ask"]]) and nr <= MAX_FIELD)
            else:
                visits[i] += 1
                clocks.append(program(req))
                if not self.online[i]:
                    mobile.append(i)
            chronology.append(i)
            readings += reading_count(self.mode, i, raw)
            row = worker.accept(raw)
            if i >= 0 and not self.online[i] and i in row["points"]:
                ranked.append((len(mobile), i))
        require(
            len(chronology) == row["steps"]
            and sum(visits.values()) == row["visits"]
            and channels == row["channels"]
        )
        require(
            abs(row["cost"] - round(channels * COST_STATION + sum(visits.values()) * VISIT, 2))
            < 1.0e-6
        )
        require(len(mobile) <= MOBILE_LIMIT and row["selection"].get("extraTime", 0) == 0)
        require(
            row["seconds"]
            == sum(360 if i in (FIELD, ACTIVE) else 10 if i < 0 else 12 for i in chronology)
        )
        pred = prediction(row, len(chronology), readings, {})
        # The decision and the transcript are fixed before the first label comparison.
        why = explain(self.mode, "adaptive", row, events)
        sealed = digest(canonical(dict(decision=pred, limitations=why)))
        true = self.item["world"]
        outcome = score(self.mode, pred, true)
        detected = sorted(x["i"] for x in pred["sites"])
        require(all(visits[i] > 0 for i in detected))
        if self.item["pct"] < 100:
            require(
                not outcome["exact"]
                and row["status"] in ("partial", "uncertain")
                and pred["confidence"] is None
            )
        if not self.item["pct"]:
            require(not detected and not chronology)
        truth = {v[0] for v in true["sites"]}
        found = sorted(set(detected) & truth)
        hidden = [i for i in found if not self.online[i]]
        fixed = [(k, i) for k, i in ranked if i in hidden]
        require(set(hidden) == {i for _, i in fixed})
        ss = row["selection"]
        direct = []
        for i in detected:
            if i in worker.mobile:
                cell = worker.mobile[i]
                require(cell.verdict == "confirmed")
                z = cell.record["z"]
            elif arm != "v5":
                z = round(float(worker.base.contrasts[i][0]), 6)
            else:
                z = None
            direct.append([i, z])
        if arm != "v5":
            require(all(x["p"] >= 0.999 for x in pred["sites"]))
            require(all(z >= 4.75 for _, z in direct))
        return dict(
            status=row["status"],
            exact=outcome["exact"],
            matched=outcome["matched"],
            hits=len(found),
            false=outcome["false"],
            detected=detected,
            mae=outcome["severityMAE"],
            metres=outcome["distanceMAE"],
            visits=sum(visits.values()),
            mobile=len(mobile),
            recovered=len(hidden),
            foundAt=fixed,
            maxVisits=max(visits.values(), default=0),
            steps=len(chronology),
            plan=chronology,
            clocks=clocks,
            channels=channels,
            remote=remote,
            cost=row["cost"],
            seconds=row["seconds"],
            readings=readings,
            confidence=pred["confidence"],
            omitted=pred["omitted"],
            unknown=pred["unknown"],
            reasons=why,
            policy=ss.get("acquisition", "paired"),
            timed=ss.get("timed", 0),
            lock=sealed,
            decision=pred,
            signal=direct,
            shape=shape,
            mobilePlan=mobile,
        )


def verify_source():
    old = inspect.getsource(prior.Match.fit)
    now = inspect.getsource(Pair.fit)
    require(old.replace("worker = make(", "worker = self.factory(") == now,
            "The frozen v6 trial loop changed")
    return digest(old)
