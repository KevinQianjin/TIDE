"""Offline replay and user-initiated HKO refresh. No request ever includes a location."""

import json
import numpy as np
import re
from common import DATA, finite, simple
import csv
import io
import urllib.request
import datetime
import threading
import time
from http.client import HTTPException

URL = "https://data.weather.gov.hk/weatherAPI/hko_data/F3/Gridded_rainfall_nowcast.csv"


class DirectOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Weather feed was redirected")


INDEX = {k["name"]: k for k in json.loads((DATA / "rain.json").read_bytes())}
LOCK = threading.Lock()
REFRESH_LOCK = threading.Lock()
PREVIOUS = {}
EXPECTED = {(x, y) for x, y, _ in INDEX["HKO"]["samples"]}
GAUGE = "https://data.weather.gov.hk/weatherAPI/opendata/hourlyRainfall.php?lang=en"
SITE = json.loads((DATA / "stations.json").read_bytes())


def publish(candidate):
    """Keep sessions pinned to the bulletin the user saw, including across tabs."""
    key = candidate["name"]
    with LOCK:
        old = INDEX.get(key)
        if old:
            if candidate["issued"] <= old["issued"]:
                return
            PREVIOUS[(key, old["issued"])] = old
            if len(PREVIOUS) > 256:
                PREVIOUS.pop(next(iter(PREVIOUS)))
        INDEX[key] = candidate


def add_stations(data=None, key="gauge"):
    pts = SITE["stations"]
    stamp = SITE["obsTime"]
    if data is not None:
        stamp = data["obsTime"]
        values = {v["automaticWeatherStation"]: str(v["value"]) for v in data["hourlyRainfall"]}
        pts = [
            dict(p, mm=float(values[n]) if values.get(n, "").replace(".", "", 1).isdigit() else None)
            for p in pts
            for n in [p["name"][1]]
        ]
    known = [[*p["point"], p["mm"]] for p in pts if p["mm"] is not None and 0 <= p["mm"] < 500]
    if len(known) < 2:
        return False
    dt = datetime.datetime.fromisoformat(stamp)
    publish(
        dict(
            name=key,
            observed=True,
            stations=pts,
            issued=dt.strftime("%Y%m%d%H%M"),
            end=dt.strftime("%Y%m%d%H%M"),
            samples=known,
        )
    )
    return True


add_stations()


def download(opener, url, seconds, limit):
    # A socket timeout alone is not an elapsed-time budget on a slow transfer.
    deadline = time.monotonic() + seconds
    payload = bytearray()
    with opener.open(url, timeout=min(seconds, 9)) as r:
        while True:
            if time.monotonic() >= deadline:
                raise TimeoutError("HKO response timeout")
            block = r.read1(min(65536, limit + 1 - len(payload)))
            if not block:
                break
            payload.extend(block)
            if len(payload) > limit:
                raise ValueError("Unexpected HKO response size")
        if r.length:
            raise ValueError("Incomplete HKO response")
    return bytes(payload)


def refresh():
    if not REFRESH_LOCK.acquire(blocking=False):
        return dict(unavailable=True)
    try:
        opener = urllib.request.build_opener(DirectOnly)
        candidate = parse_grid(download(opener, URL, 48, 5500000))
        publish(candidate)
        try:
            add_stations(json.loads(download(opener, GAUGE, 6, 140000)), key="stations")
        except OSError, ValueError, KeyError, TypeError, HTTPException:
            pass
        return meta("updated")
    except HTTPException, csv.Error:
        return dict(unavailable=True)
    finally:
        REFRESH_LOCK.release()


def parse_grid(b):
    source = csv.reader(io.StringIO(b.decode("utf-8-sig")))
    header = next(source, [])
    if len(header) != 5 or "Nowcast" not in header[-1]:
        raise ValueError("Unexpected HKO schema")
    samples = []
    issued = end = None
    seen = set()
    for row in source:
        if not row:
            continue
        if len(row) != 5:
            raise ValueError("Malformed HKO record")
        lat, lon, mm = map(float, row[2:5])
        if 113.77 < lon < 114.55 and 22.1 < lat < 22.61 and 0 <= mm <= 400:
            if issued and issued != row[0]:
                raise ValueError("Mixed forecast times")
            if issued is None:
                issued = row[0]
                end = (
                    datetime.datetime.strptime(issued, "%Y%m%d%H%M") + datetime.timedelta(minutes=30)
                ).strftime("%Y%m%d%H%M")
            if row[1] != end:
                continue
            if (lon, lat) in seen:
                raise ValueError("Duplicated HKO cell")
            seen.add((lon, lat))
            samples.append([lon, lat, mm])
    # Each bundled bulletin contains the same 1,160-cell territory grid. Fail closed
    # on a partial transfer or a changed grid; preserve the last usable snapshot.
    if seen != EXPECTED or not re.fullmatch("[0-9]{12}", issued or ""):
        raise ValueError("Incomplete weather grid")
    if datetime.datetime.strptime(end, "%Y%m%d%H%M") - datetime.datetime.strptime(
        issued, "%Y%m%d%H%M"
    ) != datetime.timedelta(minutes=30):
        raise ValueError("Unexpected forecast horizon")
    return dict(name="updated", issued=issued, end=end, samples=samples)


def meta(k, q=None):
    if q is None:
        q = INDEX[k]
    return {name: q[name] for name in ("name", "issued", "end", "observed", "stations") if name in q}


def freeze_bulletin(q):
    """Portable integer record. The first 30-minute grid and hourly gauges have different units."""
    return dict(
        name=q["name"],
        issued=q["issued"],
        end=q["end"],
        observed=bool(q.get("observed")),
        samples=[[round(x * 1e7), round(y * 1e7), round(r * 1000)] for x, y, r in q["samples"]],
    )


def open_bulletin(q):
    """Validate geometry and units offline. A receipt binds the data; it does not certify HKO authorship."""
    if type(q) is not dict or set(q) != {"name", "issued", "end", "observed", "samples"}:
        raise ValueError("Invalid rainfall record")
    gauge = q["observed"]
    tag = q["name"]
    if type(gauge) is not bool or tag not in (
        ("gauge", "stations")
        if gauge
        else ("HKO", "updated", "archive", "archive2", "archive3", "archive4")
    ):
        raise ValueError("Unknown rainfall source")
    for k in ("issued", "end"):
        if not isinstance(q[k], str) or not re.fullmatch(r"[0-9]{12}", q[k]):
            raise ValueError("Invalid rainfall timestamp")
    dt = datetime.datetime.strptime(q["issued"], "%Y%m%d%H%M")
    if (dt + datetime.timedelta(minutes=0 if gauge else 30)).strftime("%Y%m%d%H%M") != q["end"]:
        raise ValueError("Invalid rainfall interval")
    positions = [r["point"] for r in SITE["stations"]] if gauge else EXPECTED
    remaining = {(round(x * 1e7), round(y * 1e7)) for x, y in positions}
    rows = q["samples"]
    if not isinstance(rows, list) or not (2 if gauge else len(remaining)) <= len(rows) <= len(remaining):
        raise ValueError("Invalid rainfall size")
    points = []
    for row in rows:
        if type(row) is not list or len(row) != 3 or not all(type(x) is int for x in row):
            raise ValueError("Malformed rainfall row")
        x, y, value = row
        if (x, y) not in remaining or not 0 <= value <= (500000 if gauge else 400000):
            raise ValueError("Invalid or duplicated rainfall sample")
        remaining.remove((x, y))
        points.append([x / 1e7, y / 1e7, value / 1000])
    return dict(q, samples=points)


def colocated(points, source):
    """Inverse-distance weights over exactly four nearest valid observations.
    Regular grids need at most the Cartesian product of the four closest values
    on each axis. The irregular gauges use an exhaustive search instead.
    """
    xyz = np.array(source["samples"], float)
    pts = np.asarray(points, float)
    if not len(pts):
        return np.empty(0, float)
    x, y = np.unique(xyz[:, 0]), np.unique(xyz[:, 1])
    grid = len(xyz) == len(x) * len(y) and len(x) >= 4 and len(y) >= 4
    if grid:
        idx = np.empty((len(y), len(x)), int)
        idx[np.searchsorted(y, xyz[:, 1]), np.searchsorted(x, xyz[:, 0])] = np.arange(len(xyz))
    out = np.empty(len(pts), float)
    for start in range(0, len(pts), 8192):
        a = pts[start : start + 8192]
        if grid:
            xs = np.argpartition(np.abs(a[:, 0, None] - x), 3, axis=1)[:, :4]
            ys = np.argpartition(np.abs(a[:, 1, None] - y), 3, axis=1)[:, :4]
            hit = idx[ys[:, :, None], xs[:, None, :]].reshape(len(a), 16)
            lon, lat = xyz[hit, 0], xyz[hit, 1]
        else:
            lon, lat = xyz[None, :, 0], xyz[None, :, 1]
        d2 = ((a[:, 0, None] - lon) * 102915) ** 2 + ((a[:, 1, None] - lat) * 110735) ** 2
        nearest = np.argpartition(d2, min(3, d2.shape[1] - 1), axis=1)[:, :4]
        w = 1 / np.maximum(np.take_along_axis(d2, nearest, axis=1), 1.0)
        if grid:
            nearest = np.take_along_axis(hit, nearest, axis=1)
        out[start : start + len(a)] = (w * xyz[nearest, 2]).sum(1) / w.sum(1)
    return np.clip((1 if source.get("observed") else 2) * out, 0, 220)


def profile(z, body):
    if z["mode"] == "supply":
        v = body.get("load", 100)
        if v not in (88, 100, 112):
            raise ValueError("Select a demand band")
        return dict(kind="load", values=[v])
    config = body["weather"]
    kind = config["kind"]
    points = np.array([p["pt"] for p in z["nodes"][:-1]])
    if kind == "manual":
        rain = np.full(len(points), finite(config["intensity"], 0, 220), float)
        cells = config.get("cells", [])
        if not isinstance(cells, list) or len(cells) > 12:
            raise ValueError("Too many local showers")
        for cell in cells:
            p = np.asarray([finite(cell["point"][0], 113.7, 114.6), finite(cell["point"][1], 22.1, 22.61)])
            radius = finite(cell["radius"], 25, 500)
            distance = np.linalg.norm((points - p) * [102915, 110735], axis=1)
            w = np.maximum(0, 1 - (distance / radius) ** 2) ** 2
            rain = (1.0 - w) * rain + w * finite(cell["intensity"], 0, 220)
        return dict(kind=kind, values=simple(rain, 2))
    if kind not in INDEX:
        raise ValueError("Weather snapshot unavailable")
    with LOCK:
        q = INDEX[kind]
        issued = config.get("issued")
        if issued and issued != q["issued"]:
            q = PREVIOUS.get((kind, issued))
            if q is None:
                raise ValueError("Weather bulletin expired")
    a = colocated(points, q)
    # The viewport can move without resampling the observation experiment.
    return dict(
        kind=kind, **meta(kind, q), values=simple(a, 2), grid=simple(np.array(q["samples"], float), 4)
    )
