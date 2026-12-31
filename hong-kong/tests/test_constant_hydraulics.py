"""Controlled inputs must be checked before interpreting solver differences."""
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from constant_hydraulics import deck, fixture, native_run, swmm_run, END, INPUT_TOLERANCE


class ConstantHydraulicsTests(unittest.TestCase):
    def test_native_constant_blocked_control_has_known_water_budget(self):
        net, levels, q = fixture(0.001, True)
        self.assertEqual(float(np.exp(-2 / net["tau"])[0]), 0)
        result = native_run(net, levels, q)
        self.assertAlmostEqual(result["inputM3"], q * END, places=10)
        self.assertAlmostEqual(result["storedM3"], 1.35, places=10)
        self.assertAlmostEqual(result["spillM3"], q * END - 1.35, places=10)
        self.assertEqual(result["outletM3"], 0)

    def test_real_swmm_open_control_has_matching_history_and_no_spill(self):
        net, level, q = fixture(0.001)
        native = native_run(net, level, q)
        swmm, trace, report = swmm_run(deck(q, False, 0.5), q, 0.5)
        self.assertEqual(len(trace), round(END / 0.5))
        self.assertEqual(trace[0][0], 0.5)
        self.assertEqual(trace[-1][0], END)
        self.assertTrue(all(abs(row[1] - q) <= INPUT_TOLERANCE for row in trace))
        self.assertLessEqual(abs(swmm["sampledInputM3"] - native["inputM3"]), INPUT_TOLERANCE)
        self.assertEqual(native["spillM3"], 0)
        self.assertEqual(swmm["rightEndpointSampledSpillM3"], 0)
        self.assertTrue(swmm["passedContinuity"])
        self.assertIn("Flow Routing Continuity", report)

    def test_input_mismatch_is_rejected_and_engine_is_reusable(self):
        with self.assertRaisesRegex(ValueError, "input does not match"):
            swmm_run(deck(0.002, False, 0.5), 0.001, 0.5)
        dry, _, _ = swmm_run(deck(0.0, False, 0.5), 0.0, 0.5)
        self.assertEqual(dry["sampledInputM3"], 0)
        self.assertEqual(dry["rightEndpointSampledSpillM3"], 0)

    def test_open_failure_closes_the_engine_for_the_next_control(self):
        with self.assertRaises(RuntimeError):
            swmm_run("[OPTIONS]\nFLOW_UNITS INVALID\n", 0.001, 0.5)
        result, _, _ = swmm_run(deck(0.001, False, 0.5), 0.001, 0.5)
        self.assertTrue(result["passedContinuity"])

    def test_invalid_forcing_or_steps_are_rejected(self):
        for q in (-1, float("nan"), float("inf")):
            with self.subTest(q=q), self.assertRaises(ValueError):
                fixture(q)
            with self.subTest(q=q), self.assertRaises(ValueError):
                deck(q, False, 0.5)
        with self.assertRaises(ValueError):
            deck(0.001, False, 0)
        with self.assertRaises(ValueError):
            swmm_run("", 0.001, 0)


if __name__ == "__main__":
    unittest.main()
