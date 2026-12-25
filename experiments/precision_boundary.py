"""Exercise the regulated path across separate, blind policy workers.

The existing service_boundary.py replay driver and original proof are
unchanged. Only the reference plants in this supplemental check are new.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
from unittest.mock import patch

from harbour.flood.dispatch import DrainJob, ObservationPort, encode_reading
from harbour.flood.drawdown import REGULATED
from harbour.flood.hydro import Case, Pulse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from service_boundary import drains, play_drains, public
from precision_eval import ROOT, fingerprint

LEVELS = ((1, 0), (0, 1), (1, 1), (2, 4), (3, 7), (8, 12), (1, 31), (19, 33))


def cohort(index):
    # The alternate plants in the original suite exclude sites 1 and 6.
    levels = LEVELS[index]
    case = Case.from_points((k, v) for k, v in zip((1, 6), levels, strict=True) if v)
    pulse = Pulse(70 + index * 12, index)
    packets = []
    frames = []
    measure = ObservationPort.measure
    def record(port, request):
        y = measure(port, request)
        data = encode_reading(request, y)
        assert len(data) == (57 if request.district else 3) and all(type(x) is int for x in data)
        packets.append((request, y))
        return y

    with patch.object(ObservationPort, "measure", record):
        job = DrainJob(pulse, case, seed=71002837 + index)
        try:
            frames.append(public(job))
            assert job.channel.process and job.report["count"] == 0 and not packets
            while job.pending:
                job.inspect()
                frames.append(public(job))
            regulated = sum(p.mode == REGULATED for p, _ in packets)
            assert regulated and len(packets) <= 15
            job.predict()
            frames.append(public(job))
            for action in ("wait", "jet", "pump", "mechanical"):
                job.preview(action)
                assert job.validation is None
                frames.append(public(job))
            assert job.channel.closed
            job.execute("mechanical")
            assert job.validation["matched"] and job.validation["cleared"]
        finally:
            job.channel.close()
    differences = 0
    for i in range(index * 8, index * 8 + 8):
        _, other, truth, left = play_drains(i, packets)
        assert truth != job.validation["points"] and len(left) == len(drains(i)[1].points)
        differences += sum(a != b for a, b in zip(frames, other, strict=True))
    assert differences == 0
    return dict(pairs=8, identicalInputs=8*len(packets), regulatedInputs=8*regulated,
                differences=differences, preDecisionComparisons=8*len(frames),
                distinctAnswersAfterDispatch=8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=3, choices=range(1, 7))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    output = dict(synthetic=True, separateProcess=True, files=fingerprint(), ignored=["episode"])
    with ProcessPoolExecutor(args.workers) as pool:
        for row in pool.map(cohort, range(len(LEVELS))):
            for k, v in row.items():
                output[k] = output.get(k, 0) + v
            print(output["pairs"], flush=True)
    assert output["pairs"] == 64 and output["differences"] == 0
    assert output["files"] == fingerprint()
    path = ROOT / "reports" / "precision-boundary.json"
    content = (json.dumps(output, indent=2) + "\n").encode()
    if args.write:
        path.write_bytes(content)
    assert path.read_bytes() == content
    print(output)


if __name__ == "__main__":
    main()
