"""Dispatch a limited number of checks on previously unsensed links."""

from functools import lru_cache
import numpy as np
from common import DATA
from selection import MOBILE_LIMIT
from expert_policy import context
from field_priority import graph_rank
from six_match import subtract
from six_features import Proposals
from six_rank import priorities

MAX_NEW = MOBILE_LIMIT
SUPPORT = 4.75


@lru_cache(2)
def schedule(mode):
    if mode not in ("supply", "drain"):
        raise ValueError("Unknown network")
    with np.load(DATA / "autonomy" / (mode + "-stop.npz"), allow_pickle=False) as f:
        cut, power, late = map(float, f["dispatch"])
    if not (0 < cut < 1 and 0 <= power <= 16 and 1 <= late <= 4):
        raise ValueError("Invalid dispatch calibration")
    return cut, power, late


def action_value(prob, fit, issued, power, late):
    """Bound acquisition value when the hydraulic support is weak.

    Saturate at the local test threshold. Never alter the local test,
    and never substitute this ranking value for a local measurement.
    """
    return round(
        float(prob)
        * min(1.0, max(0.0, float(fit)) / SUPPORT) ** power
        / (late if issued >= 12 else 1),
        9,
    )


class SixPriority:
    def __init__(self, route, obs, branch=None):
        self.route, self.obs = route, obs
        self.proposal = Proposals(route, obs)
        # Rerank eligible measured pairs from the very first hydraulic sweep.
        # This is useful even when no unsensed candidate survives screening.
        self.raw = graph_rank(
            route, subtract(route.mode, obs, {}, self.proposal.scale, self.proposal.ref)
        )
        self.score = np.zeros(route.n)
        self.pool = self.listed = np.empty(0, dtype=int)
        self.excluded = set()
        self.branch = branch
        self.fusions = 0
        self.prob = np.zeros(route.n)
        self.cut = None
        self.name = "pending"
        self.gates = []
        self.features = self.nodes = None
        self.lead = []
        self.opportunity = None
        self.policy = None

    def refresh(self, confirmed, excluded):
        self.excluded = set(excluded)
        self.pool, self.features, self.nodes = self.proposal.collect(confirmed, excluded)
        if len(self.pool):
            self.raw = self.proposal.raw
        self.route.revisions += 1
        self.fusions += 1
        self.reweight()

    def reweight(self):
        pool = self.pool
        self.listed = np.empty(0, dtype=int)
        self.lead = []
        self.opportunity = None
        if not len(pool):
            return
        self.features[:, 20:26] = context(self.route, pool)
        pilot = self.branch == "trace"
        p, gate, self.name, _ = priorities(
            self.route.mode, self.features, self.nodes, None if pilot else self.branch
        )
        self.cut, power, late = (0.0, 0.0, 1.0) if pilot else schedule(self.route.mode)
        self.policy = [power, late]
        self.prob[pool] = p
        self.gates = gate.mean(axis=0).round(4).astype(float).tolist()
        # Cost of a visit is common. Use calibrated odds to compare
        # candidates. An ambiguous repeat outranks another discovery.
        self.score[pool] = np.log(np.maximum(1.0e-6, p) / np.maximum(1.0e-6, 1.0 - p))
        keep = (p > 0.0) & ~np.isin(pool, list(self.excluded))
        idx = np.flatnonzero(keep)
        order = idx[np.lexsort((pool[idx], -p[idx]))]
        if not len(order):
            return
        leader = order[0]
        strength = float(np.round(np.expm1(float(self.features[leader, 1])), 5))
        probability = float(p[leader])
        issued = int(self.route.attempted)
        decision = action_value(probability, strength, issued, power, late)
        self.opportunity = dict(acquire=probability, contrast=strength, issued=issued, value=decision)
        if decision < self.cut:
            return
        self.listed = pool[order]
        self.lead = [[int(pool[j]), float(p[j])] for j in order[:8]]

    def billing(self):
        return dict(
            alarms=self.proposal.alarms,
            peak=round(self.proposal.peak, 3),
            shortlist=len(self.listed),
            graphUsed=True,
            attentionUsed=bool(self.name != "pending"),
            fusionUpdates=self.fusions,
            screened=self.proposal.screened,
            helpful=self.proposal.covered,
            acquisition=self.name,
            weights=self.gates,
            threshold=self.cut,
            decisionValue=self.opportunity,
            reservation=self.policy,
            queue=self.lead,
            channel="pulse",
            newLimit=MAX_NEW,
        )
