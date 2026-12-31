"""Standalone trusted judge console. Run this on the JUDGE'S computer.

Only a pinned display address receives signed protocol messages. The private
world, field solver and secret signing key are never sent to that address
before the judge explicitly signs the opening. No database or background sync.
"""

import argparse
import http.client
import ipaddress
import json
import threading
import webbrowser
from urllib.parse import urlsplit, parse_qs
from service import Handler
from blind_web import JudgeServer, allowed, read_json, read_asset, private, file_page, MAX_BYTES
from receipts import hexd, require, canonical, digest
from blind_room import JUDGE_VERBS
from challenge_sensor import JudgeDevice


def address(link):
    require(isinstance(link, str) and len(link) < 700)
    p = urlsplit(link.strip())
    require(
        p.scheme == "http" and not p.query and not p.username and not p.password and p.path == "/judge"
    )
    require(p.hostname == "127.0.0.1" or private(p.hostname))
    require(type(p.port) is int and 1024 <= p.port <= 65535)
    room, invite, pub = p.fragment.split(".")
    require(hexd(invite, 48))
    return str(ipaddress.ip_address(p.hostname)), p.port, hexd(room, 32), hexd(pub)


class Relay:
    def __init__(self):
        self.lock = threading.RLock()
        self.target = None
        self.device = None
        self.state = None
        self.cache = {}
        self.anchor = None

    def forward(self, action, body=None):
        with self.lock:
            ip, port, room, pub = self.target
            require(action in ("state", "judge"))
            if body is not None:
                require(body.get("room") == room and body.get("action") in JUDGE_VERBS)
            path = "/blind/state?room=" + room if action == "state" else "/blind/judge"
            conn = http.client.HTTPConnection(ip, port, timeout=120)
            try:
                if action == "state":
                    conn.request("GET", path)
                else:
                    conn.request(
                        "POST",
                        path,
                        body=canonical(body).encode("ascii"),
                        headers={"Content-Type": "application/json"},
                    )
                response = conn.getresponse()
                require(response.status == 200, "Pairing or update failed")
                packet = json.loads(response.read(MAX_BYTES))
                require(packet["common"]["room"] == room and packet["common"]["server"] == pub)
                self.state = packet
                if packet["state"] in ("failed", "closed", "received", "revealed"):
                    self.device = None
                    self.cache.clear()
                return packet
            finally:
                conn.close()

    def pair(self, link):
        with self.lock:
            self.target = address(link)
            state = self.forward("state")
            self.device = None
            self.anchor = None
            self.cache.clear()
            return state

    def instrument(self, data):
        # Only the loopback judge can invoke this endpoint. The public HTTP
        # handler has no route to this controller, not even on the same PC.
        with self.lock:
            state = self.state
            require(state is not None and state["state"] == "running" and not state["paused"])
            require(state["common"]["hardware"] == "sparse")
            require(set(data) == {"first", "head", "requests"} and data["head"] == state["head"])
            setup = data["first"]
            require(digest(canonical(setup)) == state["seal"] and setup["room"] == self.target[2])
            requests = data["requests"]
            j = state["count"]
            require(len(requests) == j + 1 <= 204 and requests[j] == state["request"])
            require(
                all(
                    set(r) == {"site", "ask"} and r["ask"] == [] and type(r["site"]) is int
                    for r in requests
                )
            )
            require(requests[0]["site"] == -4 and all(r["site"] >= 0 for r in requests[1:]))
            if self.device is None or self.anchor != state["seal"]:
                self.device = JudgeDevice(
                    setup["mode"], setup["b"] or setup["a"], setup["salt"], "sparse"
                )
                self.cache = {}
                self.anchor = state["seal"]
            for i, request in enumerate(requests):
                if i not in self.cache:
                    self.cache[i] = (request, self.device.read(request, i))
                require(request == self.cache[i][0], "The original request sequence is required")
            return self.cache[j][1]

    def outlook(self, h):
        from aftercare import PREFIX, FIELDS

        body = read_json(h, 1024)
        verb = h.path[len(PREFIX) :]
        require(verb in FIELDS)
        with self.lock:
            require(self.state and self.state["state"] in ("received", "revealed") and self.target)
            ip, port, room, _ = self.target
            require(body.get("room") == room)
            fields = ({"signature"} if verb == "open" else {"token", "round"}) | {"room"} | FIELDS[verb]
            require(set(body) == fields)
        # Never hold the relay lock during a solve. Progress and playback stay responsive.
        conn = http.client.HTTPConnection(ip, port, timeout=300)
        try:
            conn.request(
                "POST",
                PREFIX + verb,
                body=canonical(body).encode("ascii"),
                headers={"Content-Type": "application/json"},
            )
            response = conn.getresponse()
            require(response.status == 200)
            data = response.read(MAX_BYTES + 1)
            require(len(data) <= MAX_BYTES)
            if verb == "frame":
                require(response.getheader("Content-Encoding") == "gzip")
                return h.emit(data, "application/octet-stream", gzip=True)
            return h.reply(json.loads(data))
        finally:
            conn.close()


class Client(Handler):
    server_version = "TIDE private solver"

    def safe(self):
        return allowed(self)

    def reader(self):
        u = urlsplit(self.path)
        if u.path in ("/", "/judge", "/pair"):
            return file_page(self)
        if u.path == "/blind/info":
            return self.reply(dict(role="companion", solver=True))
        if u.path == "/blind/state":
            try:
                return self.reply(self.server.relay.forward("state"))
            except OSError, ValueError, TypeError, KeyError, http.client.HTTPException:
                return self.reply({}, 409)
        return read_asset(self, u.path, parse_qs(u.query))

    def do_POST(self):
        if not self.safe():
            self.close_connection = True
            return self.reply({}, 403)
        try:
            if self.path == "/api/refresh":
                from blind_web import refresh_weather

                return refresh_weather(self)
            if self.path.startswith("/blind/after/"):
                return self.server.relay.outlook(self)
            body = read_json(self, MAX_BYTES)
            relay = self.server.relay
            if self.path == "/pair":
                return self.reply(relay.pair(body["url"]))
            if self.path == "/blind/judge":
                return self.reply(relay.forward("judge", body))
            if self.path == "/instrument":
                return self.reply(relay.instrument(body))
            return self.reply({}, 404)
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            OverflowError,
            RuntimeError,
            ArithmeticError,
            http.client.HTTPException,
        ):
            return self.reply(dict(error="Could not complete signed step"), 409)


def launch():
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8916)
    p.add_argument("--no-browser", action="store_true")
    a = p.parse_args()
    with JudgeServer(("127.0.0.1", a.port), Client) as srv:
        srv.relay = Relay()
        url = f"http://127.0.0.1:{srv.server_port}/pair"
        print("TIDE | Judge workstation |", url, flush=True)
        if not a.no_browser:
            webbrowser.open(url)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    launch()
