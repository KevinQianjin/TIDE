"""Independent accounting checks on development cases only."""

import copy
import unittest
import sys
import numpy as np
from common import ROOT
from city_map import arrays

sys.path.insert(0, str(ROOT / "tools"))
import selection_bench as bench
import selection_table
import verify_selection as verify
from selection_stats import grade
from replay_selection import trace_error, example


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        jobs = bench.trials(bench.DEVELOPMENT, 1, True, "network")
        cls.job = next(t for t in jobs if t["j"] == 2 and t["pct"] == 37 and t["mode"] == "supply")
        cls.sample = bench.Replay(cls.job).run()
        cls.n = len(arrays("supply")["a"])
        cls.k = len(arrays("supply_survey")["pairs"])

    def test_responders_do_not_depend_on_faults(self):
        a = copy.deepcopy(self.job)
        a["world"]["sites"] = []
        count = self.sample["responders"]
        for pattern in ("cluster", "scattered"):
            a["pattern"] = pattern
            paired = dict(self.job, pattern=pattern)
            generated = bench.Replay(a)
            np.testing.assert_array_equal(verify.responding(paired, count), generated.online)

    def test_offline_metadata_is_independently_checked(self):
        verify.check_coverage(self.sample, self.job)
        r = copy.deepcopy(self.sample)
        r["missing"] = [i for i in r["truth"] if i not in r["missing"]]
        with self.assertRaisesRegex(ValueError, "Returned links"):
            verify.check_coverage(r, self.job)

    def test_same_visit_same_sampling_draw(self):
        first = bench.Replay(self.job)
        second = bench.Replay(self.job)
        # Direct requests at different positions may be reordered.
        pos = [{"site": i, "ask": []} for i in self.sample["truth"]]
        expected = first.take(pos[0], 0)
        second.take(pos[1], 0)
        self.assertEqual(expected, second.take(pos[0], 0))
        self.assertNotEqual(expected, second.take(pos[0], 1))

    def test_cost_signals_and_premature_claims(self):
        verify.validate_trial(self.sample, "auto", self.n, self.k)
        for key, other in (
            ("cost", 0.0),
            ("steps", 999),
            ("readings", 0),
            ("exact", True),
            ("confidence", 1),
        ):
            bad = copy.deepcopy(self.sample)
            bad["arms"]["auto"][key] = other
            with self.assertRaises(ValueError):
                verify.validate_trial(bad, "auto", self.n, self.k)
            self.assertEqual(trace_error(self.sample, bad), "auto." + key)

    def test_equal_cost_uses_all_direct_visits_including_repeats(self):
        trace = dict(
            planned=[-1, 2, 4, -2, 7, 7, 9],
            fieldVisits=[7, 7, 9],
            visits=5,
            fixedAt=[[7, 2], [9, 3]],
            recovered=2,
        )
        self.assertEqual(
            [selection_table.prefix(trace, [7, 9], x) for x in range(6)], [0, 0, 0, 0, 1, 2]
        )
        bad = copy.deepcopy(self.sample)
        bad["arms"]["hybrid"]["channelLedger"][0][-1] += 1
        with self.assertRaisesRegex(ValueError, "Equipment differs"):
            selection_table.compare([bad])

    def test_matched_empty_is_not_a_certificate(self):
        case = next(t for t in bench.trials(bench.DEVELOPMENT, 1) if t["j"] == 0 and t["pct"] == 0)
        r = bench.Replay(case).run()
        for a in bench.ARMS:
            g = grade([r], a)
            self.assertEqual((g["matched"], g["exact"], g["visits"], g["cost"]), (1, 0, 0, 0))

    def test_samples_are_chosen_from_the_design(self):
        for suite in bench.SUITES:
            jobs = bench.trials(bench.DEVELOPMENT, 1, False, suite)
            selected = [v for v in jobs if example(v)]
            self.assertEqual(len(selected), 4)
            self.assertEqual(sum(v["mode"] == "supply" for v in selected), 2)


if __name__ == "__main__":
    unittest.main()
