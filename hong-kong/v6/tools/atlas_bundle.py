"""Bundle full territory overview through z13. No tap ever issues a tile URL."""

import hashlib
import json
import sqlite3
import struct
from contextlib import closing
from common import ROOT, WEB, DATA


def main():
    src = DATA / "HongKong.mbtiles"
    output = WEB / "atlas.bin"
    with (
        closing(sqlite3.connect(src.as_uri() + "?mode=ro&immutable=1", uri=True)) as db,
        output.open("wb") as out,
    ):
        count = 0
        for z, x, y, packet in db.execute(
            "SELECT zoom_level,tile_column,tile_row,tile_data FROM tiles WHERE zoom_level<=13 ORDER BY 1,2,3"
        ):
            assert packet[:2] == b"\x1f\x8b"
            header = struct.pack("<IIII", z, x, (1 << z) - 1 - y, len(packet))
            out.write(header)
            out.write(packet)
            count += 1
    assert count == 228
    summary = dict(
        tiles=count,
        zoom=[8, 13],
        bytes=output.stat().st_size,
        sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
    )
    (ROOT / "reports/adaptive/atlas.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    main()
