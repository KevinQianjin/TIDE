"""Post-freeze 96-site adversarial sweeps. These do not enter fitting."""

from common import ROOT
import numpy as np
import sys
import subprocess
import json
import gzip
import hashlib
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(ROOT / "tools"))
from adaptive_bench import measure, metrics, fingerprint
from city_meter import design

FOLDER = ROOT / ".run/adaptive"
MODES = ("supply", "drain")
CASES = ("minimum", "weakestSensors", "masked", "concentrated")
COUNT = 128


def stress(m, kind, j):
    mode = MODES[m]
    seed = 2**59 + (m * 4 + kind) * COUNT + j
    r = np.random.default_rng(seed)
    pairs, coeff, scale, xy = design(mode)
    ids = r.choice(len(xy), 96, replace=False)
    levels = np.ones(96, int)
    if kind == 1:
        weak = np.flatnonzero(scale <= np.quantile(scale, 0.05))
        ids = r.choice(weak, 96, replace=False)
    if kind == 2:
        # Randomise branch role without changing the pair membership.
        both = pairs[r.choice(len(pairs) - 1, 48, replace=False)].copy()
        flip = r.random(48) < 0.5
        both[flip] = both[flip, ::-1]
        ids = both.ravel()
        levels[::2] = r.integers(92, 101, 48)
    if kind == 3:
        center = r.integers(len(xy))
        ids = np.argpartition(np.sum((xy - xy[center]) ** 2, axis=1), 95)[:96]
        levels = r.integers(1, 101, 96)
        levels[::4] = 1
    assert len(set(ids)) == 96 and ids.min() >= 0
    row = dict(mode=mode, seed=seed, scenario=CASES[kind])
    sample = ids, levels, xy[ids] + r.normal(0, 145, (96, 2)), (90 if m else 100), seed ^ 0xA19136
    return measure(row, "adaptive", False, custom=sample)


def main(n):
    FOLDER.mkdir(exist_ok=True, parents=True)
    if len(sys.argv) == 3:
        j = int(sys.argv[2])
        with (FOLDER / f"hard-{j}.jsonl").open("w") as stream:
            for m in range(2):
                for c in range(4):
                    for i in range(j, COUNT, n):
                        stream.write(json.dumps(stress(m, c, i), separators=(",", ":")) + "\n")
                    stream.flush()
                    print(j, m, c, flush=True)
        return
    src = fingerprint()

    def task(j):
        subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", "-u", __file__, str(n), str(j)],
            check=True,
            cwd=ROOT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    with ThreadPoolExecutor(n) as pool:
        list(pool.map(task, range(n)))
    assert src == fingerprint()
    raw = b"".join((FOLDER / f"hard-{j}.jsonl").read_bytes() for j in range(n))
    rows = [json.loads(r) for r in raw.splitlines()]
    assert len(rows) == len(set(r["seed"] for r in rows)) == 8 * COUNT
    report = {
        m: {c: metrics([r for r in rows if r["scenario"] == c and r["mode"] == m]) for c in CASES}
        for m in MODES
    }
    p = ROOT / "reports/adaptive"
    compressed = gzip.compress(raw, mtime=0)
    (p / "stress.jsonl.gz").write_bytes(compressed)
    (p / "stress.json").write_text(
        json.dumps(
            dict(
                tables=report, cases=len(rows), code=src, sha256=hashlib.sha256(compressed).hexdigest()
            ),
            indent=2,
        )
        + "\n"
    )
    for mode, r in report.items():
        print(
            mode,
            [
                (k, v["exact"], v["uncertain"], v["missed"], v["extra"], v["visits"])
                for k, v in r.items()
            ],
        )


if __name__ == "__main__":
    main(int(sys.argv[1]))
