"""Reference overlay for the administrative outline, Deep Bay and rain gauges."""

import json
from geo import DATA, HKRAW, WEB, HK, DISTRICTS, ll, read, readjson, save, sh, xy


def outlines():
    # The tiles are land-oriented. Two gaps over open water lie outside every
    # published iB5000 footprint. Show sea there, never conjectured assets.
    sheets = readjson(HKRAW / "b5.json")["features"]
    tiles = sh.union_all([sh.Polygon(s["geometry"]["rings"][0]) for s in sheets])
    uncharted = HK.difference(tiles)
    hydro, fields = read("HydrographyPoly")
    sea = sh.union_all(hydro[fields["FEATURECODE"] == "SEF"]).intersection(HK)
    water = sh.union_all([sea, uncharted]).simplify(2.5)
    lim = sh.box(112.4, 21.2, 115.9, 23.6).difference(sh.transform(HK, ll, interleaved=False))

    def feature(g, k):
        return dict(
            type="Feature",
            properties={"kind": k},
            geometry=json.loads(sh.to_geojson(sh.set_precision(g, 1e-7))),
        )

    outline = sh.transform(HK.boundary, ll, interleaved=False)
    divisions = (
        sh.union_all([row[3].boundary for row in DISTRICTS])
        .difference(HK.boundary.buffer(1))
        .simplify(3.0)
    )
    f = [
        feature(lim, "veil"),
        feature(sh.transform(water, ll, interleaved=False), "sea"),
        feature(outline, "border"),
        feature(sh.transform(divisions, ll, interleaved=False), "internal"),
    ]
    save(WEB / "district.geojson", dict(type="FeatureCollection", features=f))


def stations():
    area = readjson(HKRAW / "catalog" / "hkoMap.json")["features"]
    g = readjson(HKRAW / "gauge.json")
    m = {v["automaticWeatherStation"]: v for v in g["hourlyRainfall"]}
    network = []
    for p in area:
        a = p["attributes"]
        b = p["geometry"]
        name = a["automaticWeatherStation_en"]
        if name not in m or not HK.contains(sh.Point(xy(b["x"], b["y"]))):
            continue
        o = m[name]
        # CSDI and the hourly feed give different identifiers at Shui Pin Wai.
        # Match the stations by their published names and preserve both IDs.
        network.append(
            dict(
                name=[a["automaticWeatherStation_uc"], name],
                point=[round(b["x"], 7), round(b["y"], 7)],
                record=o["automaticWeatherStationID"],
                mapID=a["automaticWeatherStationID"],
                mm=float(o["value"]) if o["value"].replace(".", "").isdigit() else None,
            )
        )
    print("Stations", len(network), "usable", sum(v["mm"] is not None for v in network))
    save(DATA / "stations.json", dict(stations=network, obsTime=g["obsTime"]))


if __name__ == "__main__":
    outlines()
    stations()
