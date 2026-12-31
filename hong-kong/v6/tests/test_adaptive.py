"""Boundaries that must stay intact when the forecast is shown in the challenge."""

from contextlib import closing
from copy import deepcopy
from http.client import HTTPConnection
import json
from types import SimpleNamespace
import threading
import unittest
from unittest.mock import patch

import numpy as np

from aftercare import authorize_work, command
from challenge_sensor import config, stations
from metropolis import Local, MapHandler
from outlook_packet import measurements
from station_feed import MASKED, split
from weather import INDEX, freeze_bulletin, open_bulletin


class Coverage(unittest.TestCase):
    def test_mask_is_fixed_independent_and_sorted(self):
        for size in (31355, 67624):
            last = np.array([], dtype=int)
            for pct in (0, 1, 5, 37, 50, 95, 99):
                selected = stations("a" * 64, size, pct)
                np.testing.assert_array_equal(selected, stations("a" * 64, size, pct))
                self.assertEqual(len(selected), (size * pct + 50) // 100)
                self.assertTrue((np.diff(selected) > 0).all())
                self.assertTrue(np.isin(last, selected).all())
                last = selected
            self.assertIsNone(stations("a" * 64, size, 100))
            self.assertFalse(np.array_equal(last, stations("b" * 64, size, 99)))
        for invalid in (-1, 101, 2.1, False):
            with self.assertRaises(ValueError):
                stations("a" * 64, 100, invalid)

    def test_reject_duplicated_missing_or_reordered_samples(self):
        for mode in ("supply", "drain"):
            env = 3 if mode == "supply" else 12
            wave = [12] * env + [0, 0, 0, 10, 0, 0]
            raw = [MASKED, 0, 3, *wave]
            ids, weather, actual = split(mode, 4, raw)
            self.assertEqual(ids.tolist(), [0, 3])
            self.assertEqual(weather.size, env)
            self.assertEqual(actual[1, 0], 1)
            for bad in (
                [MASKED, 3, 0, *wave],
                [MASKED, 3, 3, *wave],
                [MASKED, 1, 4, *wave],
                raw[:3],
                raw[:-1],
                raw[:-1] + [True],
                raw[:-1] + [-10001],
            ):
                with self.assertRaises(ValueError):
                    split(mode, 4, bad)
        with self.assertRaises(ValueError):
            split("drain", 1, [2201] + [0] * 8)


class Rain(unittest.TestCase):
    def test_weather_record_requires_the_original_geometry_and_units(self):
        for name in ("HKO", "archive", "gauge"):
            frozen = freeze_bulletin(INDEX[name])
            self.assertEqual(frozen, freeze_bulletin(open_bulletin(frozen)))
            broken = deepcopy(frozen)
            broken["samples"][1] = broken["samples"][0]
            for row in (
                broken,
                dict(frozen, end="202601320000"),
                dict(frozen, observed=not frozen["observed"]),
                dict(frozen, samples=[]),
                dict(frozen, original=True),
            ):
                with self.assertRaises(ValueError):
                    open_bulletin(row)
            for wrong in (True, -1, 600000):
                invalid = deepcopy(frozen)
                invalid["samples"][0][2] = wrong
                with self.assertRaises(ValueError):
                    open_bulletin(invalid)

    def test_no_manual_or_supply_values_alongside_bulletin(self):
        world = dict(bulletin=freeze_bulletin(INDEX["HKO"]), weather=90, cells=[], sites=[])
        with self.assertRaises(ValueError):
            config("drain", world)
        with self.assertRaises(ValueError):
            config("supply", dict(world, weather=100))


class ForecastBoundary(unittest.TestCase):
    def test_missing_data_or_unobserved_host_cannot_make_forecasts(self):
        for mode in ("supply", "drain"):
            for raw in ([], [{"values": []}]):
                with self.assertRaisesRegex(ValueError, "No observations"):
                    measurements(mode, "standard", raw, [], [])
            decision = dict(
                pending=None, points=[5], evidence=[dict(i=5, visits=0, positive=True, point=[114.1, 22.3])]
            )
            with self.assertRaises(ValueError):
                measurements(mode, "standard", [dict(values=[0])], [dict(result=decision)], [dict(i=5)])

    def test_preview_is_read_only_until_verified(self):
        room = "0" * 32
        for state, ok in (("received", True), ("locked", True), ("revealed", False)):
            session = SimpleNamespace(state=state, score={"verified": ok})
            case = SimpleNamespace(origin=room, plant=None)
            with patch.dict("blind_room.ROOMS", {room: session}), patch("aftercare.audit") as opened:
                with self.assertRaisesRegex(ValueError, "Reveal first"):
                    authorize_work(case)
                opened.assert_not_called()
                self.assertIsNone(case.plant)
        for verb, body in (("open", {"world": {}}), ("execute", {"plan": "jet"}), ("edit", {})):
            with self.assertRaises(ValueError):
                command(verb, dict(room=room, **body), False)

    def test_no_parallel_raw_solver(self):
        with Local(("127.0.0.1", 0), MapHandler) as srv:
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:

                def request(method, path, data=None):
                    with closing(HTTPConnection(*srv.server_address, timeout=10)) as conn:
                        conn.request(method, path, data, {"Content-Type": "application/json"})
                        res = conn.getresponse()
                        return res.status, res.read()

                status, body = request("GET", "/api/health")
                info = json.loads(body)
                self.assertEqual(status, 200)
                self.assertEqual(info["profiles"], ["standard"])
                self.assertTrue(info["challengeOnly"] and info["preRevealForecast"])
                for path in ("start", "predict", "execute", "review"):
                    self.assertEqual(request("POST", "/api/" + path, "{}")[0], 404)
                for path in ("/city.js", "/blind.js", "/adaptive.js"):
                    self.assertEqual(request("GET", path)[0], 404)
            finally:
                srv.shutdown()
                thread.join(4)
