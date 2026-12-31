"""Check forcing accounting against known integrals and the actual native bridge."""
import math
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from forcing_audit import audit, linear_integral, native_component_input, parse_export, ramp_volume
from city_rain import simulate


def fixture(rate=37.2, tau=20.4):
    net = dict(
        m=2, n=1, a=np.array([0], dtype="i"), b=np.array([1], dtype="i"),
        sink=np.array([0, 1], dtype="u1"), links=np.array([0], dtype="i"),
        rate=np.array([rate, 0.0]), effective=np.array([1000.0, 0.0]),
        tau=np.array([tau, tau]), shaft=np.array([0.2, 0.2]),
        storage=np.array([0.1]), cap=np.array([1.0]),
    )
    code = "[OPTIONS]\nFLOW_UNITS CMS\n[INFLOWS]\n[TIMESERIES]\n"
    if rate > 1.2:
        scale = (rate - 1.2) * 1000 / 3600000
        code = "[OPTIONS]\nFLOW_UNITS CMS\n[INFLOWS]\nJ0 FLOW R FLOW 1 " + f"{scale:.9f}" + " 0\n[TIMESERIES]\n"
        code += "\n".join(f"R 00:{t // 60:02d} {1 - math.exp(-t / round(tau)):.8f}" for t in (0, 60, 120))
    return net, code


class ForcingAuditTests(unittest.TestCase):
    def test_discrete_ramp_matches_hand_computed_geometric_sum(self):
        # Half the unfilled ramp remains each step: volumes are 1 and 1.5 m³.
        self.assertAlmostEqual(float(ramp_volume(1, 2 / math.log(2), 4, discrete=True)), 2.5)

    def test_ramp_volume_agrees_with_native_ledger_at_every_frame(self):
        net, _ = fixture()
        _, _, ledger, _ = simulate(net, np.array([0.0]), {})
        for frame, time in enumerate(range(180, 1981, 60)):
            expected = float(ramp_volume(0.01, 20.4, time, discrete=True))
            self.assertAlmostEqual(ledger[frame, 0], expected, places=10)

    def test_linear_integral_clips_at_requested_horizon(self):
        self.assertEqual(linear_integral([(0, 0), (60, 1), (120, 1)], 90), 60)

    def test_native_component_excludes_unrelated_runoff(self):
        net, _ = fixture()
        net["m"] = 3
        for key in ("rate", "effective", "tau", "shaft", "sink"):
            net[key] = np.r_[net[key], net[key][0]].astype(net[key].dtype)
        value, error = native_component_input(net, np.array([0]), np.array([100.0]))
        self.assertAlmostEqual(value, float(ramp_volume(0.01, 20.4, 1980, discrete=True)), places=10)
        self.assertLessEqual(error, 1e-6)

    def test_export_parser_uses_scale_not_baseline(self):
        _, code = fixture()
        inflows, series = parse_export(code, 120)
        self.assertEqual(inflows[0], ("R", 0.01))
        self.assertGreater(linear_integral(series["R"], 120), 0)

    def test_decomposition_closes_and_dry_case_has_no_percentage(self):
        net, code = fixture()
        result = audit(net, [0, 1], code, 120)
        self.assertAlmostEqual(sum(result["differenceComponentsM3"].values()), result["exportedMinusNativeM3"], places=12)
        self.assertLess(result["differenceComponentsM3"]["discreteToContinuous"], 0)
        self.assertGreater(result["differenceComponentsM3"]["tauRounding"], 0)
        self.assertLess(result["differenceComponentsM3"]["linearSampling"], 0)
        net, code = fixture(rate=1.2)
        dry = audit(net, [0, 1], code, 120)
        self.assertEqual(dry["exportedM3"], 0)
        self.assertEqual(dry["nativeRepresentedM3"], 0)
        self.assertIsNone(dry["relativeDifferencePercent"])

    def test_unsupported_exports_are_rejected(self):
        _, code = fixture()
        for changed in (
            code.replace("CMS", "CFS"),
            code.replace("0.010000000 0", "0.010000000 1"),
            code.replace("[TIMESERIES]", "J0 FLOW R FLOW 1 0.010000000 0\n[TIMESERIES]"),
            code.replace("R 00:01", "R 01/01/2025 00:01"),
            code.replace("R 00:02", "R 00:01"),
            code.replace("[TIMESERIES]", "[UNSUPPORTED]"),
        ):
            with self.subTest(export=changed), self.assertRaises(ValueError):
                parse_export(changed, 120)

    def test_missing_node_and_changed_curve_are_not_silently_counted(self):
        net, code = fixture()
        for changed in (code.replace("J0 FLOW", "J1 FLOW"), code.replace("R 00:00 0.00000000", "R 00:00 0.10000000")):
            with self.subTest(export=changed), self.assertRaises(ValueError):
                audit(net, [0, 1], changed, 120)

    def test_invalid_ramps_and_uncovered_horizon_are_rejected(self):
        for rate, tau, time in ((-1, 20, 120), (1, 0, 120), (float("nan"), 20, 120), (1, 20, 121)):
            with self.subTest(rate=rate, tau=tau, time=time), self.assertRaises(ValueError):
                ramp_volume(rate, tau, time, discrete=True)
        with self.assertRaises(ValueError):
            linear_integral([(0, 0), (60, 1)], 120)


if __name__ == "__main__":
    unittest.main()
