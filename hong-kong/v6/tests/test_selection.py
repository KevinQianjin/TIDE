"""Independent invariants for packet-only routing and paid visits."""

import ast
import unittest
from collections import Counter
import numpy as np
from autonomous import Autonomous, MobileCheck
from blind_engine import ask, check_packet, LIMIT, prediction, reading_count
from challenge_sensor import JudgeDevice, stations
from chamber import files, fingerprint, SELECTION_MODULES
from city_map import catalogue, lateral, degrees, east
from city_meter import design, COST_STATION, direct
from city_observer import PRIOR
from common import ROOT
from field_design import eligible
from field_match import innovations
from fused_rank import evaluate
from model_field import FIELD, MAX_FIELD, DRIVE, unpack_field
from model_instrument import field_packet, read_device
from receipts import digest, canonical
from route_value import VISIT
from selection import Selector, MOBILE_LIMIT
from station_feed import Standard

MODES = ("supply", "drain")


def hidden(mode, i, severity=84):
    row = catalogue(mode)["links"][i]
    _, _, xy = lateral(mode, i, east([row["x"], row["y"]]))
    x, y = degrees(xy)
    return dict(weather=100, cells=[], sites=[[int(i), severity, round(x * 1.0e7), round(y * 1.0e7)]])


def offline(mode, salt, pct):
    engine = Standard(mode)
    live = np.zeros(engine.k, bool)
    live[stations(salt, engine.k, pct)] = True
    off = np.flatnonzero(~live[engine.station] & eligible(mode))
    return int(off[len(off) // 2])


def run(mode, meter, observer):
    r = observer.report()
    trace = []
    counts = Counter()
    total = channels = 0
    while observer.pending:
        req = ask(r)
        i = req["site"]
        raw = read_device(meter, req, len(trace))
        check_packet(mode, "adaptive", req, raw, selection=True)
        if raw:
            if i >= 0:
                counts[i] += 1
            else:
                channels += (
                    len(req["ask"])
                    if i != -1
                    else (len(meter.online) if meter.online is not None else len(meter.plant.pairs))
                )
            total += reading_count(mode, i, raw)
        trace.append((i, digest(canonical(raw))))
        if len(trace) > LIMIT:
            raise AssertionError("Budget")
        r = observer.accept(raw)
    return r, trace, counts, channels, total


class SelectionTest(unittest.TestCase):
    def test_worker_data_boundary(self):
        old = set(files())
        modern = set(files(selection=True))
        self.assertTrue(old < modern)
        self.assertNotEqual(fingerprint(), fingerprint(selection=True))
        for mode in MODES:
            for model in ("selection", "priority", "policy"):
                self.assertIn(f"data/adaptive/{mode}-{model}.npz", modern - old)
        self.assertFalse(
            any(q.startswith(("reports/", ".work/", "tools/", "tests/")) for q in modern)
        )
        excluded = {
            "model_instrument",
            "challenge_sensor",
            "city_plant",
            "blind_room",
            "blind_judge",
            "selection_bench",
            "priority_examples",
            "weather",
        }
        for name in SELECTION_MODULES:
            tree = ast.parse((ROOT / "app" / (name + ".py")).read_text(encoding="utf8"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    packages = (
                        [node.module]
                        if isinstance(node, ast.ImportFrom)
                        else [m.name for m in node.names]
                    )
                    self.assertFalse(set(packages) & excluded)
        for key in excluded:
            self.assertNotIn("app/" + key + ".py", modern)

    def test_private_world_invisible_until_a_measurement_differs(self):
        for mode in MODES:
            salt = digest("two-private-worlds-" + mode)
            i = offline(mode, salt, 37)
            first = dict(weather=100, sites=[], cells=[])
            second = hidden(mode, i)
            engines = []
            for condition in (first, second):
                meter = JudgeDevice(mode, condition, salt, "adaptive", 37, 150)
                policy = Autonomous(mode)
                packet = meter.read(ask(policy.report()), 0)
                row = policy.accept(packet)
                self.assertEqual(ask(row)["site"], FIELD)
                self.assertTrue(len(row["ask"]) <= MAX_FIELD)
                self.assertTrue(policy.selector.live[row["ask"]].all())
                self.assertNotIn(i, row["ask"])
                self.assertEqual(row["selection"]["available"], len(meter.online))
                self.assertAlmostEqual(row["selection"]["noise"], 1.5, delta=0.05)
                self.assertFalse(
                    set(row["selection"])
                    & {"salt", "seed", "noisePct", "faults", "severity", "weather", "truth", "sites"}
                )
                with self.assertRaises(ValueError):
                    field_packet(meter, [i])
                engines.append((packet, row))
            self.assertEqual(*engines)

    def test_delayed_values_are_neither_repeats_nor_extra_evidence(self):
        transforms, projection, precision = innovations()
        for lag in range(3):
            y = DRIVE[np.maximum(0, np.arange(3) - lag)]
            self.assertAlmostEqual(projection[lag] @ y, 1.0)
            self.assertEqual(np.linalg.matrix_rank(transforms[lag]), 3 - lag)
        self.assertTrue(precision[0] > precision[1] > precision[2])
        request = dict(site=FIELD, ask=[0])
        packet = [0, 2, 70, 11, 22, 11, 22, 11, 22, 40, 40, 40]
        self.assertEqual(reading_count("supply", FIELD, packet), 5)
        check_packet("supply", "adaptive", request, packet, selection=True)
        with self.assertRaises(ValueError):
            check_packet("supply", "adaptive", request, packet)
        for case in ([1, 2, 3, 4], packet[:-1], [0, 2, 70, 11, 22, 11, 22, 12, 22, 40, 40, 40]):
            with self.assertRaises(ValueError):
                unpack_field("supply", [0], case)
        with self.assertRaises(ValueError):
            check_packet("supply", "adaptive", request, packet + [False], selection=True)

    def test_different_layouts_at_equal_availability(self):
        for mode in MODES:
            e = Standard(mode)
            n = e.k // 2
            rng = np.random.default_rng(423041)
            random = np.sort(rng.choice(e.k, n, replace=False))
            cluster = np.sort(np.argsort(e.mid[e.pairs[:, 0], 0], kind="stable")[:n])
            masks = []
            for ids in (random, cluster):
                route = Selector(mode, e.station)
                targets = np.array(route.scan(ids, np.random.default_rng(46).normal(0, 2.85, (n, 3))))
                obs = (
                    targets,
                    np.zeros(len(targets)),
                    np.ones(len(targets)),
                    np.zeros((len(targets), 3, 2)),
                    None,
                )
                route.field(obs)
                before = route.report()
                masks.append(before)
                self.assertEqual(sum(before["experts"].values()), route.count)
                self.assertEqual(before["available"], n)
                self.assertEqual(len(targets), len(set(targets)))
                self.assertTrue(route.live[targets].all())
                i = int(targets[0])
                route.reassign(i, "repeat", "confirm")
                self.assertEqual(route.current(i), "search")
                self.assertNotEqual(before["assignment"], route.report()["assignment"])
            self.assertGreater(masks[0]["spatial"], masks[1]["spatial"])
            self.assertNotEqual(masks[0]["assignment"], masks[1]["assignment"])

    def test_no_data_no_guess(self):
        for mode in MODES:
            o = Autonomous(mode)
            r = o.accept([])
            self.assertIsNone(o.pending)
            self.assertEqual(r["status"], "uncertain")
            self.assertEqual(r["selection"]["reason"], "empty")
            self.assertEqual(r["selection"]["method"], "unknown")
            self.assertFalse(r["points"] or r["visits"] or r["cost"] or r["selection"]["graphUsed"])
            self.assertIsNone(r["confidence"])

    def test_standard_at_one_x_preserves_the_original_decisions(self):
        for mode in MODES:
            case = hidden(mode, 6718, 1)
            old, new = [
                run(mode, JudgeDevice(mode, case, digest("full-" + mode), "adaptive"), engine)
                for engine in (Standard(mode), Autonomous(mode))
            ]
            self.assertEqual(old[1:], new[1:])
            for k in (
                "status",
                "confidence",
                "points",
                "omitted",
                "visits",
                "cost",
                "seconds",
                "evidence",
                "fleet",
            ):
                self.assertEqual(old[0][k], new[0][k], k)
            self.assertFalse(new[0]["selection"]["graphUsed"])

    def test_direct_likelihood_does_not_consume_candidate_ranks(self):
        for mode in MODES:
            _, _, scale, mid = design(mode)
            site = 6718
            check = MobileCheck(mode, site, scale[site], mid[site], 1.0)
            np.testing.assert_allclose(check.posterior.posterior(), PRIOR, atol=1.0e-10)
            x = np.zeros((2, 20), dtype="f4")
            x[1, :] = 5.0
            self.assertTrue(np.isfinite(evaluate(mode, x)).all())
            np.testing.assert_allclose(check.posterior.posterior(), PRIOR, atol=1.0e-10)
            self.assertFalse(check.record)
            samples = np.rint(direct(scale[site], 11) * 10.0).astype(int).tolist()
            packet = samples + [27000] * 4 + ([1000] * 3 if mode == "drain" else [])
            record = check.sample(packet)
            self.assertTrue(record["positive"])
            self.assertEqual(record["visits"], 1)
            self.assertAlmostEqual(record["mu"], 11, delta=0.5)

    def test_paid_inspections_and_conservative_lock(self):
        for mode in MODES:
            for pct, noise in [(100, 200), (37, 150)]:
                salt = digest(f"an-observed-site-{mode}-{pct}")
                target = 6718 if pct == 100 else offline(mode, salt, pct)
                meter = JudgeDevice(mode, hidden(mode, target), salt, "adaptive", pct, noise)
                observer = Autonomous(mode)
                row, trace, visits, channels, n = run(mode, meter, observer)
                p = prediction(row, len(trace), n, {})
                selection = row["selection"]
                self.assertEqual(row["steps"], len(trace))
                self.assertEqual(row["channels"], channels)
                self.assertLessEqual(max(visits.values(), default=0), 3)
                self.assertLessEqual(selection["repeatBatches"], 2)
                self.assertLessEqual(selection["extra"], MOBILE_LIMIT)
                self.assertAlmostEqual(
                    row["cost"], channels * COST_STATION + sum(visits.values()) * VISIT
                )
                self.assertTrue(
                    all(visits[r["i"]] and r["visits"] == visits[r["i"]] for r in p["sites"])
                )
                self.assertEqual(sum(i == FIELD for i, _ in trace), 1)
                self.assertTrue(selection["graphUsed"])
                self.assertEqual(
                    selection["extra"],
                    sum(visits[i] for i in visits if not observer.selector.live[i]),
                )
                if pct < 100:
                    self.assertGreater(row["unknown"], 0)
                    self.assertIn(row["status"], ["partial", "uncertain"])
                    self.assertIsNone(row["confidence"])
                else:
                    self.assertIn(target, [r["i"] for r in p["sites"]])
                self.assertTrue(set(r["i"] for r in p["sites"]) <= {target})

    def test_storage_map_agrees_with_independent_forward_trajectory(self):
        from drain_design import table
        from model_field import response, public_data
        from transfer_rank import transfer_match

        ptr, src, bank, anchor = table()
        witness = np.repeat(np.arange(len(ptr) - 1), np.diff(ptr))
        self.assertTrue(np.all(src != witness))
        selected = int(np.argmax(np.bincount(src)))
        ix = np.flatnonzero(src == selected)
        ids = witness[ix]
        self.assertGreater(len(ids), 2)
        model = public_data("drain")
        x = response("drain", [selected], [anchor * 100], ids) / model["noise"][ids, None, :]
        np.testing.assert_allclose(bank[ix], x, rtol=0.00051, atol=1.0e-5)
        missing = np.zeros(len(ptr) - 1, bool)
        missing[selected] = True
        lag = np.arange(len(ids)) % 3
        frames = np.maximum(0, np.arange(3)[None, :] - lag[:, None])
        obs = (ids, lag, np.full(len(ids), 0.85), x[np.arange(len(ids))[:, None], frames], None)
        fit = transfer_match(obs, missing, 1.0, np.zeros((len(missing), 6)))
        self.assertEqual(np.count_nonzero(fit[:, 0]), 1)
        self.assertGreater(fit[selected, 0], 0.0)
        self.assertTrue(np.isfinite(fit).all())
        missing[selected] = False
        off = transfer_match(obs, missing, 1.0, np.zeros_like(fit))
        self.assertEqual(float(off.sum()), 0.0)

    def test_new_policy_rejects_invalid_features_and_does_not_see_ids(self):
        from expert_policy import rank, parameters

        f = np.tile(np.linspace(-0.2, 1.0, 20, dtype="f4"), (5, 1))
        env = np.array([[k, 0.3, 1.5, 1.7, 0.36, 0.79] for k in range(5)])
        for mode in MODES:
            base = evaluate(mode, f)
            b, cut = parameters(mode)
            self.assertEqual(cut.shape, (4,))
            self.assertFalse(b.flags.writeable)
            s = rank(mode, f, env, base)
            self.assertGreater(np.ptp(s), 0.0001)
            np.testing.assert_allclose(rank(mode, f[::-1], env[::-1], base[::-1]), s[::-1])
            bad = env.copy()
            bad[1, 0] = 5
            with self.assertRaises(ValueError):
                rank(mode, f, bad, base)
            bad[2, 0] = float("nan")
            with self.assertRaises(ValueError):
                rank(mode, f, bad, base)

    def test_policy_feedback_is_local_and_preserves_readings(self):
        for mode in MODES:
            start = Standard(mode)
            top = Selector(mode, start.station)
            ids = np.arange(0, start.k, 3)
            rng = np.random.default_rng(428753)
            active = np.array(top.scan(ids, rng.standard_normal((len(ids), 3))))
            latent = top.live.copy()
            self.assertTrue(np.all(latent[active]))
            self.assertLessEqual(len(active), MAX_FIELD)
            k = len(active)
            top.field(
                (active, np.zeros(k, dtype=int), np.ones(k), np.zeros((k, 3, 2)), np.zeros((k, 3)))
            )
            previous = top.methods.copy()
            i = int(active[0])
            region = top.group[i]
            top.reassign(i, "repeat", "confirm")
            others = np.arange(top.count) != region
            self.assertTrue(np.array_equal(previous[others], top.methods[others]))
            self.assertEqual(top.current(i), "search")
            top.reassign(i, "confirmed", "confirm")
            self.assertEqual(top.current(i), "hybrid")
            self.assertTrue(np.array_equal(latent, top.live))
            self.assertEqual(top.fieldRows, k)

    def test_capacity_never_bypasses_control_veto(self):
        import sys
        from unittest.mock import patch

        with patch.object(sys, "path", [str(ROOT / "tools"), *sys.path]):
            from selection_bench import trials, DEVELOPMENT, Replay
        case = next(
            q
            for q in trials(DEVELOPMENT, 1, suite="capacity")
            if q["mode"] == "supply" and q["pct"] == 100 and q["noise"] == 200
        )
        episode = Replay(case)
        result = episode.run()["arms"]
        before, after = result["paired"], result["auto"]
        self.assertLess(before["hits"], after["hits"])
        self.assertEqual(after["hits"], 96)
        self.assertEqual(after["steps"], LIMIT)
        self.assertTrue(after["matched"])
        self.assertEqual(after["status"], "uncertain")
        self.assertFalse(after["exact"])
        self.assertLessEqual(after["maxVisits"], 3)


if __name__ == "__main__":
    unittest.main()
