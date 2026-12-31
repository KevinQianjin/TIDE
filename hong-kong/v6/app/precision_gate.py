"""Select additional paid gate tests under strong *observed* dispersion."""

from active_observer import WEAK_RISK
from adaptive_meter import challenge
from observer import AXIS, GLOBAL
from protocol import height, unpack
from station_feed import Standard


class PrecisionGate(Standard):
    """Keep the standard paired likelihood, guard and local vetoes.

    Before dispatch, a potential alarm driven by weak, conflicting evidence
    can be checked by a new independent full-open pulse at a responding
    station. At most two extra batches. No new sensor or reduced variance.
    """

    def __init__(self, mode):
        self.additional = 0
        self.retested = 0
        self.initial_positive = set()
        super().__init__(mode)

    def refresh(self):
        if self.factor == 2.0 and not self.visits and self.cells:
            for c in self.cells.values():
                if c.chosen:
                    self.initial_positive.update(c.pair)
            if self.additional < 2 and len(self.history) + 1 < self.limit:
                options = []
                for k, c in self.cells.items():
                    # A confident positive still requires a direct visit.
                    if c.chosen or c.bad or k in self.gates:
                        continue
                    prob = max(q["p"] for q in c.info.values())
                    if prob >= WEAK_RISK:
                        options.append((-prob, int(k)))
                if options:
                    self.gates = {k: 2 for _, k in sorted(options)[:64]}
                    self.pending = dict(
                        site=-3,
                        purpose="gate",
                        gain=0.0,
                        stations=len(self.gates),
                        pulse=1 + self.additional,
                    )
                    self.status = "survey"
                    self.hot = []
                    return
            # All cells still participate in the original joint risk test.
            self.guard = self.initial_positive.union(
                i for c in self.cells.values() for i, q in c.info.items() if q["p"] >= WEAK_RISK
            )
        return super().refresh()

    def propose(self, infos, chosen, seen, unconfirmed, discordant, other, negative):
        # If the mandatory queue already fills most of the remaining
        # budget, inspect likely faults before distant controls take the
        # remaining actions. No control or veto is removed from refresh().
        # A partially worked queue can never certify the whole network.
        required = unconfirmed | discordant | other
        remaining = self.limit - len(self.history)
        if self.factor > 1.0 and unconfirmed and len(required) >= 0.78 * remaining:
            return super().propose(infos, chosen, seen, unconfirmed, set(), set(), False)
        return super().propose(infos, chosen, seen, unconfirmed, discordant, other, negative)

    def accept(self, raw):
        if not self.pending or not self.pending.get("pulse") or not raw:
            return super().accept(raw)
        y = unpack(raw, 3 * len(self.gates)).reshape(-1, 3)
        self.history.append(dict(self.pending, reading=y.mean(0).round(2).tolist()))
        self.channels += len(y)
        self.rounds += 1
        self.extra += len(y)
        self.additional += 1
        self.retested += len(y)
        for (k, side), reading in zip(self.gates.items(), y, strict=True):
            c = self.cells[k]
            coeff = challenge(self.scale, c.pair, side)
            table = height(AXIS[:, None, None] * coeff[0] + AXIS[None, :, None] * coeff[1], 1.0)
            c.consume(-3, reading, GLOBAL, table.reshape(-1, 3))
            c.revise()
            self.values(c)
        self.gates = {}
        self.pending = None
        self.refresh()
        return self.report()
