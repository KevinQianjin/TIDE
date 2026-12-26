"""Local map tiles, attributed reference data and same-origin static assets."""

import json
import re
import sqlite3
import traceback
import urllib.error
from contextlib import closing
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit, unquote
from common import DATA, WEB
import weather


def connect(name):
    return sqlite3.connect((DATA / name).as_uri() + "?mode=ro&immutable=1", uri=True)


def inspect_asset(query):
    q = query.upper().strip()
    if not re.fullmatch("[A-Z0-9]{2,24}", q):
        return []
    with closing(connect("index.sqlite")) as db:
        data = db.execute(
            "SELECT id,kind,feature FROM asset WHERE id>=? AND id<? ORDER BY id LIMIT 15",
            (q, q + "~"),
        ).fetchall()
    return [dict(id=i, kind=t, **json.loads(txt)) for i, t, txt in data]


def command(action, data):
    if action == "refresh":
        try:
            return weather.refresh()
        except (OSError, TimeoutError, ValueError, urllib.error.URLError):
            return dict(unavailable=True)
    raise ValueError("Unknown request")


MIMES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".geojson": "application/geo+json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
    ".woff2": "font/woff2",
    ".png": "image/png",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "TIDE"

    def log_message(self, *args):
        pass

    def safe(self):
        host = self.headers.get("Host", "")
        if host not in (
            "127.0.0.1:" + str(self.server.server_port),
            "localhost:" + str(self.server.server_port),
        ):
            return False
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            return False
        if self.headers.get("Origin") not in (None, "http://" + host):
            return False
        return True

    def emit(self, raw, mime, code=200, gzip=False, cached=False):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "private, max-age=3600" if cached else "no-store")
        if mime == "application/pdf":
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'; base-uri 'none'")
        else:
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self' blob:; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; worker-src 'self' blob:; font-src 'self'; connect-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
            )
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        if gzip:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        if raw:
            try:
                self.wfile.write(raw)
            except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                pass

    def reply(self, obj, status=200):
        self.emit(
            json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode(
                "utf8"
            ),
            MIMES[".json"],
            status,
        )

    def do_GET(self):
        if not self.safe():
            return self.reply({}, 403)
        try:
            self.reader()
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            pass
        except (KeyError, ValueError, TypeError, IndexError):
            self.reply({}, 400)
        except Exception:
            traceback.print_exc()
            self.reply({"error": "read"}, 500)

    def water_reference(self):
        local = DATA / "raw" / "TungShingLei.pdf"
        if local.is_file():
            return self.emit(local.read_bytes(), "application/pdf", cached=True)
        # Public distributions link to the original report on explicit request.
        self.send_response(302)
        self.send_header(
            "Location",
            "https://www.devb.gov.hk/filemanager/en/content_2428/LSPS002_Appendix%20H_WSIA.pdf#page=14",
        )
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def reader(self):
        url = urlsplit(self.path)
        path = unquote(url.path)
        if path == "/reference/water.pdf":
            return self.water_reference()
        match = re.fullmatch(r"/tiles/(\d{1,2})/(\d{1,6})/(\d{1,6})\.pbf", path)
        if match:
            z, x, y = map(int, match.groups())
            if z < 8 or z > 16:
                return self.emit(b"", "application/x-protobuf", 204)
            with closing(connect("HongKong.mbtiles")) as db:
                row = db.execute(
                    "SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=?",
                    (z, x, (1 << z) - 1 - y),
                ).fetchone()
            return self.emit(
                row[0] if row else b"",
                "application/vnd.mapbox-vector-tile",
                200 if row else 204,
                gzip=bool(row),
                cached=True,
            )
        filename = "index.html" if path == "/" else path.lstrip("/")
        if filename == "figure3.png" and not (WEB / filename).is_file():
            filename = "plan-guide.png"
        file = (WEB / filename).resolve()
        if not file.is_relative_to(WEB) or file.suffix not in MIMES or not file.is_file():
            return self.reply({}, 404)
        self.emit(file.read_bytes(), MIMES[file.suffix], cached=file.parent.name == "vendor")
