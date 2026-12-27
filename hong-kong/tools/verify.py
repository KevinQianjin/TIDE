"""Offline release checks. Restore the older build only in a disposable .run folder."""

from pathlib import Path
from contextlib import closing
import csv
import gzip
import hashlib
import json
import re
import sys
import sqlite3

from city_map import east
import weather
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from city_verify import validate, require, read  # noqa: E402
from city_bench import summary  # noqa: E402


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def manifest():
    names = set()
    for line in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf8").splitlines():
        key, member = line.split("  ", 1)
        p = ROOT / member
        require(
            re.fullmatch("[0-9a-f]{64}", key) and p.is_file() and not p.is_symlink(),
            "Missing entry " + member,
        )
        require(
            p.resolve().is_relative_to(ROOT)
            and member == p.relative_to(ROOT).as_posix()
            and ".." not in p.parts,
            "Out of scope",
        )
        require(p not in names and digest(p) == key, "Changed or repeated file " + member)
        names.add(p)
    require(len(names) > 500, "Unusually small bundle")
    for file in (
        "README.md",
        "README.en.md",
        "docs/VALIDATION.md",
        "VERIFY.bat",
        "docs/V6.md",
        "docs/V6.en.md",
        "docs/v6-results.html",
        "docs/v6-active-zh.png",
        "docs/v6-active-en.png",
        "docs/v6-forecast-zh.png",
        "docs/v6-forecast-en.png",
        "tools/six_results.html",
        "tools/six_report.py",
        "tools/replay_six.py",
        "docs/REPRODUCE.md",
        "tools/six_tables.py",
        "tools/six_report_check.cjs",
        "tools/six_print.cjs",
        "tools/six_spot.py",
        "docs/v6-evaluation-zh-HK.pdf",
        "docs/v6-evaluation-en.pdf",
        "tools/six_validate.py",
        "tools/six_stats.py",
        "tools/six_impact.py",
        "reports/autonomy/impact-protocol.json",
        "reports/autonomy/impact.json",
        "tools/verify_six.py",
        "tests/test_six.py",
        "app/six_repeat.py",
        "reports/autonomy/metrics.json",
        "reports/autonomy/challenge.json",
        "reports/autonomy/custody.json",
        "reports/autonomy/screens.json",
        "reports/autonomy/exports.json",
        "reports/autonomy/exports-standard.json",
        "tools/six_export.py",
        "tools/six_openings.py",
        "reports/autonomy/v5-originals.zip",
        "docs/ADAPTIVE.md",
        "docs/SELECTION.md",
        "docs/SELECTION.en.md",
        "docs/model-selection.png",
        "docs/model-selection-en.png",
        "app/model_field.py",
        "app/model_instrument.py",
        "app/model_worker.py",
        "app/autonomous.py",
        "app/expert_policy.py",
        "app/selection.py",
        "tools/fit_policy.py",
        "tools/verify_selection.py",
        "tools/selection_stats.py",
        "tools/audit_stops.py",
        "reports/selection/stops.json",
        "tools/selection_bench.py",
        "tools/build_transfer.py",
        "tests/test_selection.py",
        "tests/test_selection_study.py",
        "ui/modelEvidence.jsx",
        "ui/modelInstrument.js",
        "reports/selection/openings.json",
        "reports/selection/network.jsonl.gz",
        "reports/selection/stress.jsonl.gz",
        "reports/selection/layout.jsonl.gz",
        "reports/selection/capacity.jsonl.gz",
        "reports/selection/protocol.json",
        "reports/selection/statistics.json",
        "tools/selection_openings.py",
        "tools/retrain.py",
        "tools/replay_selection.py",
        "tools/selection_table.py",
        "tools/compare_fit.py",
        "tools/offline_audit.py",
        "reports/selection/neighbours.json",
        "tools/sensitivity.py",
        "reports/selection/sensitivity.json",
        "reports/selection/sensitivity.npz",
        "docs/model-report.png",
        "reports/selection/coverage.csv",
        "docs/response-recall.svg",
        "tools/fit_selection.py",
        "tools/fit_priority.py",
        "tools/model_examples.py",
        "tools/priority_examples.py",
        "reports/selection/challenge.json",
        "data/adaptive/drain-transfer.npz",
        "data/adaptive/drain-selection.npz",
        "data/adaptive/supply-selection.npz",
        "data/adaptive/drain-priority.npz",
        "data/adaptive/supply-priority.npz",
        "data/adaptive/drain-policy.npz",
        "data/adaptive/supply-policy.npz",
        "docs/CHALLENGE.md",
        "docs/CHALLENGE.en.md",
        "app/station_feed.py",
        "app/legacy/station_feed.py",
        "app/blind_judge.py",
        "app/blind_limits.py",
        "ui/stopReasons.js",
        "tools/noise_check.py",
        "tools/noise_replay.py",
        "reports/adaptive/v4/blind_limits.py.txt",
        "reports/selection/noise-parity.json",
        "docs/model-report.png",
        "reports/adaptive/noise.json",
        "web/tide.js",
        "web/blindRemote.js",
        "tools/route_check.cjs",
        "tools/scene_check.cjs",
        "tools/scene_verify.py",
        "tools/scene_atlas.py",
        "tools/cast_light.py",
        "tools/mvt.py",
        "tests/test_survey_map.py",
        "reports/adaptive/scene.json",
        "reports/adaptive/scene-check.json",
        "web/hk-scene.bin",
        "ui/terrain.js",
        "ui/cityMaterials.js",
        "ui/depthButton.jsx",
        "ui/mapProjection.js",
        "ui/stationMap.js",
        "ui/stationLayer.jsx",
        "ui/stations.css",
        "docs/hong-kong-3d.png",
        "docs/quiet-station.png",
        "tools/verify_adaptive.py",
        "reports/adaptive/routes.json",
        "reports/adaptive/challenge.json",
        "reports/adaptive/integrity.json",
        "reports/adaptive/browser-parity.json",
        "reports/adaptive/availability.json",
        "tools/verify.py",
        "web/places.json",
        "web/waterworks.json",
        "app/city_field.py",
        "reports/city/district-single.json",
        "reports/city/events.json",
        "reports/city/events-unpooled.json",
        "reports/city/rain-fields.json",
        "data/index.sqlite",
        "docs/hong-kong.png",
        "docs/supply.png",
        "data/sources.csv",
        "data/raw/b5.json",
        "web/plan-guide.png",
        "tools/plan_context.py",
        "reports/city/coverage.json",
        "reports/city/replay.json",
        "reports/city/weak-trials.jsonl",
    ):
        require(ROOT / file in names, "Required file " + file)
    from package import selected

    require(set(selected()) == names, "Release contents differ from the local-only distribution list")
    for name in (
        "app/six_worker.py",
        "tools/six_protocol.py",
        "tools/six_bench.py",
        "tools/verify_six.py",
        "tests/test_six.py",
        "ui/sixDesk.jsx",
        "docs/V6.md",
        "docs/V6.en.md",
        "reports/autonomy/v5-originals.zip",
        "reports/autonomy/metrics.json",
    ):
        require(ROOT / name in names, "Missing v6 member " + name)
    print(len(names), "file hashes verified")
    return names


def source_checks(checked):
    raw = ROOT / "data/raw"
    with (ROOT / "data/sources.csv").open(encoding="utf8", newline="") as fp:
        table = list(csv.DictReader(fp))
    rows = {v["local_file"]: v for v in table}
    require(len(rows) == len(table) == 273, "Source catalogue")
    for name, item in rows.items():
        require(
            re.fullmatch("[0-9a-f]{64}", item["sha256"]) and int(item["bytes"]) > 0,
            "Bad source digest",
        )
        if raw / name in checked:
            require(digest(raw / name) == item["sha256"], name)
    index = json.loads((raw / "b5.json").read_bytes())
    sheets = json.loads((raw / "sheets.json").read_bytes())
    references = {i["attributes"]["SHEETNO"]: i["attributes"] for i in index["features"]}
    require(
        len(references) == len(sheets) == len(set(i["name"] for i in sheets)) == 193, "Sheet count"
    )
    for i in sheets:
        row = rows["b5/" + i["name"] + ".zip"]
        require(
            row["sha256"] == i["sha256"]
            and int(row["bytes"]) == i["bytes"]
            and i["url"] == references[i["name"]]["FGDB"] == row["URL_or_origin"],
            "Sheet source mismatch",
        )
    dsd = json.loads((ROOT / "reports/city/map-layers.json").read_bytes())
    require(dsd["HydrographyPoly"]["sheetsWithFeatures"] == 193, "Base map gaps")
    works = json.loads((raw / "waterworks-2025.geojson").read_bytes())["features"]
    stations = json.loads((ROOT / "web/reservoirs.json").read_bytes())
    r = [
        v["properties"]
        for v in works
        if v["properties"]["Waterworks Installation Type"] == "SR"
        and v["properties"]["Water Type"] == "F"
    ]
    require(len(works) == 592 and len(r) == len(stations) == 179, "Water assets")
    for item, point in zip(r, stations):
        dist = np.linalg.norm(
            east(point["point"]) - np.array([float(item[k]) for k in ("Easting", "Northing")])
        )
        require(
            dist < 0.05 and point["name"][1] == item["Waterworks Installation Name (English)"],
            "Reservoir location",
        )
    context = json.loads((ROOT / "web/waterworks.json").read_bytes())
    require(
        len({p["source"] for p in context}) == len(context) == 576
        and len({p["reservoir"] for p in context if p.get("reservoir")}) == 179,
        "Waterworks coverage",
    )
    for p in context:
        original = works[p["source"]]["properties"]
        require(
            p["name"][1] == original["Waterworks Installation Name (English)"]
            and "?" not in p["name"][0],
            "WSD label",
        )
        require(
            np.linalg.norm(
                east(p["point"]) - np.array([float(original[k]) for k in ("Easting", "Northing")])
            )
            < 0.05,
            "WSD coordinate",
        )
        require(
            p["kind"] == original["Waterworks Installation Type"]
            and p.get("unit", "NA") == original["Capacity Unit"],
            "WSD unit",
        )
        if original["Capacity Unit"] != "NA":
            require(p["capacity"] == float(original["Capacity"]), "Installed capacity")
    require(len(json.loads((ROOT / "web/places.json").read_bytes())) == 36388, "Search index")
    for key in ("HKO", "archive", "archive2", "archive3", "archive4"):
        q = weather.parse_grid((raw / (key + ".csv")).read_bytes())
        stored = weather.INDEX[key]
        require(
            len(q["samples"]) == 1160
            and sorted(q["samples"]) == sorted(stored["samples"])
            and q["issued"] == stored["issued"],
            "Grid snapshot " + key,
        )
    require(len(weather.INDEX["gauge"]["stations"]) == 36, "Gauges")
    print("193 sheets, 179 WSD locations, 5 complete rain grids, 36 gauge locations")


def sqlite_checks():
    for name in ("HongKong.mbtiles", "index.sqlite"):
        url = (ROOT / "data" / name).as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(url, uri=True)) as db:
            require(db.execute("pragma quick_check").fetchall() == [("ok",)], "SQLite integrity")
            if name == "index.sqlite":
                require(
                    db.execute("select count(*) from asset").fetchone()[0] == 236895, "Record index"
                )
                require(
                    db.execute(
                        "select count(*) from asset where kind in ('ch','mpipe','pipe','tube')"
                    ).fetchone()[0]
                    == 135248,
                    "Reach index",
                )
            else:
                levels = dict(db.execute("select zoom_level,count(*) from tiles group by zoom_level"))
                require(
                    levels == dict(zip(range(8, 17), (2, 2, 6, 15, 47, 156, 528, 1923, 7238))),
                    "Map levels",
                )
                for row in db.execute("select tile_data from tiles"):
                    require(len(gzip.decompress(row[0])) > 0, "Empty map tile")
    print("9,917 offline vector tiles decompressed, 236,895 DSD records")


def additional_evidence():
    detail = read("weak-blind.json")
    trials = ROOT / "reports/city/weak-trials.jsonl"
    require(digest(trials) == detail["sha256"], "Blind checksum")
    rows = [json.loads(row) for row in trials.read_bytes().splitlines()]
    require(len(rows) == len(set(t["seed"] for t in rows)) == 4096, "Independent trials")
    require(detail["strata"] == [[1, 4], [5, 9], [10, 14], [15, 34]], "Weakest categories")
    for t in rows:
        require(2**55 <= t["seed"] < 2**56 and 1 <= t["n"] <= 8, "Test range")
        low, high = detail["strata"][t["band"]]
        require(
            low <= t["weakest"] <= high
            and t["exact"] == (t["status"] == "located" and not t["missed"] and not t["extra"]),
            "Strict weak grade",
        )
    for mode in ("drain", "supply"):
        cases = [t for t in rows if t["mode"] == mode]
        for i, (lo, hi) in enumerate(detail["strata"]):
            group = [t for t in cases if t["band"] == i]
            require(len(group) == 512 and any(t["isolated"] for t in group), "Missing band")
            require(summary(group) == detail["tables"][mode][f"{lo}-{hi}"], "Band summary")
        require(summary(cases) == detail["tables"][mode]["all"], "Weak overall")
    coverage = read("coverage.json")
    require(len(coverage["areas"]) == 18 and coverage["serviceReservoirs"] == 179, "Location checks")
    for mode, checks in coverage["checks"].items():
        require(
            checks["fullScans"] == 168
            and sum(a[mode]["count"] for a in coverage["areas"]) == read(mode + ".json")["links"],
            "Spot checks",
        )
    require(
        sum(r["checks"] for r in coverage["rain"].values()) == 12288
        and all(r["maxDiff"] < 1e-8 for r in coverage["rain"].values()),
        "Grid interpolation",
    )
    replay = read("replay.json")
    require(
        {(c["count"], c["rain"]) for c in replay} == {(3, 90), (18, 65), (4, 0), (96, 220)},
        "Replay set",
    )
    for c in replay:
        require(
            c["frames"] == 31 and {r["action"] for r in c["rows"]} == {"pump", "jet", "rod"},
            "Replay horizons",
        )
        for r in c["rows"]:
            require(
                r["equalGround"]
                and r["equalStates"]
                and r["equalSpills"]
                and r["ledgerRelative"] < 1e-7,
                "Exact replay",
            )
    print("4,096 extra blind cases and 12 comparative hydraulic replays verified")


def simulated_rain():
    pairs = [read(name) for name in ("events-unpooled.json", "events.json")]
    require(
        pairs[0]["sites"] == pairs[1]["sites"] and len(pairs[0]["sites"]) == 18,
        "Weather case locations",
    )

    def grade(row):
        tp, fp, fn = (row[k] for k in ("tp", "fp", "fn"))
        require(all(type(v) is int and v >= 0 for v in (tp, fp, fn)), "Negative count")
        denom = 2 * tp + fp + fn
        require(
            row["f1"] == (round(2 * tp / denom, 7) if denom else None)
            and row["iou"] == (round(tp / (tp + fp + fn), 7) if denom else None),
            "Rain event arithmetic",
        )

    for each in pairs:
        rows = each["cases"]
        require(
            len(rows) == 7
            and {r["conditions"]["kind"] for r in rows} == set(weather.INDEX) | {"manual"},
            "Weather set",
        )
        for name in ("overflow", "wetCells"):
            summary = each["pooled"][name]
            grade(summary)
            for k in ("tp", "fp", "fn"):
                require(summary[k] == sum(r[name][k] for r in rows), "Rain totals")
            for r in rows:
                grade(r[name])
                require(
                    r["sweeps"] == 2
                    and r["exact"]
                    and max(r[t]["imbalance"] for t in ("predicted", "synthetic")) < 0.001,
                    "Rain case",
                )
    for p, q in zip(*(v["cases"] for v in pairs)):
        require(
            all(
                p[k] == q[k] for k in ("conditions", "synthetic", "seed", "visits", "status", "exact")
            ),
            "Mismatched weather pairs",
        )
    meta = read("rain-fields.json")
    from city_field_check import FAMILIES, summary as field_summary

    require(len(meta["cases"]) == 128 and meta["sensors"] == 135248, "Test rain field count")
    require(meta["tables"]["all"] == field_summary(meta["cases"]), "Test rain field aggregate")
    for name in FAMILIES:
        group = [c for c in meta["cases"] if c["family"] == name]
        require(
            len(group) == 16
            and {r["trial"] for r in group} == set(range(16))
            and field_summary(group) == meta["tables"][name],
            "Rain field grade",
        )
    print("Paired precipitation trajectories and 128 synthetic fields verified")


if __name__ == "__main__":
    items = manifest()
    source_checks(items)
    sqlite_checks()
    additional_evidence()
    simulated_rain()
    validate(items)
    # Run all old checks, including verify_adaptive, verify_selection,
    # compare_fit and sensitivity, against the exact build that created
    # those source-bound records. Its original verifier is unchanged.
    import v5_reference

    v5_reference.check()
    import verify_six

    verify_six.verify()
    print("V6 package and recorded scores verified. This does not certify hydraulic accuracy.")
