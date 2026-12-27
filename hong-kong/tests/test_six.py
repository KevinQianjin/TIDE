"""v6 invariants for observation, acquisition, diagnosis and intervention."""

import inspect
import sys
import unittest
from types import SimpleNamespace

import numpy as np
from common import ROOT
from chamber import files
from challenge_sensor import JudgeDevice
from receipts import canonical, digest
from model_field import DRIVE, unpack_field
from six_probe import timing, response, program, surcharge, contrast
from six_field import ACTIVE, HEAD, clean, restrictions, wet, excite
from six_instrument import read_six
from six_match import supply_projection
from six_observer import Investigator
from six_priority import action_value, MAX_NEW, schedule
from six_rank import forward, priorities, weights
from six_plan import portfolio, compare
from blind_engine import ask, check_packet, reading_count, prediction
from blind_judge import score
from outlook_packet import measurements
from six_review import Review
from selection import MOBILE_LIMIT
from protocol import LOCAL_SIGMA, TIMES, MAXIMUM_VISITS

sys.path.insert(0, str(ROOT / "tools"))
from selection_bench import make_world
from six_bench import Match, jobs
from six_stats import interval, paired_bootstrap
from six_validate import restore_v5_shape, v5
from six_dispatch import choose
from city_map import arrays

NETWORKS = ("supply", "drain")


class TestConfidentiality(unittest.TestCase):
    def test_chamber_inputs_are_public(self):
        members = set(files("six"))
        self.assertEqual(len(members), len(list(files("six"))))
        forbidden = ["records/", "reports/", "web/", "ui/", "tools/", ".run/", ".work/"]
        self.assertFalse(any(k.startswith(tuple(forbidden)) for k in members))
        for name in (
            "six_instrument",
            "aftercare",
            "blind_room",
            "challenge_sensor",
            "blind_judge",
            "outlook_packet",
            "six_review",
            "six_plan",
            "judge_bridge",
            "weather",
        ):
            self.assertNotIn("app/" + name + ".py", members)
        for name in (
            "six_worker",
            "six_probe",
            "six_field",
            "six_rank",
            "six_observer",
            "six_priority",
        ):
            self.assertIn("app/" + name + ".py", members)
        observer = inspect.signature(Investigator)
        self.assertEqual(
            [k for k, x in observer.parameters.items() if x.default is inspect.Parameter.empty],
            ["mode"],
        )
        self.assertEqual(list(inspect.signature(Investigator.accept).parameters), ["self", "raw"])
        self.assertEqual(
            list(inspect.signature(measurements).parameters),
            ["mode", "hardware", "observations", "decisions", "sites"],
        )
        self.assertFalse(
            {"weather", "settings", "answer", "truth", "sites", "report", "work"}
            & inspect.signature(Review).parameters.keys()
        )

    def test_repeat_is_external_to_worker(self):
        from six_repeat import Repeat

        self.assertNotIn("app/six_repeat.py", set(files("six")))
        for mode in NETWORKS:
            for change in (False, True):
                ctl = Repeat(mode)
                a, b = [0] * 9, [0] * 9
                b[3] = 10000 if change else 1
                calls = []

                def submit(packet):
                    calls.append(packet)
                    return dict(
                        steps=1, seconds=10, channels=2, cost=7.2, sweeps=1, pending=dict(site=-2)
                    )

                port = SimpleNamespace(
                    report=dict(meters=2, steps=0, pending=dict(site=-1)), send_measurements=submit
                )
                first = ctl.advance(port, a)
                self.assertEqual(calls, [])
                self.assertEqual(first["pending"]["site"], -5)
                second = ctl.advance(port, b)
                self.assertEqual(calls, [b if change else a])
                self.assertEqual(second["steps"], 2)
                self.assertEqual(second["seconds"], 20)
                self.assertEqual(second["channels"], 4)
                self.assertEqual(second["cost"], 14.4)
                self.assertEqual(second["stability"]["threshold"], 6.7)
                self.assertEqual(second["stability"]["detected"], change)
                self.assertIsNone(ctl.first)

    def test_repeat_exhaustion_cannot_grant_a_visit(self):
        from six_repeat import Repeat

        ctl = Repeat("supply")
        ctl.test = {"detected": True}
        exits = []
        before = dict(steps=203, seconds=10, channels=2, cost=7.2, sweeps=1, pending=dict(site=7))
        port = SimpleNamespace(
            report=dict(meters=2),
            send_measurements=lambda _: before,
            close=lambda strict: exits.append(strict),
        )
        end = ctl.advance(port, [0] * 7)
        self.assertEqual((end["steps"], end["status"], end["pending"]), (204, "uncertain", None))
        self.assertEqual(exits, [True])

    def test_invalid_controls(self):
        mode = "supply"
        for args in ([False], [4, 4], [0], [16], "4", ["4"], [4.0]):
            with self.assertRaises(ValueError):
                program(dict(site=55, ask=args))
        for code in (1, 2, 3, 5):
            with self.assertRaises(ValueError):
                check_packet(mode, "adaptive", dict(site=55, ask=[code]), [0] * 7, selection="six")
        for incoming in ([1] * 6, [2] * 8, [True] * 7, [-10001] * 7, [0.0] * 7, {"weather": 195}):
            with self.assertRaises(ValueError):
                check_packet(mode, "adaptive", dict(site=110, ask=[4]), incoming, selection="six")
        with self.assertRaises(ValueError):
            check_packet(mode, "adaptive", dict(site=ACTIVE, ask=[21]), [0] * 12, selection=True)

    def test_unavailable_world(self):
        for mode in NETWORKS:
            a = Investigator(mode)
            b = Investigator(mode)
            self.assertEqual(canonical(a.report()), canonical(b.report()))
            self.assertEqual(ask(a.report()), dict(site=-1, ask=[]))
            a.accept([])
            self.assertIsNone(a.pending)
            pred = prediction(a.report(), 0, 0, {})
            self.assertEqual((pred["status"], pred["sites"], pred["visits"]), ("uncertain", [], 0))
            grade = score(mode, pred, dict(sites=[]))
            self.assertTrue(grade["matched"])
            self.assertFalse(grade["exact"])
            with self.assertRaises(ValueError):
                measurements(mode, "adaptive", [dict(values=[])], [], [])
            with self.assertRaises(ValueError):
                a.accept([0])

    def test_equal_packets_equal_paths(self):
        for mode in NETWORKS:
            s = make_world(mode, 1785341335, 3)
            meter = JudgeDevice(mode, s, digest("custody-fixture-" + mode), "adaptive", 37, 150)
            left = Investigator(mode)
            right = Investigator(mode)
            count = 0
            saw_panel = False
            while left.pending:
                stage = left.report()
                self.assertEqual(canonical(stage), canonical(right.report()))
                q = ask(stage)
                if q["site"] == ACTIVE:
                    saw_panel = True
                    self.assertTrue(np.all(left.selector.live[q["ask"]]))
                raw = read_six(meter, q, count)
                check_packet(mode, "adaptive", q, raw, selection="six")
                self.assertEqual(canonical(left.accept(raw)), canonical(right.accept(raw.copy())))
                count += 1
            self.assertTrue(saw_panel)
            self.assertIsNone(left.report()["confidence"])
            self.assertLessEqual(count, 204)


class TestInstrument(unittest.TestCase):
    def test_clock_limits(self):
        np.testing.assert_array_equal(timing(0), TIMES)
        np.testing.assert_array_equal(timing(4), [8, 9, 10])
        self.assertEqual(surcharge(4), (0, 0.0))
        self.assertEqual(surcharge(0), (0, 0.0))
        self.assertGreater(surcharge(3)[0], 0)
        self.assertGreater(surcharge(5)[1], 0)
        self.assertEqual(LOCAL_SIGMA, 3.2)
        self.assertEqual(MAXIMUM_VISITS, 3)
        self.assertEqual(MAX_NEW, MOBILE_LIMIT)
        self.assertEqual(MOBILE_LIMIT, 24)
        self.assertGreater(
            np.linalg.norm(response(1.0, 1.0, 4)), np.linalg.norm(response(1.0, 1.0, 0))
        )

    def test_same_noise_no_free_samples(self):
        for mode in NETWORKS:
            world = make_world(mode, 1785341335, 5)
            dev = JudgeDevice(mode, world, digest("clocks-" + mode), "adaptive", 100, 200)
            q = dict(site=next(i for i in range(64) if not dev.plant.imbalance[i]), ask=[])
            for j in (0, 1, 2):
                usual = dev.read(q, j)
                self.assertEqual(usual, read_six(dev, q, j))
                self.assertEqual(usual, read_six(dev, dict(q, ask=[4]), j))
                self.assertEqual(len(usual), 7 if mode == "supply" else 10)
            q["site"] = world["sites"][0][0]
            for j in (0, 1, 2):
                self.assertEqual(dev.read(q, j)[3:], read_six(dev, dict(q, ask=[4]), j)[3:])

    def test_matched_filter_is_joint(self):
        signal = [(c, response(0.8, 1, c)) for c in (0, 4, 4)]
        expected = np.linalg.norm(np.concatenate([s for _, s in signal]))
        z, limit = contrast(0.8, 2.0, signal)
        self.assertAlmostEqual(z, expected / (2 * LOCAL_SIGMA))
        self.assertLessEqual(limit, 3.0)
        self.assertAlmostEqual(contrast(0.8, 1.0, signal)[0], 2 * z)

    def test_buffered_values_not_billed(self):
        for mode in NETWORKS:
            world = make_world(mode, 1785341335, 3)
            device = JudgeDevice(mode, world, digest("buffered-" + mode), "adaptive", 100, 150)
            req = dict(site=ACTIVE, ask=list(range(240)))
            values = read_six(device, req, 5)
            ids, lag, grade, obs, env = unpack_field(mode, req["ask"], values)
            self.assertTrue(np.any(lag))
            self.assertEqual(
                reading_count(mode, ACTIVE, values), int(3 * len(ids) + 2 * (3 - lag).sum())
            )
            self.assertEqual(values, read_six(device, req, 19))
            with self.assertRaises(ValueError):
                read_six(device, dict(site=ACTIVE, ask=[0, 1, 1]), 0)
            with self.assertRaises(ValueError):
                read_six(device, dict(site=ACTIVE, ask=[-1]), 0)
            masked = JudgeDevice(mode, world, digest("absent-" + mode), "adaptive", 1, 100)
            with self.assertRaises(ValueError):
                read_six(masked, req, 0)

    def test_pressure_schedule_and_projection(self):
        self.assertAlmostEqual(float(HEAD @ HEAD), float(DRIVE @ DRIVE))
        np.testing.assert_array_equal(np.sort(HEAD), np.sort(DRIVE))
        weights, _ = supply_projection()
        for delay in range(3):
            transformed = HEAD[np.maximum(np.arange(3) - delay, 0)]
            self.assertAlmostEqual(float(weights[delay] @ transformed), 1.0)
        sites = np.asarray([3, 17])
        rows = np.asarray([5, 14, 83])
        whole = excite("supply", sites, [53, 14], rows)
        a = excite("supply", sites[:1], [53], rows)
        b = excite("supply", sites[1:], [14], rows)
        np.testing.assert_allclose(whole, a + b, atol=1e-9)

    def test_restriction_conserves_nodes(self):
        p = wet()
        rows = np.arange(0, len(p["a"]), 83)
        head = clean(rows)
        self.assertLessEqual(abs(head).max(), 1.2000001)
        np.testing.assert_allclose(head[:, 0], -head[:, 1], atol=1e-11)
        np.testing.assert_allclose(head[:, 0], head[:, 2], atol=1e-11)
        x, y = p["a"], p["b"]
        g = p["conduct"]
        for t in range(3):
            flux = g * (head[x, t] - head[y, t])
            cmd = (
                np.bincount(x, flux, minlength=len(head))
                - np.bincount(y, flux, minlength=len(head))
                + head[:, t] * p["reserve"]
            )
            self.assertLess((abs(cmd) - p["drive"]).max(), 1.0e-8)
            silent = np.ones(len(head), bool)
            silent[x[rows]] = silent[y[rows]] = False
            self.assertLess(abs(cmd[silent]).max(), 1.0e-8)
        nochange = restrictions(head, [], [], rows)
        self.assertFalse(np.any(nochange))
        local = restrictions(head, [6, 44], [12.0, 100.0], rows)
        np.testing.assert_allclose(
            local, restrictions(head, [44, 6], [100.0, 12.0], rows), atol=1.0e-7
        )
        for levels in ([3.0, 0.0], [101.0, 2.0], [np.nan, 2.0]):
            with self.assertRaises(ValueError):
                restrictions(head, [25, 26], levels, rows)


class TestPolicy(unittest.TestCase):
    def test_no_control_from_training_metadata(self):
        v = np.random.default_rng(33)
        x = v.normal(size=(5, 28)).astype("f4")
        tokens = v.normal(size=(5, 4, 3, 12)).astype("f4")
        tokens[..., 11] = 1
        tokens[:, 2, :, 11] = 0
        mask = tokens.copy()
        mask[:, 2, :, :11] = -30.0
        for mode in NETWORKS:
            w = weights(mode)
            self.assertTrue(all(not z.flags.writeable for z in w.values()))
            out, gates = forward(x, tokens, w)
            changed, g = forward(x, mask, w)
            np.testing.assert_allclose(gates.sum(1), 1.0, atol=1e-6)
            np.testing.assert_allclose(gates, g, atol=1e-7)
            np.testing.assert_allclose(out, changed, atol=1e-6)
            p, _, _, _ = priorities(mode, x, tokens)
            perm = [4, 2, 3, 1, 0]
            q, _, _, _ = priorities(mode, x[perm], tokens[perm])
            np.testing.assert_allclose(p[perm], q, atol=1e-6)
            with self.assertRaises(ValueError):
                forward(x, tokens[:, :, :2], w)

    def test_value_limits(self):
        for mode in NETWORKS:
            t, p, late = schedule(mode)
            self.assertTrue(0 < t < 1)
            self.assertAlmostEqual(action_value(0.5, 9.0, 0, p, late), 0.5)
            self.assertLessEqual(action_value(0.5, 9.0, 12, p, late), 0.5)
            self.assertGreaterEqual(
                action_value(0.5, 7.0, 0, p, late), action_value(0.5, 2.0, 0, p, late)
            )

    def test_prefix_pricing(self):
        # Refusing the first opportunity must make the later hit unreachable.
        rows = [
            dict(
                case=0,
                unobserved=2,
                decisions=[
                    [0.12, 10.0, 0, 3, 1, 0],
                    [0.0003, 4.0, 3, 1, 0, 0],
                    [0.90, 5.0, 4, 1, 1, 0],
                ],
            )
        ]
        score = choose(rows)
        self.assertTrue(all(x["hits"] < 2 for x in score["frontier"]))
        self.assertEqual(score["selected"]["calls"], 3)
        self.assertEqual(score["selected"]["hits"], 1)
        rows[0]["decisions"][1][2] = 2
        with self.assertRaises(ValueError):
            choose(rows)

    def test_equal_price_and_no_relaxed_grade(self):
        for mode in NETWORKS:
            case = next(
                q
                for q in jobs("network", 1785341335, 1)
                if q["mode"] == mode and q["j"] == 4 and q["pct"] == 37
            )
            rec = Match(case, "network").paired(("v5", "v6"))
            n, k = len(arrays(mode)["a"]), len(arrays(mode + "_survey")["pairs"])
            live = v5.responding(case, rec["responders"])
            control = restore_v5_shape(rec, "v5", n, k, live)
            test = restore_v5_shape(rec, "v6", n, k, live)
            self.assertEqual(control["channelLedger"], test["channelLedger"])
            self.assertEqual(test["channels"], control["channels"])
            self.assertEqual(test["cost"], round(3.6 * test["channels"] + 4.6 * test["visits"], 2))
            self.assertLessEqual(test["steps"], 204)
            self.assertFalse(test["exact"])
            self.assertEqual(test["plan"].count(ACTIVE), 1)
            rec["arms"]["v6"]["decision"]["readings"] += 1
            with self.assertRaises(ValueError):
                restore_v5_shape(rec, "v6", n, k, live)

    def test_strong_noise_and_empty(self):
        cases = jobs("stress", 1785341335, 1)
        for mode in NETWORKS:
            for count in [0, 3]:
                case = next(
                    q for q in cases if q["mode"] == mode and q["j"] == count and q["noise"] == 200
                )
                result = Match(case, "stress").fit("v6")
                self.assertIn(result["status"], ("located", "clear", "uncertain"))
                self.assertLessEqual(result["maxVisits"], 3)
                self.assertEqual(result["mobile"], 0)
                self.assertNotIn(ACTIVE, result["plan"])
                self.assertFalse(result["false"])
                self.assertTrue(all(z >= 4.75 for _, z in result["signal"]))
                if result["exact"]:
                    self.assertGreaterEqual(result["confidence"], 0.95)
                    self.assertLessEqual(result["omitted"], 0.005)
                    self.assertEqual(result["hits"], count)
                else:
                    self.assertTrue(result["reasons"])


class TestPlans(unittest.TestCase):
    def test_intervention_order(self):
        report = dict(
            points=[0, 1, 2, 3],
            status="located",
            evidence=[dict(i=i, mu=10 + 20 * i, hi=11 + 20 * i, positive=True) for i in range(4)],
        )
        level = np.array([10.0, 30.0, 50.0, 70.0])
        x = np.zeros((31, 6, 4))
        x[:, 2, :] = [1.0, 12.0, 4.0, 8.0]
        x[:, 3, :] = [0.0, 0.8, 0.02, 0.35]
        truth = dict(arrays=x)
        for mode in NETWORKS:
            plans = portfolio(mode, report, level, truth)
            self.assertEqual(plans[0]["work"], [1, 3])
            if mode == "drain":
                self.assertEqual(plans[1]["heavy"], [3])
            self.assertFalse(portfolio(mode, dict(report, status="uncertain"), level, truth))
            self.assertFalse(portfolio(mode, dict(report, points=[2]), level, truth))
            self.assertEqual(report["points"], [0, 1, 2, 3])
        np.testing.assert_array_equal(level, [10.0, 30.0, 50.0, 70.0])

    def test_intervention_competes_with_wait(self):
        x = np.zeros((31, 6, 4))

        def action(i, score):
            return dict(
                id=i,
                metrics=dict(volume=20.0, loss=12.0),
                score=score,
                delay=3,
                cost=4,
                work=[1] if i != "wait" else [],
            )

        plan = SimpleNamespace(
            mode="supply",
            report=dict(points=[1, 3]),
            choices=[action("wait", 100.0), action("priority", 130.0)],
            evolution=None,
            results={"wait": dict(arrays=x)},
            world=[np.array([0.0, 45.0, 0.0, 36.0])],
            provisional=True,
        )
        advice = compare(plan)
        self.assertTrue(advice["monitor"] and advice["conditional"])
        self.assertLess(advice["advantage"], 0)
        plan.choices[1]["score"] = 90.0
        self.assertFalse(compare(plan)["monitor"])
        risky = np.array([[[0.0, 0.0, 50.0], [0.0, 0.0, 100.0]]])
        plan.evolution = dict(
            times=[30, 120], plans=dict(wait=dict(impact=risky * 0), priority=dict(impact=risky))
        )
        self.assertTrue(compare(plan)["monitor"])

    def test_separate_case_and_point_bands(self):
        from six_stats import by_severity, split_min

        row = dict(
            truth=[1, 2, 3, 4, 5],
            levels=[4, 9, 14, 34, 100],
            missing=[1, 5],
            arms={"v6": dict(detected=[1, 2, 4, 99])},
        )
        self.assertEqual(split_min(row), "1-4")
        bands = by_severity([row], "v6")
        self.assertEqual([q["hits"] for q in bands.values()], [1, 1, 0, 1, 0])
        self.assertEqual([q["hiddenRecall"] for q in bands.values()], [1.0, None, None, None, 0.0])

    def test_intervals_use_whole_cases(self):
        self.assertGreater(interval(512, 512)[0], 0.99)
        self.assertLess(interval(10, 10)[0], 0.9)
        self.assertIsNone(interval(0, 0))

        def result(v):
            return dict(
                hits=v,
                recovered=v,
                false=0,
                visits=3,
                mobile=2,
                steps=5,
                cost=40.0,
                seconds=120,
                matched=False,
                foundAt=[[2, 300]] if v else [],
            )

        fixture = [
            dict(
                mode="supply",
                pct=30,
                truth=[300, 301],
                missing=[300],
                arms=dict(v5=result(0), v6=result(1)),
            )
            for _ in range(5)
        ]
        d = paired_bootstrap(fixture, "supply", "v5", "v6")
        self.assertEqual(d["recall"]["effect"], 0.5)
        self.assertEqual(d["hiddenRecall"]["paired95"], [1.0, 1.0])
        self.assertEqual(d["hidden@1"]["effect"], 0.0)
        self.assertEqual(d["hidden@2"]["effect"], 1.0)


if __name__ == "__main__":
    unittest.main()
