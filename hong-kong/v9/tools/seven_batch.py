"""Benchmark-only IPC entry. Only a public mode and signed 32-bit readings.

Runs inside an AppContainer with just the public inference files. A new
observer is created for every case. No test id, case metadata, labels or
clock information are sent alongside the packet. No arbitrary deserialisation.
"""
import json
import struct
import sys
import numpy as np
from blind_worker import check


def emit(data):
    print(json.dumps(data, separators=(",", ":"), allow_nan=False), flush=True)


def run():
    mode, instrument = sys.argv[1:]
    if not sys.flags.isolated or not sys.flags.dont_write_bytecode:
        raise RuntimeError("Isolated runtime required")
    if mode not in ("drain", "supply"):
        raise ValueError("Public network expected")
    if instrument == "seven_batch":
        from seven_release import Controller as Policy
    elif instrument == "six_batch":
        from six_observer import Investigator as Policy
    else:
        raise ValueError("Unknown worker")
    emit(check())
    stream = sys.stdin.buffer
    while True:
        policy = Policy(mode)
        state = policy.report()
        emit([state, [], []])
        while policy.pending:
            header = stream.read(4)
            if not header:
                if policy.steps:
                    raise EOFError("End in observation")
                return
            size, = struct.unpack("<I", header)
            if size > 4 * 1024 * 1024:
                raise ValueError("Packet limit")
            body = stream.read(4 * size)
            if len(body) != size * 4:
                raise EOFError("Short packet")
            row = policy.accept(np.frombuffer(body, dtype="<i4").tolist())
            support = []
            direct = []
            if not policy.pending:
                support = [[int(i),c.verdict,c.record["z"]] for i,c in policy.mobile.items()]
                direct = [[int(i),float(x[0])] for i,x in policy.base.contrasts.items()]
            emit([row, support, direct])
        del policy


if __name__ == "__main__":
    run()
