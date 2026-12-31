"""A reproducer must verify its actual clock, not silently overshoot its horizon."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from swmm_case import run_at_horizon, step_count, END, CLOCK_TOLERANCE
from constant_hydraulics import deck


class SwmmCaseClockTests(unittest.TestCase):
    def test_steps_must_hit_the_horizon_exactly(self):
        for step, ticks in ((0.5, 3960), (0.25, 7920), (0.125, 15840), (0.3, 6600)):
            self.assertEqual(step_count(step), ticks)
        for step in (0.35, 0, 0.00015, float("nan"), float("inf")):
            with self.subTest(step=step), self.assertRaises(ValueError):
                step_count(step)

    def test_035_rejected_before_opening_the_engine(self):
        with patch("swmm_case.library") as engine:
            with self.assertRaisesRegex(ValueError, "divide"):
                run_at_horizon("", 0.35)
            engine.assert_not_called()

    def test_observed_end_time_is_returned_for_real_decimal_step(self):
        code = deck(0.001, False, 0.5).replace("ROUTING_STEP 0.5", "ROUTING_STEP 0.3")
        error, ticks, warnings, report, observed = run_at_horizon(code, 0.3)
        self.assertLess(abs(error), 0.1)
        self.assertEqual(ticks, 6600)
        self.assertLessEqual(abs(observed - END), CLOCK_TOLERANCE)
        self.assertIn("Flow Routing Continuity", report)

    def test_wrong_observed_clock_rejected_and_engine_reused(self):
        code = deck(0.001, False, 0.5)
        with self.assertRaisesRegex(ValueError, "simulation time"):
            run_at_horizon(code, 0.25)
        _, ticks, _, _, observed = run_at_horizon(code, 0.5)
        self.assertEqual(ticks, 3960)
        self.assertLessEqual(abs(observed - END), CLOCK_TOLERANCE)


if __name__ == "__main__":
    unittest.main()
