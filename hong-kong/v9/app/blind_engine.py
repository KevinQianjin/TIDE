"""The only bridge into the AppContainer. No scenario object or judge key."""

from collections import Counter
import numpy as np
from chamber import Session
from city_map import arrays
from receipts import require, canonical, digest
from hydraulic_rank import decode, WIDTH
from station_feed import MASKED, sizes, split

PUBLIC_FIELDS = (
    "status",
    "steps",
    "visits",
    "sweeps",
    "meters",
    "channels",
    "links",
    "budget",
    "evidence",
    "points",
    "confidence",
    "omitted",
    "checks",
    "cost",
    "seconds",
    "unknown",
    "available",
    "unseenZones",
    "pendingP",
    "ambiguous",
    "evaluated",
    "scope",
    "stability",
    "pending",
    "gates",
    "reverse",
    "last",
    "priority",
    "fleet",
    "protected",
    "rankUpdates",
    "method",
    "localConfidence",
    "selection",
)
LIMIT = 204


def public(report):
    return {k: report[k] for k in PUBLIC_FIELDS if k in report}


def ask(report):
    p = report.get("pending")
    if not p:
        return None
    return {"site": p["site"], "ask": report.get("ask", [])}


def reading_count(mode, site, raw):
    if site in (-6, -7) and raw:
        # Three independent gauges and the distinct pressure/flow epochs.
        # IDs, lag, grade and repeated buffered samples are not readings.
        return 9 * (len(raw) // WIDTH) - 2 * sum(raw[1::WIDTH])
    if site == -1 and raw and raw[0] == MASKED:
        return len(raw) - sizes(mode, len(arrays(mode + "_survey")["pairs"]), raw)[1]
    return len(raw)


def check_packet(mode, profile, request, values, *, selection=False):
    require(type(values) is list and all(type(q) is int for q in values), "Integer array only")
    i = request["site"]
    target = request["ask"]
    d = arrays(mode + "_survey")
    n = len(d["scale"])
    k = len(d["pairs"])
    drain = mode == "drain"
    if i in (-6, -7):
        require(i == -6 or selection in ("six", "seven"), "Unsupported actuator")
        require(selection and profile == "adaptive", "Unrequested hydraulic sweep")
        from model_field import check_targets, unpack_field

        check_targets(mode, target)
        if values:
            unpack_field(mode, target, values)
        return
    if i >= 0 and profile in ("adaptive", "monitor") and selection in ("six", "seven"):
        from six_probe import program

        # The production clock is either classic or three readings ending
        # at 10 s. No study-only extension is accepted over this boundary.
        require(program(request) in (0, 4), "Unapproved timing")
        require(0 <= i < n, "Invalid station")
        target = []
    if not values:
        return
    if profile == "sparse":
        if i == -4:
            installed = round(n * 0.1)
            require(
                len(values) == WIDTH * (installed - round(installed * 0.2)),
                "Unexpected sensor population",
            )
            decode(values, mode)
        else:
            require(0 <= i < n and not target and len(values) == WIDTH + 9, "Unexpected visit")
            require(max(map(abs, values)) <= 100_000_000_000_000)
            decode([i] + values[10:], mode)
        return
    if i >= 0:
        require(
            i < n and not target and len(values) == (10 if drain else 7), "Unexpected visit width"
        )
        require(max(map(abs, values[:3])) <= 10000 and all(0 <= u <= 300000 for u in values[3:7]))
        require(all(0 <= u <= 2200 for u in values[7:]))
    else:
        require(i in (-1, -2, -3) or (i == -5 and profile == "monitor"))
        if i == -1 and values[0] == MASKED:
            require(profile == "adaptive" and not target)
            split(mode, k, values)
            return
        if i in (-1, -5):
            expected = 3 * (k + (n if drain else 1))
            require(not target)
        else:
            ids = target if i == -2 else [row[0] for row in target]
            require(
                len(set(ids)) == len(ids) and 0 < len(ids) <= k and min(ids) >= 0 and max(ids) < k
            )
            expected = 3 * len(ids)
        require(len(values) == expected and max(map(abs, values)) <= 10000, "Unexpected meter data")


def evidence(report, i):
    for r in report["evidence"]:
        if r.get("i") == i:
            return r
    return {}


def prediction(report, steps, readings, proof):
    entries = []
    for i in report["points"]:
        e = evidence(report, i)
        if not e.get("visits") or not e.get("point") or not e.get("positive"):
            continue
        entries.append(
            dict(
                i=i,
                level=e["mu"],
                p=e["p"],
                point=e["point"],
                lo=e.get("lo"),
                hi=e.get("hi"),
                visits=e["visits"],
            )
        )
    if report["status"] in ("located", "clear"):
        require(len(entries) == len(report["points"]), "Missing direct evidence")
    return dict(
        status=report["status"],
        sites=entries,
        actions=steps,
        readings=readings,
        visits=report["visits"],
        batches=report["sweeps"],
        cost=report["cost"],
        seconds=report["seconds"],
        confidence=report["confidence"],
        omitted=report["omitted"],
        stability=report.get("stability"),
        available=report.get("available"),
        meters=report.get("meters"),
        unknown=report.get("unknown"),
        isolation=proof,
        **({"selection": report["selection"]} if "selection" in report else {}),
    )


class Broker:
    def __init__(self, mode, profile, *, legacy=False, selection=False):
        require(profile in ("adaptive", "sparse", "monitor") and mode in ("drain", "supply"))
        self.mode = mode
        self.profile = profile
        self.selection = selection
        self.worker = Session(mode, profile, legacy=legacy, selection=selection)
        self.report = public(self.worker.report)
        self.request = ask(self.worker.report)
        self.visits = Counter()
        self.actions = 0
        self.readings = 0
        self.locked = None

    def close(self):
        self.worker.close()

    def submit(self, raw):
        req = self.request
        require(req and not self.locked and self.actions < LIMIT, "Observer closed")
        check_packet(self.mode, self.profile, req, raw, selection=self.selection)
        i = req["site"]
        count = reading_count(self.mode, i, raw)
        prev = self.report
        pending = prev["pending"]
        before = evidence(prev, i)
        if raw:
            if i >= 0:
                require(self.visits[i] < 3)
                self.visits[i] += 1
            full = self.worker.step(raw)
            row = public(full)
            self.request = ask(full)
            self.actions += 1
            self.readings += count
            require(
                row["steps"] == self.actions and row["visits"] == sum(self.visits.values()),
                "Budget discrepancy",
            )
        else:
            self.worker.close(strict=True)
            row = dict(
                prev,
                status="uncertain",
                pending=None,
                omitted=None,
                confidence=None,
                interrupted=True,
                available=prev.get("available", 0),
                unknown=prev.get("unknown", prev["links"]),
                last=None,
            )
            if "selection" in row:
                row["selection"] = dict(
                    row["selection"],
                    reason="interrupted" if self.actions else "empty",
                    stage="stopped",
                )
            self.request = None
        after = evidence(row, i)
        if not self.request:
            require(
                self.worker.closed and self.worker.exit == 0 and self.worker.proof["profileRemoved"],
                "The worker must be gone before locking",
            )
            self.locked = prediction(row, self.actions, self.readings, self.worker.proof)
        self.report = row
        detail = dict(
            index=self.actions,
            valid=bool(raw),
            inputs=count,
            requestHash=digest(canonical(req)),
            site=i,
            reason=pending["purpose"],
            criteria=pending,
            before=prev.get("pendingP", before.get("p")),
            after=after.get("p"),
            deltaCost=round(row["cost"] - prev["cost"], 4),
            deltaSeconds=row["seconds"] - prev["seconds"],
            nextHash=digest(canonical(self.request)),
            result=row,
            sample=raw[:21] if i >= 0 else raw[:12] if i == -4 else raw[-9:],
        )
        if raw and i in (-1, -2, -3, -5):
            # The first few station samples in the export are exposed in
            # addition to the signal of each publicly flagged pair.
            k = 3 * len(arrays(self.mode + "_survey")["pairs"]) if i in (-1, -5) else len(raw)
            if i == -1 and raw[0] == MASKED:
                k = 3 * row["available"]
            samples = raw[len(raw) - k :]
            detail["sample"] = samples[:9]
            if i in (-1, -5):
                if self.request and self.request["site"] == -2:
                    detail["reverseCandidates"] = self.request["ask"]
                elif self.request and self.request["site"] == -5:
                    detail["monitorPending"] = True
            detail["sampleStations"] = (
                list(range(min(k // 3, 3))) if i in (-1, -5) else req["ask"][:3]
            )
            if i == -1 and raw[0] == MASKED:
                detail["sampleStations"] = raw[1:4]
                detail["observedStations"] = raw[1 : 1 + row["available"]]
        elif raw and i in (-6, -7):
            detail["sample"] = raw[:WIDTH]
            detail["hydraulicStations"] = len(req["ask"])
            detail["distinctEpochs"] = 3 * len(req["ask"]) - sum(raw[1::WIDTH])
        elif raw and i == -4:
            # Publish the set of observed IDs. Do not infer an unobserved "clear" region.
            detail["observed"] = np.asarray(raw, dtype=np.int64)[::WIDTH].tolist()
        return detail
