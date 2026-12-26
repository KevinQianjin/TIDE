"""Closed-loop experiments. Only the judge runs the sealed world."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from .belief import ExactBelief, complete_counterfactual, is_model_invalid, predict_counterfactual
from .selectors import DecisionStopRule, ExpectedInfoGainSelector
from .contracts import (
    ChangeEvent, EpisodeTrace, Observation, ParallelSimulator, Probe, ProbeSpace, Selector, SensorConfig,
    Simulator, StepRecord, WorldSpec,
)


def _candidate_belief(grid: np.ndarray, probes: Sequence[Probe]) -> ExactBelief:
    """Expose public predictions by opaque ID, without simulator or world features."""
    ids = tuple(WorldSpec(label=f"candidate-{i}") for i in range(len(grid)))
    rows = {world: i for i, world in enumerate(ids)}
    cols = {probe: i for i, probe in enumerate(probes)}

    def predict(worlds, actions):
        return grid[np.ix_([rows[w] for w in worlds], [cols[a] for a in actions])]

    return ExactBelief(ids, predict)


def replay_observations(
    readings: Sequence[tuple[Probe, Observation]],
    prior: ExactBelief,
    sensor: SensorConfig | None = None,
    *,
    monitor_invalid: bool = True,
    map_only: bool = False,
) -> list[dict[str, float]]:
    """Recreate posterior rows using public predictions and observed readings only.

    This proof path has no simulator or hidden-world argument. It repeats the
    same invalid-model reset and optional MAP collapse as the episode loop.
    """
    sensor = sensor or SensorConfig()
    belief = prior
    rows = []
    for probe, observation in readings:
        if monitor_invalid and is_model_invalid(belief, probe, observation, sensor):
            belief = prior
        belief = belief.update(probe, observation, sensor)
        if map_only:
            point = np.full(len(belief.worlds), -np.inf)
            point[belief.map_index()] = 0.0
            belief = ExactBelief(belief.worlds, belief.predictor, point)
        weights = belief.posterior()
        rows.append({str(i): float(weights[i]) for i in np.flatnonzero(weights)})
    return rows


class SharedEIG:
    """Reuse the identical first decision and omit zero-mass rows only for scoring."""

    name = "eig"

    def __init__(self, prior):
        self.prior = prior
        self.first = None
        self.selector = ExpectedInfoGainSelector()

    def select(self, belief, probes, sensor, predictor):
        if belief is self.prior:
            # The second parallel choice has a reduced action space.
            if self.first is not None and self.first.probe not in probes:
                return self.selector.select(belief, probes, sensor, predictor)
            if self.first is None:
                self.first = self.selector.select(belief, probes, sensor, predictor)
            return self.first
        weights = belief.posterior()
        active = np.flatnonzero(weights)
        view = ExactBelief([belief.worlds[i] for i in active], predictor, np.log(weights[active]))
        return self.selector.select(view, probes, sensor, predictor)


def run_episode(
    hidden: WorldSpec,
    simulator: Simulator,
    selector: Selector,
    *,
    family: Sequence[WorldSpec],
    probe_space: ProbeSpace | None = None,
    sensor: SensorConfig | None = None,
    budget: int = 8,
    seed: int = 0,
    change: ChangeEvent | None = None,
    scenario: str = "mini",
    episode_index: int | None = None,
    prior: ExactBelief | None = None,
    map_only: bool = False,
    decision_rule: DecisionStopRule | None = None,
    stop_on_unidentifiable: bool = False,
) -> EpisodeTrace:
    """Record each decision, noisy observation and posterior in public family order."""
    if change is not None and not 0 <= change.at_step < budget:
        raise ValueError("change must leave at least one probe after the switch")
    if budget < 0:
        raise ValueError("budget must be nonnegative")
    probes = (probe_space or ProbeSpace()).probes()
    parallel = scenario == "parallel"
    if parallel:
        if budget % 2:
            raise ValueError("parallel mode requires an even launch budget")
        if change is not None and change.at_step % 2:
            raise ValueError("parallel changes must occur between pairs")
        if len(set(probes)) < 2:
            raise ValueError("parallel mode requires two distinct probes")
        if budget and not isinstance(simulator, ParallelSimulator):
            raise ValueError("parallel mode requires a simulator with run_parallel")
    sensor = sensor or SensorConfig()
    rng = np.random.default_rng(seed if episode_index is None else (seed, episode_index))
    # Evaluation shares the immutable uniform prior and its public grid across episodes.
    belief = prior if prior is not None else _candidate_belief(
        simulator.simulate_grid(family, probes), probes
    )
    if len(belief.worlds) != len(family):
        raise ValueError("prior and family must be aligned")
    initial = belief
    invalid_steps = []
    steps = []
    posteriors = []
    batches = []
    width = 2 if parallel else 1
    if decision_rule is not None and (parallel or change is not None):
        raise ValueError("decision stop is available only for stationary sequential episodes")
    if stop_on_unidentifiable and (parallel or change is not None):
        raise ValueError("ambiguity stop is available only for stationary sequential episodes")
    stopped_for_decision = False
    stopped_for_ambiguity = False
    # At zero budget there is still a decision boundary at the prior.
    for after in (range(0, budget, width) if budget else (0,)):
        if stop_on_unidentifiable:
            possible = np.flatnonzero(np.isfinite(belief._log_weights))
            if len(possible) > 1:
                predictions = belief.predictor(belief.worlds, probes)[possible]
                if np.all(np.abs(predictions - predictions[0]) <= 1e-6):
                    stopped_for_ambiguity = True
                    break
        if decision_rule is not None and decision_rule.can_stop(
            belief.posterior(), possible=np.isfinite(belief._log_weights)
        ):
            stopped_for_decision = True
            break
        if budget == 0:
            break
        # Freeze all choices at the same observation boundary.
        choices = []
        allowed = probes
        for member in range(width):
            choice = selector.select(belief, allowed, sensor, belief.predictor)
            if choice.probe not in allowed:
                raise ValueError("selector chose a probe outside the allowed space")
            choices.append(choice)
            if member == 0 and parallel:
                allowed = tuple(p for p in probes if p != choice.probe)

        # Judge boundary. Only the sensor readings go back to the agent.
        if change is not None and after == change.at_step:
            hidden = change.world_after
        if parallel:
            pair = (choices[0].probe, choices[1].probe)
            readings = simulator.run_parallel(hidden, pair)
            batches.append({"steps": [after + 1, after + 2], "selection_after_step": after})
        else:
            readings = (simulator.run(hidden, choices[0].probe),)

        for selection, reading in zip(choices, readings, strict=True):
            step = len(steps) + 1
            probe = selection.probe
            observation = sensor.corrupt(reading, simulator.board, rng)
            if observation.timeout:
                # corrupt() skips noise on timeout. Keep subsequent paired draws aligned.
                rng.normal(size=3)
            # Score against the old posterior. The stationary benchmark keeps its
            # original update protocol. Both change and control demos use this monitor.
            if scenario != "eval" and is_model_invalid(belief, probe, observation, sensor):
                invalid_steps.append(step)
                belief = initial
            belief = belief.update(probe, observation, sensor)
            if map_only:
                point = np.full(len(family), -np.inf)
                point[belief.map_index()] = 0.0
                belief = ExactBelief(belief.worlds, belief.predictor, point)
            steps.append(StepRecord(
                step, probe, observation, selector.name, selection.rationale, belief.entropy()
            ))
            weights = belief.posterior()
            posteriors.append({str(i): float(weights[i]) for i in np.flatnonzero(weights)})

    executed = {step.probe for step in steps}
    unexecuted = [probe for probe in probes if probe not in executed]
    selected = [] if stopped_for_ambiguity else unexecuted[:3]
    # Commit posterior-predictive predictions before the judge runs the simulator.
    predictions = [
        predict_counterfactual(belief, probe, belief.predictor, sensor)
        for probe in selected
    ]
    counterfactuals = [
        complete_counterfactual(prediction, simulator.run(hidden, probe))
        for prediction, probe in zip(predictions, selected, strict=True)
    ]

    # Judge-only scoring after the agent has finished. Earlier flags are false alarms.
    detected = recovered = None
    if change is not None:
        detected = next((k for k in invalid_steps if k > change.at_step), None)
        if detected is not None:
            grid = initial.predictor(initial.worlds, probes)
            target = simulator.simulate_grid([hidden], probes)
            matches = np.all(np.abs(grid - target) <= 1e-6, axis=(1, 2))
            indices = [str(i) for i in np.flatnonzero(matches)]
            for k in range(detected, budget + 1):
                if sum(posteriors[k-1].get(i, 0.) for i in indices) >= .9:
                    recovered = k
                    break
    return EpisodeTrace(
        scenario=scenario, seed=seed, steps=tuple(steps),
        changed_at=change.at_step if change is not None else None,
        detected_at=detected, recovered_at=recovered,
        meta={
            **({"probe_mode": "parallel", "probe_batches": batches} if parallel else {}),
            "invalid_steps": invalid_steps,
            "n_worlds": len(family),
            "posteriors": posteriors,
            "replay_policy": {"monitor_invalid": scenario != "eval", "map_only": map_only},
            **({"initial_support": np.flatnonzero(np.isfinite(initial._log_weights)).tolist(),
                "initial_weights": initial.posterior().tolist()}
               if isinstance(initial, ExactBelief) and
                  (not np.isfinite(initial._log_weights).all() or np.ptp(initial._log_weights) > 0)
               else {}),
            "episode_index": episode_index,
            **({"stopped_for_decision": stopped_for_decision,
                "decision_action": decision_rule.action(belief.posterior())}
               if decision_rule is not None else {}),
            **({"stopped_for_ambiguity": stopped_for_ambiguity}
               if stop_on_unidentifiable else {}),
            "counterfactuals": counterfactuals,
        },
    )
