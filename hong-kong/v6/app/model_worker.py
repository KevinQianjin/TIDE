"""Isolated public model runner. Input is one bounded vector of integers."""

import sys
import json
import numpy as np
from blind_worker import check
from autonomous import Autonomous
from field_search import Search
from hydraulic_rank import decode
from selection import Selector


class PhysicalOnly:
    """A sparse solver-only judge cannot emit a controlled paired pulse."""

    def __init__(self, mode):
        self.mode = mode
        self.expert = Search(mode)
        self.selector = Selector(mode, np.arange(self.expert.n))
        self.pending = self.expert.pending

    def accept(self, values):
        site = self.pending["site"]
        if site == -4:
            self.selector.field(decode(values, self.mode), paired=False)
        self.expert.accept(values)
        self.pending = self.expert.pending
        return self.report()

    def report(self):
        row = self.expert.report()
        history = row.pop("history")
        row.pop("env", None)
        if history:
            row["last"] = history[-1]
        if self.pending and self.pending["site"] >= 0:
            i = self.pending["site"]
            cell = self.expert.cells.get(i)
            row["pendingP"] = round(float(cell.record["p"] if cell else 0.001), 10)
            row["priority"] = round(float(self.expert.score[i]), 7)
        row["selection"] = self.selector.report()
        row["selection"]["graphUsed"] = bool(self.selector.fieldRows)
        row["selection"]["updates"] = int(self.expert.updated)
        return row


def main():
    mode, kind = sys.argv[1:]
    if not sys.flags.isolated or not sys.flags.dont_write_bytecode:
        raise RuntimeError("Isolated runtime expected")
    if kind == "auto":
        policy = Autonomous(mode)
    elif kind == "field":
        policy = PhysicalOnly(mode)
    else:
        raise ValueError("Unknown instrument")
    proof = check()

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
