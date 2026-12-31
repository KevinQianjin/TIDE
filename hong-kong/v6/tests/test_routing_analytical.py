"""Closed-form checks of the released native routing kernel via its public bridge.

These isolate numerical water accounting and intervention timing. They are not
an independent hydraulic model or evidence of real-world flood-depth accuracy.
"""

import unittest
import numpy as np
from city_rain import simulate


def reach(rate=37.2, capacity=1.0):
    """1000 m² catchment, 20 s runoff ramp, one reach and one terminal sink.

    At 37.2 mm/h, subtracting the model's 1.2 mm/h loss leaves 36 mm/h,
    or exactly 0.01 m³/s. At the default capacity, the two-second transport
    floor empties the reach on the next step. The 0.2 m³ shaft makes blocked
    storage independently known.
    """
    return dict(
        m=2, n=1, a=np.array([0], dtype="i"), b=np.array([1], dtype="i"),
        sink=np.array([0, 1], dtype="u1"), links=np.array([0], dtype="i"),
        rate=np.array([rate, 0.0]), effective=np.array([1000.0, 0.0]),
        tau=np.array([20.0, 20.0]), shaft=np.array([0.2, 0.2]),
        storage=np.array([0.1]), cap=np.array([capacity]),
    )


TIMES = np.arange(180, 1981, 60)


def incoming(seconds):
    # Sum the geometric runoff ramp analytically, rather than time-stepping
    # another copy of the routing algorithm. Values are cumulative m³.
    f = np.exp(-2.0 / 20.0)
    steps = np.asarray(seconds) / 2
    return 0.02 * (steps - f * (1 - f ** steps) / (1 - f))


class AnalyticalRoutingTests(unittest.TestCase):
    def assert_budget(self, ledger):
        self.assertTrue(np.isfinite(ledger).all())
        self.assertTrue((ledger >= 0).all())
        np.testing.assert_allclose(ledger[:, 0], ledger[:, 1:].sum(axis=1), atol=1e-11, rtol=0)

    def test_rain_units_and_open_terminal_reach(self):
        spill, state, ledger, error = simulate(reach(), np.array([0.0]), {})
        total = incoming(TIMES)
        last_step = 0.02 * (1 - np.exp(-TIMES / 20.0))
        np.testing.assert_allclose(ledger[:, 0], total, atol=1e-11, rtol=0)
        np.testing.assert_allclose(ledger[:, 2], last_step, atol=1e-11, rtol=0)
        np.testing.assert_allclose(ledger[:, 1], total - last_step, atol=1e-11, rtol=0)
        self.assertEqual(float(spill.sum()), 0)
        self.assertTrue((state[:, 1] > 0).all())
        self.assertLessEqual(error, 1e-6)
        self.assert_budget(ledger)

    def test_complete_blockage_stores_shaft_then_spills(self):
        spill, state, ledger, _ = simulate(reach(), np.array([100.0]), {})
        total = incoming(TIMES)
        np.testing.assert_allclose(ledger[:, 0], total, atol=1e-11, rtol=0)
        np.testing.assert_allclose(ledger[:, 2], 0.2, atol=1e-11, rtol=0)
        np.testing.assert_allclose(ledger[:, 3], total - 0.2, atol=1e-11, rtol=0)
        self.assertEqual(float(ledger[:, 1].sum()), 0)
        self.assertEqual(float(state[:, 1].sum()), 0)
        self.assertAlmostEqual(float(spill.sum()), float(total[-1] - 0.2), places=10)
        self.assert_budget(ledger)

    def test_reopening_respects_delay_and_conserves_ponded_water(self):
        # One minute after the three-minute warm-up: effective strictly after 240 s.
        action = dict(work=True, delay=1, after=np.array([0.0]))
        _, _, ledger, _ = simulate(reach(), np.array([100.0]), action)
        np.testing.assert_array_equal(ledger[TIMES <= 240, 1], 0)
        self.assertTrue((ledger[TIMES > 240, 1] > 0).all())
        np.testing.assert_allclose(ledger[TIMES >= 240, 3], incoming(240) - 0.2, atol=1e-11, rtol=0)
        np.testing.assert_allclose(ledger[:, 0], incoming(TIMES), atol=1e-11, rtol=0)
        self.assert_budget(ledger)

    def test_closure_releases_water_already_in_reach(self):
        # Closing the inlet cannot delete water already in transit downstream.
        action = dict(work=True, delay=1, after=np.array([100.0]))
        _, _, ledger, _ = simulate(reach(capacity=0.005), np.array([0.0]), action)
        before = int(np.flatnonzero(TIMES == 240)[0])
        # 0.005 m³/s through 0.1 m³ storage releases 10% per two-second step.
        # With its inlet closed, the pre-existing reach water decays geometrically.
        volume = ledger[before, 2] - 0.2
        self.assertGreater(volume, 0)
        remaining = volume * 0.9 ** ((TIMES[TIMES > 240] - 240) / 2)
        np.testing.assert_allclose(ledger[TIMES > 240, 1], ledger[before, 1] + volume - remaining, atol=1e-11, rtol=0)
        np.testing.assert_allclose(ledger[TIMES > 240, 2], 0.2 + remaining, atol=1e-11, rtol=0)
        self.assert_budget(ledger)

    def test_dry_and_loss_threshold_do_not_create_water(self):
        for rain in (0.0, 1.0, 1.2):
            with self.subTest(rain=rain):
                spill, state, ledger, error = simulate(reach(rate=rain), np.array([100.0]), {})
                for values in (spill, state, ledger):
                    np.testing.assert_array_equal(values, 0)
                self.assertEqual(error, 0)


if __name__ == "__main__":
    unittest.main()
