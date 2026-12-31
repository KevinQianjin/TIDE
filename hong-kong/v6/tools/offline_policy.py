"""Counterfactual field-visit RL ablation. Never imported by the app.

The agent sees public four-way offers and outcomes of its own visits.
The episode/scorer owns labels and all unopened outcomes. All policies share
the same synthetic hydraulics, field instruments and constraints.
"""

import sys
import argparse
import json
import hashlib
import gzip
import time
import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from policy_library import file, HORIZON, STRATEGIES
from sparse_library import SPLITS
from hydraulic_rank import COVERAGES
from city_map import east
from route_value import DEPOTS, TRAVEL, SERVICE, VISIT
from city_meter import COST_STATION

FEATURES = (
    "bias",
    "graph_rank",
    "logit",
    "residual",
    "observed",
    "blind_zone",
    "quality",
    "lag",
    "near_confirmation",
    "availability",
    "travel",
    "agreement",
    "graph_offer",
    "meter_offer",
    "unseen_offer",
    "audit_offer",
    "spent",
    "remaining",
    "positive",
    "latest",
    "audits_left",
    "graph_time",
    "meter_time",
    "graph_success",
    "meter_success",
)
BASE = 24
SEED = 3508303
TREATMENTS = ("raw", "voi", "greedy", "sequential", "withoutBudget")
ONLINE = (0, 1, 2, 3)
OPTIONS = np.eye(4)
HOME = east(DEPOTS)


def choose(bank, split, j, c):
    with np.load(file(bank, split, j, c), allow_pickle=False) as raw:
        public = {k: raw[k] for k in ("offers", "ids", "x", "mid", "groups", "online")}
        hidden = {k: raw[k] for k in ("labels", "totalFaults", "replies")}
    return public, hidden


class State:
    """No hidden label arrays, unmeasured outcomes or case identifiers."""

    def __init__(self, public):
        self.tabs = public["offers"]
        self.x = public["x"]
        self.z = public["groups"]
        self.mid = public["mid"]
        self.density = float(public["online"])
        self.seen = np.zeros(len(self.x), bool)
        self.crews = HOME.copy()
        self.groups = set()
        self.used = 0
        self.limit = BASE
        self.positives = 0
        self.latest = 0
        self.audits = 0

    def offers(self):
        k = np.argmax(~self.seen[self.tabs], axis=1)
        i = self.tabs[ONLINE, k]
        assert not self.seen[i].any()
        points = self.mid[i]
        distance = np.linalg.norm(self.crews[:, None, :] - points[None, :, :], axis=2)
        crew = distance.argmin(0)
        length = distance[crew, ONLINE]
        travel = length / TRAVEL + SERVICE
        touch = np.array([float(t in self.groups) for t in self.z[i]])
        # If several arms offer the same site, agreement gives it a boost.
        agree = (i[None, :] == i[:, None]).mean(axis=1)
        size = len(i)
        x = np.empty((size, len(FEATURES)))
        x[:, 0] = 1
        x[:, 1:8] = self.x[i]
        x[:, 8] = touch
        x[:, 9] = self.density
        x[:, 10] = travel / 60.0
        x[:, 11] = agree
        x[:, 12:16] = OPTIONS
        x[:, 16] = self.used / HORIZON
        x[:, 17] = (self.limit - self.used) / HORIZON
        x[:, 18] = self.positives / 12.0
        x[:, 19] = self.latest
        x[:, 20] = (2 - self.audits) / 2
        x[:, 21:23] = x[:, [1, 3]] * x[:, 17, None]
        x[:, 23:25] = x[:, [1, 3]] * self.latest
        lock = self.audits < 2 and self.used >= (6 if self.audits == 0 else 17)
        return i, x, lock, crew, length

    def apply(self, i, crew, yes, cost, audit):
        self.seen[i] = True
        self.crews[crew] = self.mid[i]
        self.latest = float(yes)
        self.positives += yes
        self.used += cost
        if yes:
            self.groups.add(self.z[i])
        self.limit = min(HORIZON, BASE + 2 * self.positives)
        if audit:
            self.audits += 1


def play(public, scorer, policy=None, rng=None, log=None):
    agent = State(public)
    score = 0.0
    km = 0.0
    minutes = 0.0
    tp = fp = open_ = steps = 0
    actions = np.zeros(4, int)
    i, x, lock, crew, length = agent.offers()
    path = []
    while agent.used < agent.limit:
        if lock:
            a = 3
        elif rng is not None:
            a = 0 if rng.random() < 0.55 else int(rng.integers(4))
        elif policy is None:
            a = 0
        else:
            a = int(np.argmax(x @ policy))
        target = i[a]
        actions[a] += 1
        steps += 1
        path.append(int(public["ids"][target]))
        # Only at this point may the simulator reveal its precomputed response.
        positive, ambiguous, visits = map(int, scorer["replies"][target])
        left = agent.limit - agent.used
        if visits > left:
            positive, ambiguous, visits = 0, 1, left
        affected = bool(scorer["labels"][target])
        tp += int(positive and affected)
        fp += int(positive and not affected)
        open_ += ambiguous
        route = length[a] * 1.28 / 1000
        elapsed = length[a] / TRAVEL + SERVICE * visits
        km += route
        minutes += elapsed
        reward = (
            (1.20 if affected else -3.20) * positive
            - 0.08 * ambiguous
            - 0.0006 * elapsed
            - 0.0013 * visits * (VISIT + 3 * COST_STATION)
        )
        agent.apply(target, crew[a], positive, visits, lock)
        terminal = agent.used >= agent.limit
        if terminal:
            reward -= 0.045 * (int(scorer["totalFaults"]) - tp)
        score += reward
        if not terminal:
            next_i, nx, guard, ncrew, nlength = agent.offers()
        if log is not None:
            nxt = np.zeros_like(x) if terminal else np.tile(nx[3], (4, 1)) if guard else nx.copy()
            log.append((x[a].copy(), nxt, reward, float(positive and affected), a))
        if not terminal:
            i, x, lock, crew, length = next_i, nx, guard, ncrew, nlength
    return dict(
        score=round(float(score), 6),
        km=round(float(km), 4),
        minutes=round(float(minutes), 4),
        visits=int(agent.used),
        actions=actions.tolist(),
        criticalAudits=agent.audits,
        tp=tp,
        fp=fp,
        open=open_,
        missed=int(scorer["totalFaults"]) - tp,
        decisions=steps,
        path=path,
    )


def fit(log):
    x, y, r, hit, a = map(np.asarray, zip(*log))

    def fitted(gamma, budget):
        u = x.copy()
        v = y.copy()
        if not budget:
            u[:, 16:] = 0
            v[:, :, 16:] = 0
        transitions = v.reshape(-1, x.shape[1])
        # Conservative regularisation on low-support arms. Terminal features
        # are exactly zero, including the intercept. The target is clipped.
        normal = u.T @ u + np.eye(u.shape[1]) * (len(u) * 0.00085)
        projection = np.linalg.solve(normal, u.T)
        theta = np.zeros(u.shape[1])
        for _ in range(24 if gamma else 1):
            carry = (transitions @ theta).reshape(-1, 4).max(1)
            goal = r + gamma * np.clip(carry, -4.0, 18.0)
            theta = projection @ goal
        bell = float(np.mean((goal - u @ theta) ** 2) ** 0.5)
        if not np.isfinite(theta).all():
            raise ValueError("Invalid policy")
        return theta, bell

    # A supervised one-step reference estimated from the exact same log.
    # A hit is rewarded; travel and a constant test cost are then subtracted.
    prob = np.linalg.solve(x.T @ x + np.eye(x.shape[1]) * len(x) * 0.00085, x.T @ hit)
    prob *= 1.20
    prob[10] -= 0.0006 * 60
    greedy, b0 = fitted(0.0, True)
    learned, b1 = fitted(0.96, True)
    reduced, b2 = fitted(0.96, False)
    return dict(raw=None, voi=prob, greedy=greedy, sequential=learned, withoutBudget=reduced), dict(
        logged=len(x),
        support=np.bincount(a, minlength=4).tolist(),
        bellmanRMSE=[b0, b1, b2],
        gamma=0.96,
        cycles=24,
        regularizer=0.00085,
    )


def world_rows(mode, split):
    for j in range(SPLITS[split][1]):
        for c in COVERAGES:
            public, scorer = choose(mode, split, j, c)
            yield j, c, public, scorer


def evaluate(mode, split, policies):
    rows = []
    for j, c, public, scorer in world_rows(mode, split):
        outcomes = {k: play(public, scorer, w) for k, w in policies.items()}
        # Flip every unrevealed label: feedback at already observed sites is
        # unchanged and neither cumulative reward nor labels are agent inputs.
        counter = dict(scorer, labels=~scorer["labels"], totalFaults=len(scorer["labels"]))
        altered = play(public, counter, policies["sequential"])
        assert altered["path"] == outcomes["sequential"]["path"]
        for o in outcomes.values():
            assert o["criticalAudits"] == 2 and BASE <= o["visits"] <= HORIZON
            o.pop("path")
        rows.append(
            dict(mode=mode, split=split, j=j, c=c, total=int(scorer["totalFaults"]), outcomes=outcomes)
        )
    return rows


def summarise(rows):
    rng = np.random.default_rng(SEED)
    n = len(rows) // 4
    w = rng.multinomial(n, np.full(n, 1.0 / n), size=4096)
    scores = {}
    result = {}
    for a in TREATMENTS:
        trace = [r["outcomes"][a] for r in rows]
        vals = {
            k: np.array([v[k] for v in trace])
            for k in ("score", "tp", "fp", "missed", "visits", "minutes", "km")
        }
        result[a] = {k: round(float(np.mean(t)), 6) for k, t in vals.items()}
        result[a]["actions"] = np.array([v["actions"] for v in trace]).sum(axis=0).tolist()
        result[a]["recall"] = round(float(vals["tp"].sum() / sum(r["total"] for r in rows)), 7)
        scores[a] = vals["score"].reshape(n, -1).mean(1)
    compare = {}
    for a in TREATMENTS:
        if a == "sequential":
            continue
        dif = scores["sequential"] - scores[a]
        est = w @ dif / n
        if n <= 16:
            signs = ((np.arange(2**n)[:, None] >> np.arange(n)) & 1).astype(float) * 2.0 - 1.0
            p = float((np.abs(signs @ dif) >= abs(dif.sum()) - 1e-10).mean())
        else:
            p = None
        compare[a] = dict(
            mean=round(float(dif.mean()), 6),
            paired95=np.quantile(est, [0.025, 0.975]).round(6).tolist(),
            signFlipP=p,
        )
    return dict(
        worlds=n,
        deployments=len(rows),
        policies=result,
        comparisons=compare,
        lowCoverageHighOutage={
            a: round(
                float(
                    np.mean(
                        [
                            r["outcomes"][a]["tp"]
                            for r in rows
                            if (r["j"] + COVERAGES.index(r["c"])) % 4 == 3 and r["c"] <= 10
                        ]
                    )
                ),
                4,
            )
            for a in TREATMENTS
        },
    )


def main(reference):
    info = dict(
        version=1,
        scope="offline ablation only",
        seed=SEED,
        features=FEATURES,
        arms=STRATEGIES,
        maxVisits=HORIZON,
        base=BASE,
        deployments=COVERAGES,
        models={},
    )
    traces = []
    for mode in ("supply", "drain"):
        rng = np.random.default_rng([SEED, int(mode == "drain")])
        log = []
        started = time.time()
        for j, c, public, scorer in world_rows(mode, "fit"):
            for _ in range(6):
                play(public, scorer, rng=rng, log=log)
        policies, details = fit(log)
        print(mode, "fit", len(log), round(time.time() - started, 2), flush=True)
        del log
        result = info["models"][mode] = dict(
            training=details, weights={k: v.tolist() for k, v in policies.items() if v is not None}
        )
        for split in ("validation", "holdout"):
            rows = evaluate(mode, split, policies)
            result[split] = summarise(rows)
            traces += rows
            print(mode, split, {a: result[split]["policies"][a]["tp"] for a in TREATMENTS}, flush=True)
    target = ROOT / ("reports/adaptive" if reference else ".run/qbank")
    raw = b"".join(json.dumps(r, allow_nan=False, separators=(",", ":")).encode() + b"\n" for r in traces)
    info["sha256"] = hashlib.sha256(raw).hexdigest()
    (target / "policy.json").write_text(
        json.dumps(info, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
    (target / "policy.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", action="store_true")
    main(parser.parse_args().reference)
