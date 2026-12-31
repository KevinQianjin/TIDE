"""v7 runtime, one blind policy. No judge, simulator or benchmark imports.

The local likelihood and its independent veto are inherited unchanged.
We change only which unresponsive links to visit, after mandatory work.
"""
from functools import lru_cache
import numpy as np
from common import DATA
from selection import MOBILE_LIMIT
from six_observer import Investigator
from model_field import FIELD
from seven_candidates import Candidates
from seven_inverse import observability
from seven_graph import scores


@lru_cache(2)
def settings(mode):
    if mode not in ("drain", "supply"):
        raise ValueError("Invalid graph")
    with np.load(DATA / "v7" / (mode + "-policy.npz"), allow_pickle=False) as d:
        cut, late, temper, reward = map(float, d["acquisition"])
    if not (0 < cut < 1 and 1 <= late <= 6 and 0 <= temper <= 1 and 0 <= reward <= 1):
        raise ValueError("Invalid action schedule")
    return cut, late, temper, reward


class Acquisition:
    """Compare the value of every eligible action before any stop decision."""

    def __init__(self, old, calibration=None, branch=None):
        self.route = old.route
        self.branch = branch
        self.cut, self.late, self.temper, self.reward = (
            settings(old.route.mode) if calibration is None else calibration
        )
        self.raw = old.raw
        self.proposal = Candidates(old.route, old.obs, old.proposal.ref)
        self.map = observability(self.route, old.obs[0])
        self.score = np.full(self.route.n, -100.0)
        self.prob = np.zeros(self.route.n)
        self.listed = self.pool = np.empty(0, dtype=int)
        self.name = "pending"
        self.lead = []
        self.opportunity = None
        self.excluded = set()
        self.negative = set()
        self.confirmed = None
        self.fusions = 0
        self.num = 0

    def refresh(self, confirmed, excluded):
        self.confirmed = dict(confirmed)
        self.excluded = set(excluded)
        self.route.revisions += 1
        self.fusions += 1
        out = self.proposal.collect(confirmed, self.excluded)
        self.pool, x, edges, self.bayes, self.groups = out
        self.listed = np.empty(0, dtype=int)
        self.name = "unresolved"
        self.opportunity = None
        self.lead = []
        self.prob.fill(0.0)
        if not len(self.pool):
            return
        self.prior, self.name = scores(self.route.mode, x, edges, self.branch)
        self.weak = x[:, 10].astype(float)
        self.gain = np.expm1(x[:, 0].astype(float))
        self.level = x[:, 8].astype(float)
        self.rivals = np.expm1(x[:, 29].astype(float))
        self.num = int(np.max(self.groups, initial=-1)) + 1

    def reweight(self):
        self.listed = np.empty(0, dtype=int)
        self.lead = []
        self.opportunity = None
        if not len(self.pool):
            return
        skip = np.isin(self.pool, list(self.excluded))
        p = self.prior.copy()
        # Only a certified negative removes mass from the competing causes.
        # An inconclusive last attempt merely makes that site ineligible.
        group = self.groups
        valid = group >= 0
        probed = np.isin(self.pool, list(self.negative)) & valid
        if probed.any():
            mass = np.bincount(group[probed], weights=p[probed], minlength=self.num)
            p[valid] /= np.maximum(0.06, 1.0 - self.temper * mass[group[valid]])
            p = np.minimum(p, 0.999999)
        # Weak signals at noisy instruments more often need a second call.
        cost = 1.0 + self.reward * self.weak * np.clip(self.proposal.scale - 1.0, 0.0, 1.0)
        # For close alternatives a negative also discounts a shared hypothesis.
        diversity = self.reward * 0.25 * (1.0 - p) * self.rivals / (1.0 + self.rivals)
        utility = p * (1.0 + diversity) / cost
        issued = int(self.route.attempted)
        if issued >= 12:
            utility /= self.late
        utility = np.round(utility, 9)
        choices = np.flatnonzero(~skip & (utility > 0.0))
        if not len(choices):
            return
        order = choices[np.lexsort((self.pool[choices], -utility[choices]))]
        j = order[0]
        self.opportunity = dict(acquire=round(float(p[j]), 9), contrast=round(float(self.gain[j]), 6),
                                value=float(utility[j]), issued=issued)
        self.prob[self.pool] = p
        # Deterministic one-step decision. A stricter threshold only truncates
        # a trajectory, it cannot make a different route win a near tie.
        if utility[j] >= self.cut:
            self.listed = self.pool[order[:1]]
            self.score[self.listed] = np.log(utility[j])
            self.lead = [[int(self.pool[k]), round(float(p[k]), 6)] for k in order[:8]]

    def billing(self):
        return dict(alarms=getattr(self.proposal, "alarms", 0),
                    peak=round(getattr(self.proposal, "peak", 0.0), 3),
                    shortlist=len(self.listed), graphUsed=True,
                    attentionUsed=self.name in ("peers", "ensemble"),
                    fusionUpdates=self.fusions, screened=getattr(self.proposal, "screened", 0),
                    helpful=getattr(self.proposal, "useful", 0),
                    acquisition=self.name, threshold=self.cut, decisionValue=self.opportunity,
                    queue=self.lead, channel="pulse", newLimit=MOBILE_LIMIT,
                    observability=self.map, contenders=len(self.pool), exclusions=len(self.negative))


class Search(Investigator):
    """The sealed desktop worker accepts a public network name only."""

    def __init__(self, mode, *, calibration=None, branch=None):
        self.calibration = calibration
        self.ranking = branch
        super().__init__(mode)

    def accept(self, packet):
        switch = self.pending and self.pending["site"] == FIELD and self.use_pulse
        result = super().accept(packet)
        if switch and packet:
            self.field = Acquisition(self.field, self.calibration, self.ranking)
            self.base.fleet.field = self.field
            return self.report()
        return result

    def dispatch(self):
        if isinstance(self.field, Acquisition):
            self.field.negative = {i for i, c in self.mobile.items() if c.verdict == "negative"}
            # The v6 parent already recomputes for the first confirmations.
            # Keep updating after the sixth positive, even in a dense incident.
            if self.field.confirmed != self.supported() and self.mobileCount < MOBILE_LIMIT:
                self.recompute()
        return super().dispatch()

    def report(self):
        row = super().report()
        row["selection"]["generation"] = 7
        return row
