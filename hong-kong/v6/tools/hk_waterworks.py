"""Extract public facility labels. These markers do not create hydraulic connections."""

import json
from collections import Counter
from common import ROOT
from city_map import degrees, inside

WORKS = ROOT / "data/raw/waterworks-2025.geojson"
WEB = ROOT / "web"


def main():
    rows = json.loads(WORKS.read_bytes())["features"]
    points = json.loads((WEB / "places.json").read_bytes())
    name_set = {(p[2], p[3]) for p in points}
    # Repair display aliases only. The official data contains '?' in several
    # Chinese names even in its JSON representation. Keep unverifiable names in English.
    aliases = [
        ("寨?", "寨乪", "Chai Kek"),
        ("鴨?洲", "鴨脷洲", "Ap Lei Chau"),
        ("夏?道", "夏慤道", "Harcourt Road"),
        ("?魚涌", "鰂魚涌", "Quarry Bay"),
        ("順利?", "順利邨", "Shun Lee Estate"),
        ("鋼?灣海水抽水站", "鋼綫灣海水抽水站", "Telegraph Bay Salt Water Pumping Station"),
        ("銀?灣", "銀鑛灣", "Silver Mine Bay"),
        ("?山", "羗山", "Keung Shan"),
    ]
    assert all((zh, en) in name_set for _, zh, en in aliases)
    grouped = Counter()
    sites = []
    for j, feature in enumerate(rows):
        p = feature["properties"]
        typ = p["Waterworks Installation Type"]
        if typ in ("DP", "EC", "OF"):
            continue
        coord = [float(p["Easting"]), float(p["Northing"])]
        assert inside(coord)
        zh = p["Waterworks Installation Name (Chinese)"]
        en = p["Waterworks Installation Name (English)"]
        state = "original"
        if "?" in zh:
            for old, new, _ in aliases:
                if old in zh:
                    zh = zh.replace(old, new)
                    state = "alias"
                    break
            if "?" in zh:
                zh = en
                state = "english"
        unit = p["Capacity Unit"]
        row = dict(
            name=[zh, en],
            point=degrees(coord).round(7).tolist(),
            source=j,
            code=f"WSD-{j + 1:03d}",
            kind=typ,
            water=p["Water Type"],
            labelSource=state,
        )
        if unit != "NA":
            row.update(capacity=float(p["Capacity"]), unit=unit)
        feeds = typ == "SR" and p["Water Type"] == "F"
        if feeds:
            grouped["feed"] += 1
            row["reservoir"] = f"SR{grouped['feed']:03d}"
        grouped[state] += 1
        sites.append(row)
    assert len(rows) == 592 and len(sites) == 576 and grouped["feed"] == 179
    (WEB / "waterworks.json").write_text(
        json.dumps(sites, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )
    print("WSD", len(sites), dict(grouped))


if __name__ == "__main__":
    main()
