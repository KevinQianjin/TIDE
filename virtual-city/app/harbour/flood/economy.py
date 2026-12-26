"""Observation-only acquisition for the existing and pulsed district meters."""
import numpy as np

from ..active import Predictive
from . import precision, manifold
from .blind import COST, REMOTE, SECONDS, DrainObserver, Request
from .drawdown import LOCAL_SD, PAIRS, REGULATED, STANDARD
from .hydro import N, FULL

# Exactly four support patterns per meter. All 4**6 location hypotheses
# (including healthy and all blocked) are represented. Within each pair the
# severity posterior is retained. This factorisation avoids a 111**12 bank.
PATTERNS = (np.arange(4**len(PAIRS))[:, None] >> (2*np.arange(len(PAIRS)))) & 3
PATTERNS.flags.writeable = False
OTHER = tuple(next(b if i==a else a for a,b in PAIRS if i in (a,b)) for i in range(N))


def networks(joint):
    left = joint[:, 1:, 0].sum(1)
    right = joint[:, 0, 1:].sum(1)
    masks = np.stack([joint[:, 0, 0], left, right, joint[:, 1:, 1:].sum((1,2))], axis=1)
    return masks[np.arange(len(PAIRS)), PATTERNS].prod(axis=1)


def integer_prior():
    # The operation schema accepts integer percentages. Project the fitted
    # slab to this support, retaining a small off-grid component for robustness.
    prior = precision.calibration()[0]
    index = np.searchsorted(precision.LOSS, np.maximum(1., np.rint(precision.LOSS[1:])))
    adjusted = prior.copy()
    adjusted[1:] *= .01
    np.add.at(adjusted, index, .99 * prior[1:])
    return adjusted


class Acquisition(DrainObserver):
    pulsed = True
    risk_limit = .005

    def _prior(self):
        return integer_prior()

    def _refinement(self, sums):
        if self.pulsed:
            return manifold.Belief(sums, self._prior(), manifold.table())
        return precision.PairedModel(sums, self._prior())

    def safe_to_stop(self):
        return self.fine is not None and self.fine.missed(self.points) <= self.risk_limit

    def _choose_fine(self, choices, controls, preferred):
        p = self.marginals
        risk = np.clip(1.-p[:, 0], 0., 1.)
        unseen = self.counts == 0
        pending = set(i for i in self.points if unseen[i])
        paired = any(self.counts[a] and self.counts[b] and
                     (a in self.points or b in self.points) for a,b in PAIRS)
        outside = not any(self.counts[i] and i not in self.points for i in range(N))
        # Prefer a suspected site that can double as corroboration. If a
        # healthy control is needed, make one control trip serve both rules.
        obligation = np.zeros(N)
        for i in range(N):
            if not unseen[i]:
                continue
            j = OTHER[i]
            matches = self.counts[j] and (j in self.points or i in self.points)
            if i in pending:
                obligation[i] = 3. + .8*(not paired and (matches or j in pending))
            elif not pending and i in controls:
                obligation[i] = 2. + float(not paired and matches) + .3*outside
        offers = []
        for mode in self._modes():
            loc, bits = precision.values(p, mode)
            utility = obligation + unseen*risk + loc + .006*bits
            for key in choices:
                i = key - REMOTE
                score = float(utility[i] * (1.+.01*self.priority[i]) / COST)
                offers.append((score, float(bits[i]), -key, mode))
        _, gain, neg, mode = max(offers)
        i = -neg - REMOTE
        avg, sd = Predictive(p[i], precision.library()[mode][i], LOCAL_SD[i]).moments()
        purpose = "control" if i in controls else "repeat" if self.counts[i] else "locate"
        return Request(-neg, self.at + SECONDS, gain, tuple(map(float,avg)),
                       tuple(map(float,sd)), purpose, mode)


BLOCKS = np.zeros((len(PATTERNS), N), dtype=bool)
for k, (i, j) in enumerate(PAIRS):
    BLOCKS[:, i] = (PATTERNS[:, k] & 1) != 0
    BLOCKS[:, j] = (PATTERNS[:, k] & 2) != 0
BLOCKS.flags.writeable = False


def continuation_state(agent):
    """Expected work to obtain the remaining mandatory evidence, and utility
    covariates observable after an initial pair of visits. Uses all possible
    supports, including no restriction and the dense end of the prior.
    """
    probs = networks(agent.joint)
    seen = agent.counts > 0
    remaining = (BLOCKS & ~seen).sum(1)
    # A reference outside the proposed set if one exists. A control can
    # be placed on a candidate's own meter to satisfy both requirements.
    needs_ref = (~BLOCKS).any(1) & ~(~BLOCKS & seen).any(1)
    covered = BLOCKS | seen
    need_pair = np.ones(len(BLOCKS), dtype=bool)
    for a,b in PAIRS:
        need_pair &= ~(covered[:,a] & covered[:,b] & (BLOCKS[:,a] | BLOCKS[:,b]))
    minimum = remaining + (needs_ref | need_pair)
    work = float(probs @ minimum)
    losses = agent.marginals @ agent.axis / 100.
    rate = np.asarray(agent.profile.rates)
    # Normalised lost flow in the affected network, high-severity tail,
    # and contemporaneous rain on affected inlets. No inputs from a form.
    deficit = float(losses @ FULL / FULL.sum())
    severe = float(np.sum(agent.marginals[:, agent.axis >= 50.], axis=1).max())
    demand = float(rate @ losses / (180. * max(losses.sum(), 1.e-12)))
    return (work, deficit, severe, demand)


def limited_features(agent):
    """Use predicted benefit of the two least affected proposed repairs
    alongside the total flow deficit. Above 8.5 outstanding inspections
    cap the weight of workload so it cannot keep growing with density.
    This cap is only for ranking. The ledger charges every actual visit.
    """
    work, deficit, severe, rain = continuation_state(agent)
    loss = agent.marginals @ agent.axis / 100.
    weakest = float(np.sort(loss[agent.points])[:2].mean()) if agent.points else 0.
    return min(8.5, work), deficit + .5*weakest, severe, rain


class Limited(Acquisition):
    """Research alternative for a resource-capped queue. Abstention carries
    no score. This tradeoff is unsuitable as an implicit per-user fallback.
    """
    # Fit on separate training worlds with economy_fit.py (4.96 frontier).
    coefficients = (7.8125, 3., 6., 0.)

    def available(self):
        choices = super().available()
        if choices and int(self.counts.sum()) == 2:
            work, deficit, severe, rain = limited_features(self)
            b, flow, risk, urgency = self.coefficients
            if work > b + flow*deficit + risk*severe + urgency*rain:
                return []
        return choices
