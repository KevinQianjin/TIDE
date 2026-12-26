"""AppContainer worker. Stdin contains only integer arrays. No session or ground truth."""

import json
import os
import socket
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]


def check():
    # These probes run BEFORE the Python audit hook, against OS permissions.
    outside = BASE.parent / "outside-probe"
    try:
        outside.read_bytes()
    except PermissionError:
        pass
    else:
        raise RuntimeError("Outside read was not denied")
    try:
        with (BASE / ".run" / "write-probe").open("xb"):
            pass
    except PermissionError:
        pass
    else:
        raise RuntimeError("Unexpected write permission")

    def restrict(event, args):
        if event.startswith(
            ("socket.", "subprocess.", "winreg.", "os.spawn", "os.exec", "os.system", "os.startfile")
        ):
            raise PermissionError("Excluded capability")
        if event == "open":
            file, _, flags = args
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                raise PermissionError("Read-only")
            if not isinstance(file, int) and not Path(os.path.abspath(os.fsdecode(file))).is_relative_to(
                BASE
            ):
                raise PermissionError("Public files only")

    sys.addaudithook(restrict)
    try:
        socket.socket()
    except PermissionError:
        pass
    else:
        raise RuntimeError("Network guard was not installed")
    return dict(outsideDenied=True, writeDenied=True, networkDenied=True)


def main():
    mode, kind = sys.argv[1:]
    if not sys.flags.isolated or not sys.flags.dont_write_bytecode:
        raise RuntimeError("Unexpected launch")
    if kind in ("adaptive", "monitor"):
        from station_feed import Standard

        policy = Standard(mode)
    elif kind == "sparse":
        from field_search import Search

        policy = Search(mode)
    else:
        raise ValueError("Protocol")
    import numpy as np
    from protocol import unpack, PAIRED_SIGMA

    checks = check()
    before = None
    external = None
    stability = None

    def emit(row):
        row.pop("env", None)
        history = row.pop("history")
        if history:
            row["last"] = history[-1]
        if policy.pending and policy.pending["site"] >= 0:
            next_id = policy.pending["site"]
            if kind == "sparse":
                cell = policy.cells.get(next_id)
                if cell:
                    prior = cell.record["p"]
                else:
                    from sparse_observer import LOG_PRIOR

                    prior = float(np.exp(LOG_PRIOR[1:]).sum())
            else:
                prior = policy.cells[int(policy.station[next_id])].info[next_id]["p"]
            row["pendingP"] = round(float(prior), 10)
        if kind == "sparse" and policy.pending and policy.pending["site"] >= 0:
            i = policy.pending["site"]
            row["priority"] = round(float(policy.score[i]), 7)
        print(json.dumps(row, separators=(",", ":"), allow_nan=False), flush=True)

    emit(dict(policy.report(), isolation=checks))
    while policy.pending or before is not None:
        packet = sys.stdin.buffer.readline(16 * 1024 * 1024 + 1)
        if not packet:
            break
        values = json.loads(packet)
        if type(values) is not list or any(type(x) is not int for x in values):
            raise ValueError("Expected integers")
        if kind == "monitor" and before is not None:
            # Independent repeat at the same public stations. A single
            # controller flag enables both stable and changing trials.
            packet = unpack(values, policy.envsize + 3 * policy.k)
            new = packet[policy.envsize :].reshape(-1, 3)
            change = np.linalg.norm(new - before, axis=1) / (np.sqrt(2.0) * PAIRED_SIGMA)
            peak = int(np.argmax(change))
            # Rain/load can change even if the affected pipes stay the same.
            # The average of three new noisy readings is compared with the
            # initial three raw measurements, never with the configured value.
            now = packet[: policy.envsize].reshape(3, -1).mean(0)
            std = 2.5 if mode == "drain" else 1.8
            context = float(np.max(np.abs(now - external))) / (std * np.sqrt(2 / 3))
            station = float(change[peak])
            signal = max(context, station)
            detected = bool(signal > 6.7)
            stability = dict(
                signal=round(signal, 5),
                threshold=6.7,
                station=peak,
                detected=detected,
                channel="station" if station >= context else "weather" if mode == "drain" else "demand",
                stationSignal=round(station, 5),
                environmentSignal=round(context, 5),
            )
            if detected:
                policy = Standard(mode)
                row = policy.accept(values)
            else:
                row = policy.report()
            before = None
        else:
            row = policy.accept(values)
            if kind == "monitor" and stability is None:
                before = policy.signal[:, 0].copy()
                external = np.array(values[: policy.envsize], dtype=float).reshape(3, -1).mean(0) * 0.1
                row.pop("ask", None)
                row["pending"] = dict(site=-5, purpose="stability", gain=0.0, stations=policy.k)
        if stability is not None:
            row["stability"] = stability
            row["cost"] = round(row["cost"] + 3.6 * policy.k, 2)
            row["channels"] += policy.k
            row["seconds"] += 10
            row["sweeps"] += 1
            row["steps"] += 1
            if row["steps"] >= 204 and row["pending"]:
                row.update(status="uncertain", pending=None)
                policy.pending = None
        emit(row)


if __name__ == "__main__":
    main()
