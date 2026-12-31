"""Counterfactuals receive only the final observation-derived posterior. No plant import."""

import numpy as np
from city_map import mode_name, arrays, east
from city_water import Grid
from city_rain import Basin
from plans import perform
from six_plan import is_six, portfolio, compare


def inferred(mode, report, tail=None):
    if report.get("pending") or report.get("env") is None:
        raise ValueError("Finish inspection first")
    d = arrays(mode_name(mode))
    level = np.zeros(len(d["a"]))
    coords = d["mid"].copy()
    env = np.asarray(report["env"], float)
    local = env.copy()
    for q in report["evidence"]:
        i = q["i"]
        if q["positive"]:
            level[i] = q[tail or "mu"]
            if q.get("point"):
                coords[i] = east(q["point"])
                if mode == "drain":
                    local[i] = q["rain"]
        elif tail == "hi" and q["p"] > 0.025:
            level[i] = q["hi"]
    if tail:
        delta = (2.5 if mode == "drain" else 2.0) * (1 if tail == "hi" else -1)
        env = (env + delta).clip(0, 220)
        local = (local + delta).clip(0, 220)
    return level, coords, env, local


def machine(mode, world):
    return (Grid if mode_name(mode) == "supply" else Basin)(world)


def options(mode, report, level, baseline):
    sites = report["points"]
    if not sites or report["status"] not in ("located", "partial"):
        return []
    count = len(sites)
    extra = min(8, (count - 1) * 1.5)
    if mode == "drain":
        a = baseline["arrays"]
        order = sorted(
            sites,
            key=lambda i: float(a[:, 3, i].max() * 10 + a[:, 2, i].sum() + 0.001 * level[i]),
            reverse=True,
        )
        pumps = order[:3]
        return [
            dict(id="jet", work=sites, delay=round(4 + extra), cost=3 * count),
            dict(id="rod", work=sites, delay=round(8 + extra), cost=6 * count),
            dict(
                id="pump",
                work=sites,
                delay=round(8 + extra),
                cost=6 * count + 7 * len(pumps),
                pumps=pumps,
                pumpDelay=3,
            ),
        ]
    heavy = [i for i in sites if level[i] > 60]
    return [
        dict(id="clamp", work=sites, delay=round(4 + extra), cost=2 * count),
        dict(id="renew", work=sites, delay=round(10 + extra), cost=7 * count),
        dict(
            id="mixed",
            work=sites,
            delay=round(6 + extra),
            cost=3 * count + 3 * len(heavy),
            heavy=heavy,
        ),
    ]


def rank(mode, metric, action):
    """Simulation utility. Costs are comparison units, not monetary quotations."""
    rest = sum(action["after"])
    if mode == "drain":
        impact = (
            0.04 * metric["volume"]
            + 0.07 * metric["waterHeld"]
            + 0.003 * metric["road"]
            + 0.7 * metric["street"]
            + 0.6 * metric["finalDepth"]
            + 0.11 * metric["local"]
            + 0.7 * metric["localPeak"]
        )
    else:
        impact = (
            1.1 * metric["volume"]
            + 3 * metric["low"]
            + 3 * max(0, 18 - metric["pressure"])
            + 1.6 * metric["loss"]
        )
    return round(float(impact + 0.95 * rest + action["cost"] + 0.17 * action["delay"]), 4)


def brief(result, action, mode):
    sites = action["work"]
    return dict(
        id=action["id"],
        delay=action["delay"],
        cost=action["cost"],
        pumps=action.get("pumps", []),
        pumpDelay=action.get("pumpDelay"),
        heavy=action.get("heavy", []),
        work=sites,
        score=rank(mode, result["metrics"], action),
        residual=[dict(i=i, level=round(float(action["after"][i]), 2)) for i in sites],
        frames=result["frames"],
        metrics=result["metrics"],
    )


WAIT = dict(id="wait", delay=0, cost=0, work=[])


class Outlook:
    def __init__(self, mode, report):
        self.mode = mode
        self.report = report
        self.world = inferred(mode, report)
        self.results = {}
        self.actions = {}
        self.choices = []
        self.recommended = None
        self.provisional = report["status"] in ("uncertain", "partial")
        self.evolution = None
        self.decision = None

    def solve(self, progress=None):
        count = 4 if self.report["status"] in ("located", "partial") and self.report["points"] else 1

        def simulate(action):
            ordinal = len(self.choices) + 1

            def tick(stage, minute=None):
                if progress:
                    progress(action["id"], ordinal, count, stage, minute)

            tick("network")
            result = engine.run(action, progress=tick if progress else None)
            tick("ready", 30)
            return result

        if progress:
            progress("wait", 1, count, "network")
        with machine(self.mode, self.world) as engine:
            level = self.world[0]
            reference = perform(WAIT, level)
            baseline = simulate(reference)
            self.add(reference, baseline)
            variants = options(self.mode, self.report, level, baseline)
            if is_six(self.report):
                variants.extend(portfolio(self.mode, self.report, level, baseline))
            count = 1 + len(variants)
            for spec in variants:
                action = perform(spec, level)
                self.add(action, simulate(action))
        if len(self.choices) > 1:
            self.recommended = min(self.choices[1:], key=lambda c: c["score"])["id"]
            if self.report.get("profile") in ("adaptive", "selective", "sparse"):
                from evolution import forecast

                if progress:
                    progress(self.recommended, count, count, "evolution", None)
                self.evolution = forecast(
                    self.mode,
                    self.report,
                    self.world,
                    self.results["wait"]["arrays"],
                    self.actions,
                    {k: v["arrays"] for k, v in self.results.items()},
                )
        if is_six(self.report):
            self.decision = compare(self)
        return self

    def add(self, action, data):
        self.results[action["id"]] = data
        self.actions[action["id"]] = action
        self.choices.append(brief(data, action, self.mode))

    def summary(self):
        return dict(
            choices=self.choices,
            recommended=self.recommended,
            provisional=self.provisional,
            engine="EPANET 2.2" if self.mode == "supply" else "TIDE · 5 m",
            sized=len(self.world[0]),
            evolution=self.evolution,
            **({"decision": self.decision} if self.decision else {}),
        )

    def replay(self, key, world, progress=None):
        if key not in self.actions or key == "wait":
            raise ValueError("No such intervention")
        spec = {k: v for k, v in self.actions[key].items() if k != "after"}
        action = perform(spec, world[0])

        def tick(stage, minute=None):
            if progress:
                progress(key, 1, 1, stage, minute)

        tick("network")
        with machine(self.mode, world) as engine:
            measured = engine.run(action, progress=tick if progress else None)
        tick("ready", 30)
        self.results["verified"] = measured
        m = self.results[key]["metrics"]
        v = measured["metrics"]
        field = "local" if self.mode == "drain" else "loss"
        actual = set(np.flatnonzero(world[0]))
        diagnosis = set(self.report["points"])
        # This retrospective exact-set score is released only after the new inspection.
        verify = dict(
            id=key,
            metric=field,
            expected=m[field],
            observed=v[field],
            delta=round(v[field] - m[field], 4),
            volumeError=round(v["volume"] - m["volume"], 3),
            frames=measured["frames"],
            metrics=v,
            match=actual == diagnosis,
            missed=len(actual - diagnosis),
            extra=len(diagnosis - actual),
        )
        return verify, np.array(action["after"])

    def sensitivity(self):
        limits = []
        for tail in ("lo", "hi"):
            world = inferred(self.mode, self.report, tail)
            with machine(self.mode, world) as engine:
                if self.mode == "drain":
                    res = engine.run(WAIT, render=False)
                else:
                    res = engine.run(WAIT)
            limits.append(res["metrics"])
        return limits
