"""Public observation equivalence and coverage regression on the exported HK geometry."""

import unittest
from copy import deepcopy

import numpy as np

from blind_judge import check_truth, score, annotate_coverage
from challenge_sensor import JudgeDevice, noise_factor, stations
from city_map import catalogue, arrays, degrees, east, lateral
from city_observer import screen
from protocol import PAIRED_SIGMA
from receipts import canonical, digest
from station_feed import Standard, stress_bound

SALT = "175ccbb2" * 8


def pin(mode, i, loss):
    link = catalogue(mode)["links"][i]
    _, _, foot = lateral(mode, i, east([link["x"], link["y"]]))
    x, y = degrees(foot)
    return [int(i), loss, round(x * 1e7), round(y * 1e7)]


def example(mode, available):
    pairs = arrays(mode + "_survey")["pairs"]
    ids = stations(SALT, len(pairs), available)
    ok = np.zeros(len(pairs), bool)
    ok[ids] = True
    links = catalogue(mode)["links"]

    def first(want):
        return next(int(a) for a in pairs[ok == want, 0] if links[a]["k"] not in ("tie", "reservoir"))

    seen, lost = first(True), first(False)
    scene = dict(weather=100, cells=[], sites=[pin(mode, seen, 56)])
    second = deepcopy(scene)
    second["sites"].append(pin(mode, lost, 95))
    return scene, second


class StationNoise(unittest.TestCase):
    def test_only_three_integer_multipliers(self):
        self.assertEqual([noise_factor(p) for p in (100, 150, 200)], [1, 1.5, 2])
        for n in (-1, True, False, None, 0, 99, 101, 100.0, "150", 250):
            with self.assertRaises(ValueError):
                noise_factor(n)

    def test_a_seal_commits_to_noise_and_controls_reject_it(self):
        first = dict(
            room="2" * 32,
            mode="supply",
            salt=SALT,
            v=1,
            exp="normal",
            b=None,
            a=dict(sites=[], weather=100, cells=[]),
            available=90,
            noisePct=150,
        )
        seal = digest(canonical(first))

        def check(d, h):
            return check_truth(
                d["room"], "supply", "adaptive", dict(first=d, second=None), h, None, None, False
            )

        self.assertEqual(check(first, seal), "normal")
        with self.assertRaises(ValueError):
            check(dict(first, noisePct=200), seal)
        for update in (
            dict(noisePct=175),
            dict(available=0),
            dict(exp="swap", available=100, b=first["a"]),
        ):
            changed = dict(first, **update)
            with self.assertRaises(ValueError):
                check(changed, digest(canonical(changed)))

    def test_noisy_bound_includes_original_six_channel_case(self):
        model = Standard("supply")
        x = model.coeff[:128]
        y = np.random.default_rng(3251).standard_normal((128, 2, 3)) * 3.9
        base = screen(x, y)
        generalized = stress_bound(x, y, PAIRED_SIGMA)
        np.testing.assert_allclose(generalized, base, rtol=1e-12, atol=1e-20)

    def test_readings_determine_calibration_without_an_option_argument(self):
        for mode in ("supply", "drain"):
            scene, _ = example(mode, 37)
            for pct, factor in ((1, 100), (37, 150), (99, 200), (100, 100)):
                instrument = JudgeDevice(mode, scene, SALT, "adaptive", pct, factor)
                raw = instrument.read(dict(site=-1, ask=[]), 0)
                observer = Standard(mode)
                row = observer.accept(raw)
                self.assertEqual(observer.factor, factor / 100)
                self.assertNotIn("noisePct", row)
                self.assertEqual(row["pending"]["site"], -2)
                if pct < 100:
                    self.assertTrue(set(row["ask"]).issubset(set(instrument.online)))
                    self.assertIsNone(row["confidence"])
                    self.assertIsNone(row["omitted"])

    def test_offline_fault_cannot_change_a_single_observation(self):
        for mode in ("supply", "drain"):
            left, right = example(mode, 99)
            a, b = [JudgeDevice(mode, world, SALT, "adaptive", 99, 100) for world in (left, right)]
            model = Standard(mode)
            state = model.report()
            obs = []
            for j in range(204):
                if not state["pending"]:
                    break
                req = dict(site=state["pending"]["site"], ask=state.get("ask", []))
                packet = a.read(req, j)
                self.assertEqual(packet, b.read(req, j))
                if not j:
                    obs.append({"values": packet})
                state = model.accept(packet)
            self.assertIsNone(state["pending"])
            self.assertEqual(state["status"], "partial")
            self.assertEqual(state["points"], [left["sites"][0][0]])
            self.assertGreater(state["unknown"], 0)
            v = dict(
                status=state["status"],
                readings=len(obs[0]["values"]),
                available=state["available"],
                unknown=state["unknown"],
                sites=[
                    dict(i=e["i"], point=e["point"], level=e["mu"])
                    for e in state["evidence"]
                    if e.get("positive") and e.get("visits")
                ],
            )
            for world, missed in ((left, 0), (right, 1)):
                result = score(mode, v, world)
                annotate_coverage(mode, result, obs, v)
                self.assertEqual(result["matched"], not missed)
                self.assertFalse(result["exact"])
                self.assertEqual(result["offlineMisses"], missed)
                self.assertEqual(result["missed"], missed)
                self.assertEqual(result["hits"], 1)
                self.assertEqual(result["false"], 0)
                self.assertTrue(all(q["observed"] == (q["status"] == "hit") for q in result["rows"]))

    def test_reinspection_keeps_station_mask_and_factor_but_draws_fresh_noise(self):
        world, _ = example("supply", 37)
        a = JudgeDevice("supply", world, SALT, "adaptive", 37, 200)
        b = JudgeDevice.from_plant(a.plant, a.online, "d" * 64, 200)
        self.assertEqual(a.factor, b.factor)
        self.assertTrue(np.array_equal(a.online, b.online))
        request = dict(site=world["sites"][0][0], ask=[])
        self.assertNotEqual(a.read(request, 0), b.read(request, 0))


if __name__ == "__main__":
    unittest.main()
