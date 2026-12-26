from collections import Counter
from dataclasses import replace

import numpy as np
import pytest

from bbx.changes import make_change
from bbx.contracts import Board, Feature, ProbeSpace, WorldSpec
from bbx.family import enumerate_family
from bbx.sim import BoardSimulator


def test_move_is_seeded_canonical_and_stays_in_the_family():
    family = enumerate_family()
    before = family[0]
    reordered = replace(before, features=before.features[::-1])
    event = make_change(before, 4, np.random.default_rng(0))

    assert event == make_change(reordered, 4, np.random.default_rng(0))
    assert event.at_step == 4
    assert event.world_after in family
    removed, = set(before.features) - set(event.world_after.features)
    added, = set(event.world_after.features) - set(before.features)
    assert removed == replace(added, slot=removed.slot)
    assert added.slot not in {feature.slot for feature in before.features}


def test_move_changes_observations_on_the_real_board():
    before = enumerate_family()[0]
    after = make_change(before, 4, np.random.default_rng(0)).world_after
    grid = BoardSimulator().simulate_grid([before, after], ProbeSpace().probes())

    assert np.any(np.abs(grid[0] - grid[1]) > 1e-6)


def test_swap_exchanges_kinds_and_their_parameters():
    before = enumerate_family()[0]
    after = make_change(before, 4, np.random.default_rng(5), kind="swap").world_after
    old = {feature.slot: feature for feature in before.features}
    new = {feature.slot: feature for feature in after.features}

    assert old.keys() == new.keys()
    first, second = [slot for slot in old if old[slot] != new[slot]]
    assert old[first].kind != old[second].kind
    assert new[first] == replace(old[second], slot=first)
    assert new[second] == replace(old[first], slot=second)


def test_remove_can_only_drop_a_surplus_feature():
    baseline = enumerate_family()[0]
    before = replace(baseline, features=(*baseline.features, Feature("peg", 3, 0.45)))
    after = make_change(before, 4, np.random.default_rng(7), kind="remove").world_after

    assert Counter(f.kind for f in after.features) == {"peg": 1, "wall": 1, "friction": 1}
    assert set(after.features) < set(before.features)
    with pytest.raises(ValueError, match="required by the default family"):
        make_change(baseline, 4, np.random.default_rng(7), kind="remove")


def test_unsupported_changes_report_why_they_cannot_be_applied():
    rng = np.random.default_rng(0)
    single = WorldSpec((Feature("peg", 0, 0.45),))
    full = WorldSpec(tuple(Feature("peg", slot, 0.45) for slot in range(Board().n_slots)))

    with pytest.raises(ValueError, match="without features"):
        make_change(WorldSpec(), 4, rng)
    with pytest.raises(ValueError, match="without an empty slot"):
        make_change(full, 4, rng)
    with pytest.raises(ValueError, match="two different feature kinds"):
        make_change(single, 4, rng, kind="swap")
    with pytest.raises(ValueError, match="unknown change kind"):
        make_change(single, 4, rng, kind="replace")


def test_generated_change_recovers_with_full_family_and_eig():
    from bbx.contracts import EpisodeTrace
    from bbx.loop import SharedEIG, _candidate_belief, run_episode

    family = enumerate_family()
    sim = BoardSimulator()
    probes = ProbeSpace().probes()
    grid = sim.simulate_grid(family, probes)
    prior = _candidate_belief(grid, probes)
    selector = SharedEIG(prior)
    hidden = family[0]
    event = make_change(hidden, 4, np.random.default_rng(3))
    options = dict(family=family, budget=8, seed=0, prior=prior)

    changed = run_episode(hidden, sim, selector, change=event, scenario="change", **options)
    control = run_episode(hidden, sim, selector, scenario="control", **options)

    assert changed.steps[:4] == control.steps[:4]
    assert changed.changed_at == 4
    assert changed.detected_at is not None
    assert 0 < changed.detected_at - changed.changed_at <= 2
    assert changed.recovered_at is not None and changed.recovered_at <= 8
    assert control.meta["invalid_steps"] == []
    assert control.detected_at is control.recovered_at is None
    target = sim.simulate_grid([event.world_after], probes)[0]
    matches = np.all(np.abs(grid - target) <= 1e-6, axis=(1, 2))
    posterior = changed.meta["posteriors"][-1]
    assert matches[int(max(posterior, key=posterior.get))]
    assert sum(posterior.get(str(i), 0.0) for i in np.flatnonzero(matches)) >= 0.9
    assert EpisodeTrace.from_json(changed.to_json()) == changed
