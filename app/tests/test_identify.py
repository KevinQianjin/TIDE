"""R-11 / R-12 acceptance tests for identifiability and sensor advice (stub predictor)."""

from __future__ import annotations

import json
import math
import re
from typing import Callable

import numpy as np
import pytest

from bbx.contracts import Probe, ProbeSpace, WorldSpec
from bbx.identify import equivalence_classes, sensor_advisor, unresolved


def test_real_family_advice_reports_partial_split(capsys):
    from bbx.cli import main

    assert main(["advise", "--scenario", "ambig"]) == 0
    out = capsys.readouterr().out
    assert "ambiguous class: 6 worlds" in out
    assert "narrows this class but does not uniquely identify its world" in out


class StubPredictor:
    """Dictionary-backed predictor with an optional fallback rule for extra probes."""

    def __init__(
        self,
        table: dict[tuple[str, Probe], list[float]] | None = None,
        fallback: Callable[[WorldSpec, Probe], list[float]] | None = None,
    ) -> None:
        self.table = {k: np.asarray(v, dtype=np.float64) for k, v in (table or {}).items()}
        self.fallback = fallback

    def __call__(self, worlds, probes):
        out = np.empty((len(worlds), len(probes), 3), dtype=np.float64)
        for i, world in enumerate(worlds):
            for j, probe in enumerate(probes):
                key = (world.label, probe)
                if key in self.table:
                    out[i, j] = self.table[key]
                elif self.fallback is not None:
                    out[i, j] = self.fallback(world, probe)
                else:
                    raise KeyError(key)
        return out


def test_identical_worlds_form_one_class():
    probe = Probe(entry=0, angle=0.0, speed=2.0)
    worlds = [WorldSpec(label="A"), WorldSpec(label="A"), WorldSpec(label="B")]
    predictor = StubPredictor(
        {
            ("A", probe): [3.0, 2.0, 1.0],
            ("B", probe): [5.0, 2.0, 1.0],
        }
    )
    assert equivalence_classes(worlds, [probe], predictor) == [[0, 1], [2]]


def test_pair_identical_on_all_27_probes_forms_one_class_of_size_at_least_two():
    probes = list(ProbeSpace().probes())
    assert len(probes) == 27
    worlds = [WorldSpec(label="W0"), WorldSpec(label="W1"), WorldSpec(label="W2")]
    table: dict[tuple[str, Probe], list[float]] = {}
    for probe in probes:
        table[("W0", probe)] = [3.0, 2.0, 1.0]
        table[("W1", probe)] = [3.0, 2.0, 1.0]
        table[("W2", probe)] = [4.0, 2.0, 1.0]

    classes = equivalence_classes(worlds, probes, StubPredictor(table))

    assert classes == [[0, 1], [2]]
    assert max(len(cls) for cls in classes) >= 2


def test_pair_separated_by_some_probe_forms_two_classes():
    probes = list(ProbeSpace().probes())
    worlds = [WorldSpec(label="W0"), WorldSpec(label="W1")]
    table: dict[tuple[str, Probe], list[float]] = {}
    for i, probe in enumerate(probes):
        vec = [3.0, 2.0, 1.0]
        table[("W0", probe)] = vec
        table[("W1", probe)] = [9.0, 2.0, 1.0] if i == 13 else vec

    assert equivalence_classes(worlds, probes, StubPredictor(table)) == [[0], [1]]


def test_atol_controls_equivalence():
    probe = Probe(entry=0, angle=0.0, speed=2.0)
    worlds = [WorldSpec(label="W0"), WorldSpec(label="W1"), WorldSpec(label="W2")]
    predictor = StubPredictor(
        {
            ("W0", probe): [1.0, 2.0, 3.0],
            ("W1", probe): [1.0 + 5e-7, 2.0, 3.0],
            ("W2", probe): [1.0 + 2e-6, 2.0, 3.0],
        }
    )
    assert equivalence_classes(worlds, [probe], predictor, atol=1e-6) == [[0, 1], [2]]


def test_groups_and_members_are_sorted_by_index():
    probe = Probe(entry=0, angle=0.0, speed=2.0)
    worlds = [
        WorldSpec(label="A"),
        WorldSpec(label="B"),
        WorldSpec(label="C"),
        WorldSpec(label="A"),
        WorldSpec(label="C"),
        WorldSpec(label="B"),
    ]
    predictor = StubPredictor(
        {
            ("A", probe): [1.0, 2.0, 3.0],
            ("B", probe): [4.0, 5.0, 6.0],
            ("C", probe): [1.0, 2.0, 3.0],
        }
    )
    assert equivalence_classes(worlds, [probe], predictor) == [[0, 2, 3, 4], [1, 5]]


def test_unresolved_returns_map_class_only_when_it_has_multiple_members():
    class DummyBelief:
        def __init__(self, idx: int) -> None:
            self._idx = idx

        def map_index(self) -> int:
            return self._idx

    classes = [[0, 2], [1], [3, 4]]
    assert unresolved(DummyBelief(0), classes) == [0, 2]
    assert unresolved(DummyBelief(1), classes) == []


PROBE_WHERE_RE = re.compile(r"entry=(-?\d+), angle=(-?[\d.]+), speed=(-?[\d.]+)")


def _probe_from_where(where: str) -> Probe:
    match = PROBE_WHERE_RE.search(where)
    assert match is not None, f"cannot parse probe advice where={where!r}"
    entry, angle, speed = match.groups()
    return Probe(entry=int(entry), angle=float(angle), speed=float(speed))


def test_sensor_advisor_ranks_top_advice_that_splits_class_into_singletons():
    probes = list(ProbeSpace().probes())
    worlds = [WorldSpec(label="W0"), WorldSpec(label="W1"), WorldSpec(label="W2")]
    table: dict[tuple[str, Probe], list[float]] = {}
    for probe in probes:
        for label in ("W0", "W1", "W2"):
            table[(label, probe)] = [3.0, 2.0, 1.0]

    def extra_probe_response(world: WorldSpec, probe: Probe) -> list[float]:
        x = {"W0": 1.0, "W1": 4.0, "W2": 7.0}[world.label]
        return [x, 2.0, 1.0 + 0.01 * probe.entry]

    predictor = StubPredictor(table, fallback=extra_probe_response)
    classes = equivalence_classes(worlds, probes, predictor)
    assert classes == [[0, 1, 2]]

    advice = sensor_advisor(worlds, probes, predictor, classes[0])

    assert advice
    expected_keys = {"kind", "where", "info_bits", "cost"}
    for item in advice:
        assert set(item) == expected_keys
        assert isinstance(item["kind"], str)
        assert isinstance(item["where"], str)
        assert type(item["info_bits"]) is float
        assert type(item["cost"]) is float
        assert item["cost"] > 0.0
        assert 0.0 < item["info_bits"] <= math.log2(len(classes[0])) + 1e-12
    json.dumps(advice)

    scores = [item["info_bits"] / item["cost"] for item in advice]
    assert scores == sorted(scores, reverse=True)

    top = advice[0]
    assert top["kind"] == "probe"
    assert top["info_bits"] == pytest.approx(math.log2(3), abs=1e-12)
    top_probe = _probe_from_where(top["where"])
    split = equivalence_classes(worlds, [top_probe], predictor)
    assert split == [[0], [1], [2]]


def test_sensor_advisor_returns_empty_for_singleton_class():
    probe = Probe(entry=0, angle=0.0, speed=2.0)
    worlds = [WorldSpec(label="W0")]
    predictor = StubPredictor({("W0", probe): [1.0, 2.0, 3.0]})
    assert sensor_advisor(worlds, [probe], predictor, [0]) == []
