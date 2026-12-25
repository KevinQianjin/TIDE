"""A single, separately charged sensor experiment for an ambiguous live board.

Only catalog predictions and anonymous posterior rows enter forecast/update.
The 27-probe results and already committed standard counterfactuals do not change.
"""
import numpy as np

from ..belief import ExactBelief, complete_counterfactual, predict_counterfactual
from ..contracts import SensorConfig
from ..identify import _candidate_probes
from ..loop import _candidate_belief


def advice_probe(probes, description):
    for p in _candidate_probes(probes):
        if f"probe(entry={p.entry}, angle={p.angle:g}, speed={p.speed:g})" == description and p not in probes:
            return p
    raise ValueError("Unknown sensor recommendation")


def public_belief(sim, family, meta, probe):
    # Same sparsity and normalization as the original final posterior in /trace.
    row = meta["posteriors"][-1]
    indices = [i for i, prob in row.items() if prob > 0]
    public_grid = sim.simulate_grid([family[int(i)] for i in indices], [probe])
    prior = _candidate_belief(public_grid, [probe])
    belief = ExactBelief(prior.worlds, prior.predictor, np.log([row[i] for i in indices]))
    return indices, belief


def forecast(sim, family, meta, probe, option):
    _, belief = public_belief(sim, family, meta, probe)
    return dict(**predict_counterfactual(belief, probe, belief.predictor),
                bits=option["info_bits"], cost=option["cost"],
                before_entropy=belief.entropy(), before_peak=float(belief.posterior().max()))


def update(sim, family, meta, probe, obs):
    indices, belief = public_belief(sim, family, meta, probe)
    posterior = belief.update(probe, obs, SensorConfig())
    weights = posterior.posterior()
    record = complete_counterfactual(meta["extra_pending"], obs)
    record["error"] = [a-b for a, b in zip(record["actual"], record["mean"], strict=True)]
    record["after_entropy"] = posterior.entropy()
    record["after_peak"] = float(weights.max())
    record["after"] = {i: float(p) for i, p in zip(indices, weights, strict=True) if p > 0}
    return record
