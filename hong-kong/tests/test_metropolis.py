"""End-to-end regression tests for the integrated district. No network."""

import ast
import json
import struct
import unittest
import numpy as np
from common import ROOT
from city_map import arrays, MODES, PARAMS, inside, pin, match, east, degrees, catalogue
from city_observer import Analyst, screen, PRIOR
from city_meter import design
from city_plant import District, Diagnosis, rainfield
from city_rain import Basin, branches
from city_water import Grid
from city_plans import inferred, Outlook
from protocol import height, PAIRED_SIGMA
from metropolis import command, CASES

POINTS = [[114.0287, 22.4448], [114.15936, 22.28189], [114.1894, 22.382], [113.941, 22.289]]


def scenario(mode, points=POINTS, levels=(1, 94, 81, 64), intensity=90):
    sites = []
    for pt, value in zip(points, levels):
        idx, _, _ = match(mode, pin(pt), [item["i"] for item in sites])
        sites.append(dict(i=idx, point=pt, level=value))
    return dict(
        mode=mode, sites=sites, load=100, weather=dict(kind="manual", intensity=intensity, cells=[])
    )


def solve(meter):
    observer = Analyst(meter.mode)
    while observer.pending:
        observer.accept(meter.read(observer.pending["site"]))
    return observer.report()


class MapTests(unittest.TestCase):
    def test_projection(self):
        pts = np.array(POINTS)
        np.testing.assert_allclose(degrees(east(pts)), pts, atol=2e-8, rtol=0)
        self.assertTrue(all(inside(east(p)) for p in pts))
        for outside in [[113.711, 22.412], [114.14, 22.59], [114.599, 22.21]]:
            self.assertFalse(inside(east(outside)))
            with self.assertRaises(ValueError):
                pin(outside)
        self.assertLess(PARAMS["maxErrorM"], 0.035)

    def test_catalogue_index(self):
        for mode, n in [("supply", 62709), ("drain", 135248)]:
            d = arrays(mode)
            c = catalogue(mode)
            self.assertEqual(n, len(c["links"]))
            self.assertEqual(n, len({q["id"] for q in c["links"]}))
            loops = [c["links"][j] for j in np.flatnonzero(d["a"] == d["b"])]
            self.assertEqual(
                {q["id"] for q in loops}, {"SBP1001390", "SBP4001069"} if mode == "drain" else set()
            )
            self.assertTrue(all(v["f"] & 512 for v in loops))
            self.assertEqual(set(v["region"] for v in c["links"]), set(range(18)))
            self.assertTrue(np.all(d["length"] > 0))
            self.assertLess(np.max(np.r_[d["a"], d["b"]]), len(d["node"]))
            for key in ("a", "b"):
                np.testing.assert_array_equal([q[key] for q in c["links"]], d[key])
            pairs = design(mode)[0]
            np.testing.assert_array_equal(np.sort(pairs[pairs >= 0]), np.arange(n))

    def test_all_former_drainage_windows(self):
        data = catalogue("drain")
        ids = {e["id"]: i for i, e in enumerate(data["links"])}
        d = arrays("drain")
        sites = set()
        through = 0
        legacy = json.loads((ROOT / "tests/yuen-long-legacy.json").read_bytes())
        self.assertEqual(len(legacy), 49)
        for key in legacy:
            if key.startswith("d"):
                idx = [ids[code] for code in legacy[key]]
                sites.update(idx)
                starts = set(d["a"][idx])
                through += sum(1 for i in idx if not d["sink"][d["b"][i]] and d["b"][i] not in starts)
        self.assertEqual(len(sites), 588)
        self.assertEqual(through, 43)
        self.assertEqual(d["b"][ids["SWD1018678"]], d["a"][ids["SWD1018680"]])
        self.assertEqual(d["b"][ids["SWD1031994"]], d["a"][ids["SWD1031992"]])

    def test_supply_single_graph(self):
        d = arrays("supply")
        graph = [set() for _ in d["node"]]
        for i, j in zip(d["a"], d["b"]):
            graph[i].add(j)
            graph[j].add(i)
        nodes = {0}
        wait = [0]
        while wait:
            new = graph[wait.pop()] - nodes
            nodes.update(new)
            wait.extend(new)
        self.assertEqual(len(nodes), len(graph))
        self.assertEqual(len(d["a"]) - len(nodes) + 1, 6548)
        self.assertEqual(len(np.unique(d["feed"])), 179)

    def test_off_network(self):
        for mode in MODES:
            cases = scenario(mode, [[114.09, 22.425], [114.09001, 22.42501]], [30, 70])
            a, b = cases["sites"]
            self.assertNotEqual(a["i"], b["i"])
            meter = District.create(cases)
            self.assertLess(np.linalg.norm(meter.coords[a["i"]] - pin(a["point"])), 0.00001)
            cases["sites"][1]["i"] = a["i"]
            with self.assertRaises(ValueError):
                District.create(cases)
            cases["sites"] = [dict(point=[113.72, 22.42], i=0, level=54)]
            with self.assertRaises(ValueError):
                District.create(cases)

    def test_all_rain_sources(self):
        import weather

        net = arrays("drain")
        for k, v in weather.INDEX.items():
            out = rainfield(dict(kind=k, issued=v["issued"]))(net["mid"])
            self.assertEqual(len(out), 135248)
            self.assertTrue(np.isfinite(out).all() and out.min() >= 0 and out.max() <= 220)
        cells = [dict(point=p, intensity=140 + 10 * j, radius=400) for j, p in enumerate(POINTS)]
        sample = rainfield(dict(kind="manual", intensity=13, cells=cells))(east(POINTS))
        np.testing.assert_allclose(sample, [140, 150, 160, 170])


class BlindTests(unittest.TestCase):
    def test_observer_boundary(self):
        for module in ("city_observer.py", "city_meter.py", "observer.py"):
            tree = ast.parse((ROOT / "app" / module).read_text(encoding="utf8"))
            blocked = {"city_plant", "city_plans", "metropolis", "weather", "plant", "service", "plans"}
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    self.assertNotIn(node.module, blocked)
                if isinstance(node, ast.Import):
                    self.assertFalse(any(x.name in blocked for x in node.names))
        for mode in MODES:
            cfg = scenario(mode)
            m = District.create(cfg)
            q = Diagnosis(m)
            try:
                self.assertEqual(q.channel.proc.args[-2:], ["city_observer", mode])
                self.assertEqual(q.report["points"], [])
                self.assertEqual(q.report["pending"]["site"], -1)
                k = len(m.pairs)
                for site, count in [
                    (-1, 3 * k + (3 * m.n if m.drain else 3)),
                    (-2, 3 * k),
                    (5, 10 if m.drain else 7),
                ]:
                    raw = m.read(site)
                    self.assertEqual(len(raw), count)
                    self.assertTrue(all(type(v) is int for v in raw))
                with self.assertRaises(ValueError):
                    q.channel.update([{"coordinates": []}])
            finally:
                q.close()
            for raw in ([1, 2, 3], [False] * 3, {"sites": []}):
                with self.assertRaises(ValueError):
                    Analyst(mode).accept(raw)

    def test_markers_cannot_change_scan(self):
        # Deliberately move the private coordinate and the local weather. Same
        # public response, same independent noise, same two scan packets.
        for mode in MODES:
            d = arrays(mode)
            n = len(d["a"])
            level = np.zeros(n)
            level[[3, 24, 691, 700]] = np.array([3, 75, 92, 68])
            env = np.full(n, 40.0) if mode == "drain" else [100]
            left = District(mode, level, env, d["mid"], seed=8403)
            right = District(
                mode, level, env, d["mid"] + 50, np.full(n, 119.0) if mode == "drain" else None, seed=8403
            )
            x, y = Analyst(mode), Analyst(mode)
            while x.pending:
                self.assertEqual(x.pending, y.pending)
                site = x.pending["site"]
                a, b = left.read(site), right.read(site)
                if site < 0:
                    self.assertEqual(a, b)
                else:
                    self.assertEqual(a[:3], b[:3])
                x.accept(a)
                y.accept(b)
            self.assertEqual(x.points, y.points)
            self.assertEqual(x.points, [3, 24, 691, 700])
            self.assertEqual(x.status, "located")

    def test_bounded_screen(self):
        rng = np.random.default_rng(2413)
        for mode in MODES:
            pairs, coeff, _, _ = design(mode)
            ids = list(range(16)) + [len(pairs) - 1]
            obs = rng.normal(2, 4, (len(ids), 2, 3))
            bound, _ = screen(coeff[ids], obs)
            for j, k in enumerate(ids):
                pred = height(
                    np.arange(101)[:, None, None, None] * coeff[k, 0]
                    + np.arange(101)[None, :, None, None] * coeff[k, 1],
                    1.0,
                )
                w = np.outer(PRIOR, PRIOR) * np.exp(
                    -0.5 * np.square((pred - obs[j]) / PAIRED_SIGMA).sum((2, 3))
                )
                if pairs[k, 1] < 0:
                    w[:, 1:] = 0
                exact = 1 - w[0, 0] / w.sum()
                self.assertLessEqual(exact, bound[j] + 1e-12)

    def test_zero_and_positive(self):
        for mode in MODES:
            for levels in [[], [1], [1, 29], [7, 90, 23], [5, 91, 66, 1]]:
                cfg = scenario(mode, levels=levels)
                m = District.create(cfg)
                m.rng = np.random.default_rng(2315)
                r = solve(m)
                self.assertEqual(r["status"], "located" if levels else "clear")
                self.assertEqual(set(r["points"]), {p["i"] for p in cfg["sites"]})
                self.assertEqual(r["sweeps"], 2)
                self.assertGreaterEqual(r["visits"], 2)
                self.assertGreaterEqual(r["confidence"], 0.95)
                self.assertLessEqual(r["omitted"], 0.005)
                self.assertTrue(all(e["visits"] for e in r["evidence"] if e["positive"]))
                world = inferred(mode, r)
                if levels:
                    ids = np.flatnonzero(m.levels)
                    self.assertLess(np.max(np.linalg.norm(m.coords[ids] - world[1][ids], axis=1)), 10.0)


class DistrictPhysics(unittest.TestCase):
    def test_drains_cross_old_cut(self):
        d = arrays("drain")
        n = len(d["a"])
        ix = {e["id"]: i for i, e in enumerate(catalogue("drain")["links"])}
        u, v = ix["SWD1018678"], ix["SWD1018680"]
        rain = np.zeros(n)
        rain[u] = 190.0
        downstream = []
        for loss in [0, 100]:
            levels = np.zeros(n)
            levels[u] = loss
            with Basin((levels, d["mid"], rain, rain)) as basin:
                q = basin.run({})
                downstream.append(float(q["arrays"][-1, 1, v]))
                self.assertLess(q["metrics"]["error"], 1e-6)
        self.assertGreater(downstream[0], 0.02)
        self.assertAlmostEqual(downstream[1], 0, places=7)

    def test_pressure_propagation(self):
        d = arrays("supply")
        ix = {e["id"]: i for i, e in enumerate(catalogue("supply")["links"])}
        i, j = ix["W55602"], ix["W40865"]
        self.assertNotEqual(
            catalogue("supply")["links"][i]["region"], catalogue("supply")["links"][j]["region"]
        )
        self.assertGreater(np.linalg.norm(d["mid"][i] - d["mid"][j]), 5000)
        p = []
        for degree in [0, 100]:
            level = np.zeros(len(d["a"]))
            level[i] = degree
            with Grid((level, d["mid"], [100], None)) as grid:
                summary, pressure, flow, lost = grid.solve(30, level)
                self.assertLess(summary["error"], 1e-4)
                self.assertEqual(bool(lost[i] > 0), bool(degree))
                p.append(pressure[j])
        self.assertGreater(p[0] - p[1], 0.01)

    def test_no_duplicate_runoff(self):
        d = arrays("drain")
        for count in [1, 2, 3]:
            pts = [[114.09 + i * 0.000005, 22.425] for i in range(count)]
            setup = scenario("drain", pts, [83] * count)
            meter = District.create(setup)
            n = branches(d, *meter.result())
            self.assertEqual(len(n["extra"]), count)
            self.assertLessEqual(n["added"], 3800)
            self.assertTrue(np.all(n["area"] >= 0))
            self.assertTrue(np.all(n["effective"] <= n["area"] + 1e-6))
            self.assertTrue(np.array_equal(n["a"][: len(d["a"])], d["a"]))

    def test_surface_and_actuation(self):
        meter = District.create(scenario("drain", levels=[100] * 4))
        with Basin(meter.result()) as solver:
            base = solver.run({})
            indices = np.flatnonzero(meter.levels).tolist()
            plan = solver.run(
                dict(delay=8, work=indices, pumps=indices, pumpDelay=3, after=np.zeros(meter.n))
            )
            for result in (base, plan):
                self.assertLess(result["metrics"]["error"], 1.0e-6)
                self.assertEqual(len(result["frames"]), 31)
                self.assertEqual(len(result["surface"]), 31)
                self.assertGreater(len(result["surface"][-1]), 0)
                self.assertTrue(np.isfinite(result["arrays"]).all())
            self.assertLess(plan["metrics"]["local"], base["metrics"]["local"])
            self.assertGreater(plan["metrics"]["pumped"], 0)
            self.assertEqual(base["frames"][1], plan["frames"][1])
        dry = District.create(scenario("drain", levels=[100] * 4, intensity=0))
        with Basin(dry.result()) as solver:
            q = solver.run({})
            self.assertEqual(q["metrics"]["volume"], 0)
            self.assertEqual(q["metrics"]["wet"], 0)
            self.assertTrue(all(len(t) == 0 for t in q["surface"]))

    def test_review_preserves_unaddressed_fault(self):
        cfg = scenario("supply")
        meter = District.create(cfg)
        meter.rng = np.random.default_rng(42159)
        rep = solve(meter)
        trial = Outlook("supply", rep).solve()
        self.assertEqual(len(trial.choices), 4)
        self.assertIsNotNone(trial.recommended)
        level, xy, env, local = meter.result()
        extra = 3
        while level[extra] > 0:
            extra += 1
        changed = level.copy()
        changed[extra] = 40
        verification, residual = trial.replay("renew", (changed, xy, env, local))
        self.assertFalse(verification["match"])
        self.assertEqual(verification["missed"], 1)
        self.assertEqual(residual[extra], 40)
        self.assertGreater(verification["observed"], 0)
        self.assertEqual(verification["expected"], 0)


class IntegratedSession(unittest.TestCase):
    def test_full_round(self):
        for mode in MODES:
            config = scenario(mode, levels=[98, 88, 75, 80])
            record = command("start", config)
            req = {"token": record["token"], "round": 1}
            case = CASES[req["token"]]
            try:
                case.plant.rng = np.random.default_rng(133970)
                r = record["report"]
                self.assertNotIn("env", r)
                while r["pending"]:
                    event = dict(req, step=r["steps"])
                    r = command("step", event)
                    self.assertEqual(r, command("step", event))
                self.assertEqual(r["status"], "located")
                self.assertEqual(set(r["points"]), {q["i"] for q in config["sites"]})
                for number in [1, 2]:
                    pred = command("predict", req)
                    self.assertEqual(len(pred["choices"]), 4)
                    json.dumps(pred, allow_nan=False)
                    m = 135248 if mode == "drain" else 62709
                    self.assertEqual(pred["sized"], m)
                    for t in [0, 30]:
                        frame = command("frame", dict(req, plan="wait", t=t))
                        magic, count, width, size = struct.unpack_from("<4sIII", frame)
                        self.assertEqual(magic, b"TID2")
                        self.assertEqual(count, m)
                        self.assertEqual(width, 4 if mode == "drain" else 3)
                        self.assertEqual(len(frame), 16 + count * width * 4 + 8 * size)
                    with self.assertRaises(ValueError):
                        command("frame", dict(req, plan="wait", t=-1))
                    key = (["jet", "rod"] if mode == "drain" else ["clamp", "renew"])[number - 1]
                    out = command("execute", dict(req, plan=key))
                    case.secondary.rng = np.random.default_rng(4212 + number)
                    self.assertNotIn("verification", out)
                    self.assertEqual(out["report"]["steps"], 0)
                    with self.assertRaises(ValueError):
                        command("frame", dict(req, plan="verified", t=1))
                    while out["report"]["pending"]:
                        out = command("review", dict(req, step=out["report"]["steps"]))
                    self.assertTrue(out["verification"]["match"])
                    self.assertEqual(out["report"]["status"], "located" if number == 1 else "clear")
                    if number == 1:
                        r = command("follow", req)
                        with self.assertRaises(ValueError):
                            command("execute", dict(req, plan=key))
                        req["round"] = r["round"]
            finally:
                command("close", req)
        self.assertFalse(CASES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
