"""Isolated v9 observer. No secrets or judge modules."""

import json
import sys
from blind_worker import check
from nine_observer import Controller as Search


def main():
    mode, kind = sys.argv[1:]
    if not sys.flags.isolated or not sys.flags.dont_write_bytecode:
        raise RuntimeError("Isolated runtime expected")
    if kind != "seven" or mode not in ("supply", "drain"):
        raise ValueError("Unknown instrument")
    proof = check()
    policy = Search(mode)

    def emit(row):
        print(json.dumps(row, separators=(",", ":"), allow_nan=False), flush=True)

    emit(dict(policy.report(), isolation=proof))
    while policy.pending:
        packet = sys.stdin.buffer.readline(16 * 1024 * 1024 + 1)
        if not packet:
            return
        if len(packet) > 16 * 1024 * 1024:
            raise ValueError("Observation limit")
        values = json.loads(packet)
        if type(values) is not list or not values or any(type(x) is not int for x in values):
            raise ValueError("Only integer observations are accepted")
        emit(policy.accept(values))


if __name__ == "__main__":
    main()
