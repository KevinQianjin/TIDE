"""Narrow HTTP routes. A second origin handles judge messages only.

No automatic LAN binding. A deliberate operator action is required to share
the restricted judge page on one private IPv4 interface. No file uploads.
"""

import time
from functools import lru_cache
import gzip
import ipaddress
import json
import secrets
import socket
import struct
import threading
import traceback
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from service import Handler
from common import WEB
from receipts import require, hexd
from city_map import CITY, arrays, mode_name
import blind_room as game

STATIC = {
    "/style.css": "text/css; charset=utf-8",
    "/city.css": "text/css; charset=utf-8",
    "/adaptive.css": "text/css; charset=utf-8",
    "/hydrants.json": "application/json",
    "/reservoirs.json": "application/json",
    "/waterworks.json": "application/json",
    "/focus.json": "application/json",
    "/figure3.png": "image/png",
    "/vendor/maplibre-gl.mjs": "text/javascript; charset=utf-8",
    "/vendor/maplibre-gl-worker.mjs": "text/javascript; charset=utf-8",
    "/vendor/maplibre-gl-shared.mjs": "text/javascript; charset=utf-8",
    "/vendor/maplibre-gl.css": "text/css; charset=utf-8",
    "/relief.json": "application/json",
    "/tide.js": "text/javascript; charset=utf-8",
    "/blindRemote.js": "text/javascript; charset=utf-8",
    "/blind.css": "text/css; charset=utf-8",
    "/mark.svg": "image/svg+xml",
    "/vendor/manrope.woff2": "font/woff2",
    "/places.json": "application/json",
    "/relief.webp": "image/webp",
    "/district.geojson": "application/json",
}
MAX_BYTES = 14 * 1024 * 1024
SERVICES = {}
LOCK = threading.RLock()


def private(ip):
    addr = ipaddress.ip_address(ip)
    return addr.version == 4 and any(
        addr in ipaddress.ip_network(c) for c in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    )


def interfaces():
    try:
        order = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM)
        return list(dict.fromkeys(r[4][0] for r in order if private(r[4][0])))
    except OSError:
        return []


@lru_cache(2)
def instrument(mode):
    d = arrays(mode + "_survey")
    raw = (
        struct.pack("<II", len(d["scale"]), len(d["pairs"]))
        + d["pairs"].astype("<i4").tobytes()
        + d["scale"].astype("<f8").tobytes()
        + d["mid"].astype("<f8").tobytes()
    )
    return gzip.compress(raw, compresslevel=2, mtime=0)


@lru_cache(2)
def field_data(mode):
    from model_field import binary

    return gzip.compress(binary(mode), compresslevel=2, mtime=0)


@lru_cache(2)
def pulse_data(mode):
    from six_field import calibration

    return gzip.compress(calibration(mode), compresslevel=2, mtime=0)


def file_page(h):
    return h.emit((WEB / "tide.html").read_bytes(), "text/html; charset=utf-8")


def read_asset(h, path, q):
    if path == "/reference/water.pdf":
        return h.water_reference()
    if path == "/figure3.png" and not (WEB / "figure3.png").is_file():
        return h.emit((WEB / "plan-guide.png").read_bytes(), "image/png")
    if path == "/api/snapshots":
        import weather

        with weather.LOCK:
            data = [
                dict(**weather.meta(k, q), samples=q["samples"]) for k, q in weather.INDEX.items()
            ]
        return h.reply(data)
    if path == "/blind/scene":
        scene = WEB / "hk-scene.bin"
        if not scene.is_file():
            return h.reply({}, 404)
        return h.emit(scene.read_bytes(), "application/octet-stream", cached=True)
    if path == "/blind/atlas":
        return h.emit((WEB / "atlas.bin").read_bytes(), "application/octet-stream", cached=True)
    if path in STATIC:
        return h.emit((WEB / path[1:]).read_bytes(), STATIC[path], cached=path.startswith("/vendor/"))
    if path == "/api/network":
        mode = mode_name(q["mode"][0])
        return h.emit(
            (CITY / (mode + ".json.gz")).read_bytes(), "application/json", gzip=True, cached=True
        )
    if path == "/api/projection":
        return h.emit((CITY / "projection.json").read_bytes(), "application/json", cached=True)
    if path == "/blind/excitation":
        return h.emit(
            pulse_data(mode_name(q["mode"][0])), "application/octet-stream", gzip=True, cached=True
        )
    if path == "/blind/field":
        return h.emit(
            field_data(mode_name(q["mode"][0])), "application/octet-stream", gzip=True, cached=True
        )
    if path == "/blind/instrument":
        return h.emit(
            instrument(mode_name(q["mode"][0])), "application/octet-stream", gzip=True, cached=True
        )
    return h.reply({}, 404)


def allowed(h):
    host = h.headers.get("Host", "")
    required = h.server.server_address[0] + ":" + str(h.server.server_port)
    return (
        host == required
        and h.headers.get("Origin") in (None, "http://" + host)
        and h.headers.get("Sec-Fetch-Site") != "cross-site"
    )


def read_json(h, limit):
    h.connection.settimeout(30)
    h.close_connection = True
    require(
        h.headers.get_content_type() == "application/json" and not h.headers.get("Transfer-Encoding")
    )
    require(len(h.headers.get_all("Content-Length", [])) == 1)
    n = int(h.headers["Content-Length"])
    require(1 < n <= limit)
    raw = h.rfile.read(n)
    require(len(raw) == n)
    data = json.loads(raw)
    require(type(data) is dict)
    return data


def deliver(q, data):
    require(set(data) == {"room", "action", "head", "signature", "data", "invite"})
    verb = data["action"]
    require(verb in game.JUDGE_VERBS and data["room"] == q.run)
    require(data["invite"] is None or verb == "join")
    return q.judge_action(verb, data["head"], data["signature"], data["data"], data["invite"])


def download(h, room, kind):
    from blind_export import artifact

    path = artifact(room, kind)
    mime = "application/zip" if kind == "zip" else "application/pdf"
    h.send_response(200)
    h.send_header("Content-Type", mime)
    h.send_header("Content-Length", str(path.stat().st_size))
    h.send_header("Cache-Control", "no-store")
    h.send_header("Content-Disposition", 'attachment; filename="TIDE-' + room[:10] + "." + kind + '"')
    h.send_header("X-Content-Type-Options", "nosniff")
    h.end_headers()
    with path.open("rb") as f:
        while block := f.read(512 * 1024):
            h.wfile.write(block)


def review_read(h, room, q):
    from blind_export import history

    return h.reply(history(room))


def judge_get(h, path, args):
    if path == "/judge":
        return file_page(h)
    if path == "/blind/info":
        return h.reply(dict(role="judge", solver=False))
    if path == "/blind/state":
        room = game.current(args["room"][0])
        return h.reply(room.snapshot(judge=True))
    if path in ("/blind/zip", "/blind/pdf", "/blind/review"):
        room = hexd(args["room"][0], 32)
        require(game.current(room).state == "revealed")
        if path == "/blind/review":
            return review_read(h, room, args)
        return download(h, room, path[7:])
    return read_asset(h, path, args)


def refresh_weather(h):
    # This endpoint accepts no query, coordinates, case ID or arbitrary URLs.
    from service import command

    try:
        require(read_json(h, 64) == {})
        return h.reply(command("refresh", {}))
    except ValueError, TypeError, KeyError, ConnectionError, TimeoutError:
        return h.reply(dict(unavailable=True), 400)


class JudgeServer(ThreadingHTTPServer):
    # A cold judge page requests its map, CSS, instrument and public topology together.
    request_queue_size = 64


class JudgeHandler(Handler):
    server_version = "TIDE judge"

    def safe(self):
        return allowed(self)

    def reader(self):
        u = urlsplit(self.path)
        return judge_get(self, u.path, parse_qs(u.query))

    def do_POST(self):
        if self.safe():
            if self.path == "/api/refresh":
                return refresh_weather(self)
            if self.path.startswith("/blind/after/"):
                from aftercare import serve

                return serve(self, judge=True)
        if not self.safe() or self.path != "/blind/judge":
            self.close_connection = True
            return self.reply({}, 403)
        try:
            data = read_json(self, MAX_BYTES)
            result = deliver(game.current(data["room"]), data)
            return self.reply(result)
        except ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError:
            return self.reply(dict(error="Invalid or stale signed message"), 409)
        except ConnectionError, TimeoutError:
            return
        except Exception:
            traceback.print_exc()
            return self.reply(dict(error="Unsuccessful measurement. No grade issued."), 500)


def endpoint(ip="127.0.0.1"):
    with LOCK:
        if ip not in SERVICES:
            require(ip == "127.0.0.1" or ip in interfaces())
            server = JudgeServer((ip, 0), JudgeHandler)
            SERVICES[ip] = server
            threading.Thread(
                target=server.serve_forever, daemon=True, name="TIDE private origin"
            ).start()
        return "http://" + ip + ":" + str(SERVICES[ip].server_port)


def unshare():
    with LOCK:
        for ip in list(SERVICES):
            if ip == "127.0.0.1":
                continue
            server = SERVICES.pop(ip)
            server.shutdown()
            server.server_close()


def housekeeping():
    game.monitor()
    with LOCK:
        if len(SERVICES) > 1 and not any(
            r.state not in ("closed", "failed") and time.monotonic() - r.live < game.IDLE
            for r in game.ROOMS.values()
        ):
            unshare()


def display_get(h, path, args):
    if path in ("/challenge", "/home", "/", "/index.html"):
        return file_page(h)
    if path == "/blind/info":
        return h.reply(dict(role="display", interfaces=interfaces()))
    if path == "/blind/history":
        from blind_export import recent

        return h.reply(recent())
    if path == "/blind/current":
        with game.GATE:
            r = game.in_progress()
            return h.reply(dict(room=r.run if r else None))
    if path == "/blind/state":
        q = game.current(args["room"][0])
        return h.reply(q.snapshot(since=int(args.get("since", ["0"])[0])))
    if path in ("/blind/zip", "/blind/pdf", "/blind/review"):
        room = hexd(args["room"][0], 32)
        if path == "/blind/review":
            return review_read(h, room, args)
        return download(h, room, path[7:])
    return read_asset(h, path, args)


def display_post(h):
    try:
        data = read_json(h, 1024)
        if h.path == "/blind/create":
            require(set(data) == {"mode", "hardware"})
            local = endpoint()
            result = game.create(data["mode"], data["hardware"])
            unshare()
            return h.reply(dict(result, origin=local))
        if h.path == "/blind/cancel":
            # Only the local display may end an abandoned room. Cancellation
            # never opens the answer, creates a score or replaces a lock.
            require(set(data) == {"room"})
            with game.GATE:
                old = game.current(data["room"])
                with old.guard:
                    require(old is game.in_progress())
                    old.abort("cancelled")
            unshare()
            return h.reply(dict(closed=True))
        require(h.path == "/blind/control")
        q = game.current(data["room"])
        require(secrets.compare_digest(hexd(data["token"], 48), q.op))
        if data["verb"] == "share":
            ip = data["address"]
            require(q.state == "waiting" and ip in interfaces())
            unshare()
            return h.reply(dict(origin=endpoint(ip)))
        if data["verb"] == "local":
            require(q.state == "waiting")
            unshare()
            return h.reply(dict(origin=endpoint()))
        res = q.operator(data["verb"], data["token"])
        if data["verb"] == "close":
            unshare()
        return h.reply(res)
    except ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError:
        return h.reply(dict(error="Invalid or stale display action"), 409)
    except Exception:
        traceback.print_exc()
        return h.reply(dict(error="Local challenge service unavailable"), 500)
