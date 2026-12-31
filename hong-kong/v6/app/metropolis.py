"""TIDE HK v6 · citywide 2D and 3D scenes. Loopback, no remote service or writes to a repository."""

from __future__ import annotations
import sys
import argparse
import atexit
import gzip
import json
import logging
import os
import secrets
import threading
import time
import traceback
import webbrowser
from urllib.parse import unquote, urlsplit, parse_qs
from http.server import ThreadingHTTPServer
import drain
import supply
import weather
from common import ROOT
from service import Handler, MIMES, inspect_asset, command as legacy
from city_map import CITY, MAX_SITES, MODES, arrays, mode_name, PARAMS
from city_native import lib
from city_plans import Outlook
from outlook_packet import encode
from city_audit import Background
from city_plant import District, Diagnosis
from adaptive_plant import AdaptiveJob

PORT = 8906
LOG = logging.getLogger(__name__)
CASES = {}
GUARD = threading.Lock()
MAX_SESSIONS = 8
IDLE_TTL = 1800
MISSING_CLIENT = 180
SOLVES = threading.BoundedSemaphore(2)


def close_all(resources):
    """Attempt every cleanup before reporting failures to the caller."""
    errors = []
    for resource in resources:
        if resource is not None:
            try:
                resource.close()
            except Exception as exc:
                errors.append(exc)
    if errors:
        raise ExceptionGroup("Session cleanup failed", errors)


def public(report, mode=None):
    result = {k: v for k, v in report.items() if k not in ("env", "ask")}
    ask = report.get("ask")
    if ask and mode:
        # Display an evenly spaced sample from the requested public station
        # indices only. Never mix setup pins into the in-progress map.
        pairs = arrays(mode + "_survey")["pairs"]
        samples = ask[:: max(1, (len(ask) + 319) // 320)]
        result["targets"] = [int(pairs[k[0] if isinstance(k, list) else k, 0]) for k in samples]
    return result


class Case:
    def __init__(self, config, *, locked=None):
        self.lock = threading.RLock()
        self.mode = mode_name(config["mode"])
        self.plant = locked[0] if locked else District.create(config)
        self.origin = locked[3] if locked else None
        self.noise_pct = 100
        self.availability = config.get("availability", 100)
        if type(self.availability) is not int or not 0 <= self.availability <= 100:
            raise ValueError("Invalid sensor availability")
        self.layout_seed = locked[2] if locked else secrets.token_hex(32)
        # Interactive clients request a standard inspection. Frozen benchmark
        # protocols remain available to the regression harness.
        self.profile = "adaptive" if "availability" in config else config.get("profile", "baseline")
        if self.profile not in ("adaptive", "selective", "baseline", "sparse"):
            raise ValueError("Unknown profile")
        if self.profile == "sparse":
            from hydraulic_rank import COVERAGES, OUTAGES

            self.coverage = config.get("coverage", 10)
            self.offline = config.get("offline", 20)
            if (
                type(self.coverage) is not int
                or self.coverage not in COVERAGES
                or type(self.offline) is not int
                or self.offline not in OUTAGES
            ):
                raise ValueError("Invalid coverage or outage percentage")
        self.six = bool(locked and (locked[1].report.get("selection") or {}).get("generation") == 6)
        self.job = locked[1] if locked else self.inspect(self.plant)
        self.review = self.secondary = self.plan = self.archive = self.audit = None
        self.touched = time.monotonic()
        self.round = 1
        self.closed = False
        self.progress = None

    def inspect(self, plant):
        if self.six and self.profile == "adaptive":
            from six_review import Review

            return Review(plant, self.availability, self.layout_seed, self.noise_pct)
        if self.availability < 100 or self.noise_pct != 100:
            from standard_job import StandardJob

            return StandardJob(plant, self.availability, self.layout_seed, self.noise_pct)
        if self.profile == "sparse":
            from field_job import SearchJob

            return SearchJob(plant, self.coverage, self.offline)
        return Diagnosis(plant) if self.profile == "baseline" else AdaptiveJob(plant, self.profile)

    def close(self):
        with self.lock:
            self.closed = True
            try:
                close_all((self.audit, self.job, self.review))
            finally:
                self.plan = None

    def require(self):
        if self.plan is None:
            raise ValueError("Forecast not ready")
        return self.plan

    def reporter(self, job):
        # Replace an immutable public snapshot. Progress must be readable while
        # the solver owns the case lock. No hidden plant fields cross this API.
        def update(plan=None, ordinal=0, total=0, stage="queue", minute=None):
            self.progress = dict(
                job=job, plan=plan, ordinal=ordinal, total=total, stage=stage, minute=minute
            )

        update()
        return update

    def handle(self, verb, req):
        if verb == "progress":
            if self.closed or req.get("round", 1) != self.round:
                raise ValueError("Outdated round")
            return dict(progress=self.progress)
        with self.lock:
            if self.closed:
                raise ValueError("Session closed")
            self.touched = time.monotonic()
            if verb == "alive":
                return dict(alive=True)
            if req.get("round", 1) != self.round:
                raise ValueError("Outdated round")
            if verb == "step":
                if req.get("step") == self.job.report["steps"]:
                    self.job.step()
                return public(self.job.report, self.mode)
            if verb == "predict":
                if self.availability == 0:
                    raise ValueError("Forecast unavailable without any observations")
                if not self.plan:
                    forecast = Outlook(self.mode, self.job.report)
                    report = self.reporter("predict")
                    with SOLVES:
                        self.plan = forecast.solve(report)
                return self.plan.summary()
            if verb == "execute":
                if self.plant is None:
                    raise ValueError("Reveal and verify before executing")
                key = req["plan"]
                if not self.archive:
                    plan = self.require()
                    if key not in plan.actions or key == "wait":
                        raise ValueError("No such intervention")
                    report = self.reporter("execute")
                    with SOLVES:
                        verification, remain = plan.replay(key, self.plant.result(), report)
                    coords = self.plant.coords.copy()
                    coords[remain == 0] = self.plant.mid[remain == 0]
                    local = self.plant.local.copy()
                    if self.mode == "drain":
                        local[remain == 0] = self.plant.env[remain == 0]
                    secondary = District(
                        self.mode,
                        remain,
                        self.plant.env,
                        coords,
                        local if self.mode == "drain" else None,
                    )
                    self.review = self.inspect(secondary)
                    if self.profile == "sparse":
                        from work_review import ReturnVisits

                        self.review = ReturnVisits(self.review, plan.actions[key]["work"])
                    self.secondary = secondary
                    self.archive = verification
                if key != self.archive["id"]:
                    raise ValueError("Already executed")
                return dict(id=key, report=public(self.review.report, self.mode))
            if verb == "review":
                if not self.review:
                    raise ValueError("Execute an intervention first")
                if req.get("step") == self.review.report["steps"]:
                    self.review.step()
                return dict(
                    report=public(self.review.report, self.mode),
                    verification=self.archive if not self.review.report["pending"] else None,
                )
            if verb == "follow":
                if not self.review or self.review.report["status"] not in ("located", "partial"):
                    raise ValueError("No remaining diagnosis")
                self.job.close()
                self.plant = self.secondary
                self.job = self.review
                if self.audit:
                    self.audit.close()
                self.secondary = self.archive = self.plan = self.review = self.audit = None
                self.progress = None
                self.round += 1
                return dict(report=public(self.job.report, self.mode), round=self.round)
            plan = self.require()
            if verb == "wave":
                if self.mode != "drain":
                    raise ValueError("Drainage only")
                if self.audit is None:
                    self.audit = Background(plan.world)
                return dict(check=self.audit.summary())
            if verb == "frame":
                key = req["plan"]
                if key == "verified" and (not self.review or self.review.report["pending"]):
                    raise ValueError("Review required")
                return encode(plan.results[key], req["t"])
        # Independent optional analyses cannot stall time scrubbing or cancellation.
        with SOLVES:
            if verb == "limits":
                return dict(range=plan.sensitivity())

        raise ValueError("Unknown command")


def clean(force=False, need_slot=False):
    """A live tab renews its lease even while an inspection is paused.
    If a crashed browser missed pagehide, reclaim the oldest abandoned
    session under pressure. Never evict a busy solver or a recent client.
    """
    now = time.monotonic()
    old = []
    with GUARD:
        ordered = sorted(CASES.items(), key=lambda row: row[1].touched)
        for key, case in ordered:
            timeout = MISSING_CLIENT if need_slot and len(CASES) >= MAX_SESSIONS else IDLE_TTL
            if force:
                old.append(CASES.pop(key))
            elif now - case.touched > timeout and case.lock.acquire(blocking=False):
                try:
                    if now - case.touched > timeout:
                        case.closed = True
                        old.append(CASES.pop(key))
                finally:
                    case.lock.release()
    close_all(old)


atexit.register(clean, True)


def register(factory):
    clean(need_slot=True)
    with GUARD:
        if len(CASES) >= MAX_SESSIONS:
            raise ValueError("Close an older simulation first")
    case = factory()
    token = secrets.token_urlsafe(20)
    with GUARD:
        if len(CASES) >= MAX_SESSIONS:
            case.close()
            raise ValueError("Close an older simulation first")
        CASES[token] = case
    return dict(token=token, round=case.round, report=public(case.job.report, case.mode))


def command(verb, req):
    if verb == "refresh":
        return legacy("refresh", {})
    if verb == "start":
        return register(lambda: Case(req))
    token = req["token"]
    with GUARD:
        item = CASES.get(token)
        if verb == "close":
            CASES.pop(token, None)
    if verb == "close":
        if item:
            item.close()
        return dict(closed=True)
    if item is None:
        raise ValueError("Session expired")
    return item.handle(verb, req)


def snapshot_data():
    with weather.LOCK:
        return [dict(**weather.meta(k, q), samples=q["samples"]) for k, q in weather.INDEX.items()]


class MapHandler(Handler):
    server_version = "TIDE/6"

    def reader(self):
        parts = urlsplit(self.path)
        path = unquote(parts.path)
        args = parse_qs(parts.query)
        if path.startswith("/blind/") or path in (
            "/challenge",
            "/home",
            "/",
            "/index.html",
            "/city.html",
            "/adaptive.html",
            "/simulation",
        ):
            from blind_web import display_get

            # Old bookmarks open the sole challenge lobby. No independent simulator.
            return display_get(self, path if path.startswith("/blind/") else "/", args)
        if path in ("/adaptive.js", "/city.js", "/blind.js", "/blind.html"):
            return self.reply({}, 404)
        if path == "/api/health":
            return self.reply(
                dict(
                    status="ok",
                    district="Hong Kong",
                    version=4,  # Unchanged district service schema.
                    edition="TIDE Hong Kong v6",
                    solverGeneration=6,
                    profiles=["standard"],
                    sensorAvailability=True,
                    challengeOnly=True,
                    signedWeather=True,
                    preRevealForecast=True,
                    verifiedInterventions=True,
                    horizons={"district": 30, "local": 120},
                    districts=len(PARAMS["districts"]),
                    links={k: len(arrays(k)["a"]) for k in MODES},
                    maxSites=MAX_SITES,
                    epanet=supply.version(),
                    swmm=drain.version(),
                    routing=lib().tide_version(),
                )
            )
        if path == "/api/projection":
            return self.reply(PARAMS)
        if path == "/api/network":
            mode = mode_name(parse_qs(parts.query)["mode"][0])
            return self.emit((CITY / (mode + ".json.gz")).read_bytes(), MIMES[".json"], gzip=True)
        if path == "/api/snapshots":
            return self.reply(snapshot_data())
        if path == "/api/asset":
            rows = inspect_asset(parse_qs(parts.query).get("q", [""])[0])
            return self.reply([{k: v for k, v in row.items() if k != "active"} for row in rows])
        if path.startswith("/api/") or path in ("/zones.json", "/app.js"):
            return self.reply({}, 404)
        return super().reader()

    def do_POST(self):
        reject = (
            403
            if not self.safe()
            else 415
            if self.headers.get_content_type() != "application/json"
            else None
        )
        if reject:
            # Closing with an unread payload can reset the loopback connection
            # on Windows before the peer receives the rejection. Drain only
            # small, bounded bodies. Never decode or dispatch these requests.
            self.close_connection = True
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if 0 < n <= 49152 and not self.headers.get("Transfer-Encoding"):
                    self.connection.settimeout(1.0)
                    self.rfile.read(n)
            except ValueError, OSError:
                pass
            return self.reply({}, reject)
        if self.path.startswith("/blind/after/"):
            from aftercare import serve

            return serve(self)
        if self.path.startswith("/blind/"):
            from blind_web import display_post

            return display_post(self)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 1 < n <= 49152:
                raise ValueError("Invalid request size")
            data = json.loads(self.rfile.read(n))
            if type(data) is not dict:
                raise ValueError("Expected an object")
            path = urlsplit(self.path).path
            if not path.startswith("/api/") or (
                not getattr(self.server, "regression", False) and path != "/api/refresh"
            ):
                return self.reply({}, 404)
            result = command(path[5:], data)
            if isinstance(result, bytes):
                return self.emit(
                    gzip.compress(result, compresslevel=1, mtime=0),
                    "application/octet-stream",
                    gzip=True,
                )
            return self.reply(result)
        except (KeyError, ValueError, TypeError, IndexError, OverflowError) as e:
            return self.reply(dict(error=str(e)[:96]), 400)
        except ConnectionResetError, BrokenPipeError, ConnectionAbortedError:
            pass
        except Exception:
            traceback.print_exc()
            self.reply(dict(error="simulation"), 500)


class Local(ThreadingHTTPServer):
    request_queue_size = 64
    daemon_threads = True
    last = 0.0

    def service_actions(self):
        if time.monotonic() - self.last > 30:
            self.last = time.monotonic()
            try:
                clean()
            except Exception:
                LOG.exception("Periodic session cleanup failed")
            if "blind_web" in sys.modules:
                try:
                    from blind_web import housekeeping

                    housekeeping()
                except Exception:
                    LOG.exception("Periodic blind housekeeping failed")


def launch():
    sys.modules.setdefault("metropolis", sys.modules[__name__])
    parser = argparse.ArgumentParser(
        description="TIDE Hong Kong v6 - autonomous water network diagnosis"
    )
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--test-records", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.test_records:
        import blind_room
        import chamber

        chamber.INSTANCE = "browser-" + str(args.port)
        blind_room.RECORDS = ROOT / ".run" / "browser-runs"
    import lowbox

    lowbox.enable_cleanup()
    lib()
    drain.version()
    supply.version()
    try:
        srv = Local(("127.0.0.1", args.port), MapHandler)
    except OSError:
        if args.port != PORT:
            raise
        srv = Local(("127.0.0.1", 0), MapHandler)
    if not args.test_records:
        import chamber

        chamber.INSTANCE = "display-" + str(srv.server_port)
    url = f"http://127.0.0.1:{srv.server_port}/"
    print(
        "TIDE Hong Kong v6   |   "
        + url
        + "\nHong Kong blind diagnosis. Close this window or press Ctrl+C to stop.",
        flush=True,
    )
    if not args.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        if "blind_room" in sys.modules:
            from blind_room import shutdown

            shutdown()
        clean(True)


if __name__ == "__main__":
    launch()
