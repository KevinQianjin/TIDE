"""Production sparse observer. Shares the original blind packet contract.

For supply, resolve multiple overlapping signatures before the next round
of mobile sensing. For drains, calibrate the GraphSAGE shortlist against
public hydraulic reference curves. These rankings never enter ExactBelief.
"""

import sys
import json
import numpy as np
from sparse_observer import Sparse
from hydraulic_rank import decode
from inverse_flow import Operator
from rating_rank import booster, rerank


class Search(Sparse):
    def __init__(self, mode, compact=False):
        super().__init__(mode, "gnn", compact)
        self.fitted = 0
        self.blend = 0.0

    def rebuild(self, data=None):
        if data is None:
            data = decode(self.payload[self.visible], self.mode)
        super().rebuild(data)
        g = self.score.astype(float)
        if self.drain:
            self.blend = float(booster()["blend"].item())
            if self.blend:
                self.score = rerank(data, g, self.blend)
        else:
            self.adjoint = True
            # Condition on prior visits, never on a simulator's list. Explain
            # confirmed sites first and suppress every already checked site.
            fit = Operator(data, 0.075)
            out = fit.pursuit(count=14, skip=self.cells.keys(), fixed=self.points[:24])
            self.fitted = len(out["active"])
            normalized = out["normalized"]
            if np.max(normalized) > 0.0:
                # Use the GNN for near-ties and silent locations. Avoid
                # crowding out a weak source with copies of a stronger one.
                self.score = normalized * 9.0 + np.where(normalized > 0, 0.001, 0.08) * np.clip(
                    g, -12.0, 12.0
                )
        self.priority = np.argsort(-self.score + self.tie)

    def report(self):
        result = super().report()
        result.update(
            method="GraphSAGE + rating curves + ExactBelief"
            if self.drain
            else "GraphSAGE + multi-source pressure fit + ExactBelief",
            protocol=2,
            blend=self.blend,
        )
        return result


def serve():
    a = Search(sys.argv[1])

    def send(data):
        print(json.dumps(data, allow_nan=False, separators=(",", ":")), flush=True)

    send(a.report())
    while a.pending:
        packet = sys.stdin.buffer.readline(24 * 1024 * 1024)
        if not packet:
            break
        send(a.accept(json.loads(packet)))


if __name__ == "__main__":
    serve()
