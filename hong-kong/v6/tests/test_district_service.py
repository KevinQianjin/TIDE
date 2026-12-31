"""Real loopback API, client expiry and concurrent district sessions."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
import gzip
import json
import struct
import threading
import time
import unittest
import numpy as np
from city_map import east, match
from metropolis import CASES, MAX_SESSIONS, MISSING_CLIENT, MapHandler, Local, clean, command


def config(mode):
    pins = [[114.15824, 22.28132], [114.1724, 22.3004], [113.94081, 22.28873]]
    chosen = []
    for j, p in enumerate(pins):
        i = match(mode, east(p), [e["i"] for e in chosen])[0]
        chosen.append(dict(i=i, point=p, level=[36, 99, 72][j]))
    return dict(mode=mode, sites=chosen, load=88, weather=dict(kind="manual", intensity=90))


class Lifecycle(unittest.TestCase):
    def tearDown(self):
        clean(force=True)

    def test_orphan_reclamation_protects_a_paused_inspection(self):
        cfg = dict(mode="supply", sites=[], load=100)
        tokens = [command("start", cfg)["token"] for _ in range(MAX_SESSIONS)]
        with self.assertRaisesRegex(ValueError, "older simulation"):
            command("start", cfg)
        paused, orphan = tokens[:2]
        command("step", dict(token=paused, step=0))
        abandoned = time.monotonic() - MISSING_CLIENT - 1
        CASES[paused].touched = abandoned - 15
        CASES[orphan].touched = abandoned
        old = CASES[orphan].job.channel.proc
        self.assertEqual(command("alive", dict(token=paused)), {"alive": True})
        self.assertEqual(CASES[paused].job.report["steps"], 1)
        replacement = command("start", cfg)
        self.assertIn(replacement["token"], CASES)
        self.assertIn(paused, CASES)
        self.assertNotIn(orphan, CASES)
        self.assertIsNotNone(old.poll())
        self.assertEqual(len(CASES), MAX_SESSIONS)
        self.assertEqual(command("step", dict(token=paused, step=1))["steps"], 2)
        with self.assertRaisesRegex(ValueError, "expired"):
            command("step", dict(token=orphan, step=0))
        for key in list(CASES):
            command("close", dict(token=key))
        self.assertFalse(CASES)

    def test_closed_tab_and_repeated_start(self):
        cfg = dict(mode="drain", sites=[], weather=dict(kind="manual", intensity=0))
        for _ in range(MAX_SESSIONS + 2):
            q = command("start", cfg)
            self.assertEqual(q["report"]["pending"]["site"], -1)
            for _ in range(2):
                self.assertTrue(command("close", dict(token=q["token"]))["closed"])
        self.assertFalse(CASES)


class DistrictServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = Local(("127.0.0.1", 0), MapHandler)
        cls.server.regression = True  # exercise the original raw HTTP solver only in this fixture
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(4)
        clean(force=True)

    def fetch(self, path, body=None, expected=200, **headers):
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=50)) as sock:
            extra = {} if body is None else {"Content-Type": "application/json"}
            sock.request(
                "GET" if body is None else "POST",
                path,
                None if body is None else json.dumps(body),
                {**extra, **headers},
            )
            r = sock.getresponse()
            raw = r.read()
            self.assertEqual(r.status, expected, raw[:128])
            if r.getheader("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            if "application/json" in r.getheader("Content-Type", ""):
                return json.loads(raw)
            return raw

    def test_district_only(self):
        obj = self.fetch("/api/health")
        self.assertEqual(obj["version"], 4)
        self.assertEqual(obj["profiles"], ["standard"])
        self.assertIs(obj["sensorAvailability"], True)
        self.assertEqual(obj["links"], dict(drain=135248, supply=62709))
        self.assertEqual(obj["maxSites"], 96)
        self.assertNotIn("zones", obj)
        self.assertIn(b"tide.js", self.fetch("/"))
        self.assertIn(b"tide.js", self.fetch("/challenge"))
        self.assertIn(b"tide.js", self.fetch("/simulation"))
        self.assertNotIn(b"adaptive.js", self.fetch("/simulation"))
        self.fetch("/adaptive.js", expected=404)
        self.assertIn(b"adaptive.css", self.fetch("/simulation"))
        self.assertIn(b"blind.css", self.fetch("/challenge"))
        for p in ("/api/zone?id=d001", "/zones.json", "/app.js"):
            self.fetch(p, expected=404)
        for mode in ("supply", "drain"):
            v = self.fetch("/api/network?mode=" + mode)
            self.assertEqual(len(v["links"]), obj["links"][mode])
        self.fetch(
            "/api/start",
            {"mode": "supply", "sites": []},
            expected=403,
            **{"Sec-Fetch-Site": "cross-site"},
        )
        self.fetch(
            "/api/start", {"mode": "supply", "sites": []}, expected=415, **{"Content-Type": "text/plain"}
        )
        self.fetch("/api/start", {"mode": "supply", "sites": [{}] * 97}, expected=400)

    def test_rejected_requests_do_not_create_cases(self):
        for n in range(32):
            body = dict(mode="supply", sites=[], ignored="x" * (32 * n))
            self.fetch("/api/start", body, expected=403, **{"Sec-Fetch-Site": "cross-site"})
            self.fetch("/api/start", body, expected=415, **{"Content-Type": "text/plain"})
        self.assertFalse(CASES)

    def roundtrip(self, mode):
        c = config(mode)
        q = self.fetch("/api/start", c)
        token = q["token"]
        req = dict(token=token, round=1)
        try:
            CASES[token].plant.rng = np.random.default_rng(85410679)
            r = q["report"]
            self.assertEqual(r["points"], [])
            self.assertNotIn("env", r)
            self.fetch("/api/predict", req, expected=400)
            while r["pending"]:
                r = self.fetch("/api/step", dict(req, step=r["steps"]))
                self.assertNotIn("env", r)
            self.assertEqual(r["points"], sorted(i["i"] for i in c["sites"]))
            self.assertEqual(self.fetch("/api/progress", req), {"progress": None})
            self.fetch("/api/progress", dict(req, round=2), expected=400)
            updates = []
            with ThreadPoolExecutor(1) as worker:
                result = worker.submit(self.fetch, "/api/predict", req)
                while not result.done():
                    snapshot = self.fetch("/api/progress", req)["progress"]
                    if snapshot:
                        self.assertEqual(
                            set(snapshot), {"job", "plan", "ordinal", "total", "stage", "minute"}
                        )
                        self.assertEqual(snapshot["job"], "predict")
                        if snapshot["total"]:
                            self.assertEqual(snapshot["total"], 4)
                            updates.append(snapshot)
                    time.sleep(0.12)
                p = result.result()
            self.assertTrue(any(t["stage"] != "ready" for t in updates))
            final = self.fetch("/api/progress", req)["progress"]
            self.assertEqual((final["ordinal"], final["stage"], final["minute"]), (4, "ready", 30))
            self.assertEqual(sorted(t["ordinal"] for t in updates), [t["ordinal"] for t in updates])
            total = 135248 if mode == "drain" else 62709
            self.assertEqual(p["sized"], total)
            self.assertEqual(len(p["choices"]), 4)
            self.fetch("/api/frame", dict(req, plan="verified", t=0), expected=400)
            for minute in (30, 0, 27, 4, 4):
                raw = self.fetch("/api/frame", dict(req, plan="wait", t=minute))
                magic, n, width, count = struct.unpack_from("<4sIII", raw)
                self.assertEqual((magic, n, width), (b"TID2", total, 4 if mode == "drain" else 3))
                self.assertEqual(len(raw), 16 + 4 * n * width + 8 * count)
            self.fetch("/api/frame", dict(req, plan="wait", t=31), expected=400)
            if mode == "drain":
                a = self.fetch("/api/wave", req)
                self.assertIn(a["check"]["status"], ("running", "done"))
                audit = CASES[token].audit
        finally:
            self.fetch("/api/close", req)
        if mode == "drain":
            audit.thread.join(timeout=18)
            self.assertFalse(audit.thread.is_alive())
            self.assertIn(audit.summary()["status"], ("cancelled", "done"))
        self.fetch("/api/step", dict(req, step=1), expected=400)
        return r["status"]

    def test_concurrent_modes_without_shared_answers(self):
        with ThreadPoolExecutor(2) as tp:
            self.assertEqual(list(tp.map(self.roundtrip, ["drain", "supply"])), ["located", "located"])
        self.assertFalse(CASES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
