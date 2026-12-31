"""Small independent examples for the post hoc spatial and signal checks."""

from copy import deepcopy
import sys
import unittest
from unittest.mock import patch

import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import offline_audit
import sensitivity


class ObservabilityTests(unittest.TestCase):
    def setUp(self):
        # Empty rows at the beginning, in the middle and at the end.
        # Edges 1 -- 2 -- 4 are connected. Only 1 actually responds.
        self.net = dict(edgePtr=np.array([0, 0, 1, 3, 3, 4, 4]), edgeIdx=np.array([2, 1, 4, 2]))
        self.live = np.array([False, True, False, False, False, False])
        self.row = dict(
            suite="network",
            mode="drain",
            pct=25,
            truth=[1, 2, 4, 3],
            missing=[2, 4, 3],
            levels=[1, 5, 10, 4],
            arms=dict(
                auto=dict(
                    spatial=2,
                    hits=2,
                    recovered=1,
                    detected=[1, 2],
                    planned=[-1, 1, 2, 2, 3],
                    fieldVisits=[2, 2, 3],
                )
            ),
        )

    def test_immediate_neighbours_only_and_no_double_count_of_repeats(self):
        metric = offline_audit.Coverage()
        with patch.object(offline_audit, "graph", return_value=self.net):
            metric.add(self.row, self.live)
        record = metric.results["drain"]["network"]
        self.assertEqual(record["all"], dict(faults=4, visited=3, hits=2))
        cells = record["bySignal"]
        self.assertEqual(cells["live"]["1-4"]["hits"], 1)
        self.assertEqual(cells["silent-adjacent"]["5-9"], dict(faults=1, visited=1, hits=1))
        self.assertEqual(cells["silent-far"]["all"], dict(faults=2, visited=1, hits=0))
        self.assertEqual(cells["silent-far"]["10-100"]["visited"], 0)

    def test_overstated_coverage_and_unpaid_recovery_fail_the_audit(self):
        for key, value in (("spatial", 3), ("fieldVisits", [3])):
            with self.subTest(field=key), patch.object(offline_audit, "graph", return_value=self.net):
                case = deepcopy(self.row)
                case["arms"]["auto"][key] = value
                with self.assertRaises(ValueError):
                    offline_audit.Coverage().add(case, self.live)

    def test_white_noise_transform_includes_shared_error_and_drift(self):
        # Build the linear noise map from independent draws directly.
        A = np.array([[0.42, 0, 0.77, 0, 0], [0.42, 0.21, 0, 0.77, 0], [0.42, 0.42, 0, 0, 0.77]])
        A *= np.array([1.0, 1.08, 1.16])[:, None]
        v = sensitivity.whitening() @ A
        np.testing.assert_allclose(v @ v.T, np.eye(3), atol=1e-12)

    def test_sensitivity_removes_both_links_of_the_missing_station(self):
        stations = np.array([0, 1, 1, 2])

        def pulse(mode, sites, severity, ids):
            self.assertEqual((mode, sites, severity), ("drain", [1], [4]))
            np.testing.assert_array_equal(ids, [0, 3])
            signal = np.zeros((2, 3, 2))
            signal[0, :, 0] = np.array([2.0, 2.0, 2.0])
            return signal

        with (
            patch.object(sensitivity, "response", side_effect=pulse),
            patch.object(sensitivity, "public_data", return_value={"noise": np.full((4, 2), 2.0)}),
        ):
            z = sensitivity.direct(1, 4, stations)
        self.assertAlmostEqual(z, float(np.linalg.norm(sensitivity.whitening() @ np.ones(3))))


if __name__ == "__main__":
    unittest.main()
