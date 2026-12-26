"""Replay the D10 example with fixed instrument noise."""
import base64
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app'))

from harbour.flood.metered import PulsedJob
from harbour.flood.hydro import Case, Pulse
from harbour.flood.terrain import INDEX, SOURCES


def minute_15(scene):
    # Sample the same millimetre grid as the street view. The district
    # maximum in a frame is stored separately at full solver precision.
    index = next(i for i, f in enumerate(scene["frames"]) if f["second"] == 900)
    mm = np.frombuffer(base64.b64decode(scene["depths"]), dtype="<u2")
    cells = mm.reshape(-1, len(INDEX))[index, SOURCES[9]]
    return {
        "meanAtD10Cm": round(float(cells.mean()) / 10, 2),
        "districtMaxCm": round(100 * scene["frames"][index]["maxDepth"], 4),
    }


def main():
    # Case indexes are zero-based. The sensor seed is fixed here for repeatability.
    job = PulsedJob(Pulse(140), Case(9, 82), seed=26)
    while job.pending:
        job.inspect()
    job.predict()  # Freeze the choices before the simulator evaluates the intervention.
    choice = job.forecast.choice
    forecasts = {k: minute_15(job.forecast.runs[k]) for k in ("wait", choice)}
    job.preview(choice)
    job.execute(choice)
    check = job.validation

    result = {
        "setup": {"rainMmH": 140, "site": "D10", "blockagePercent": 82, "noiseSeed": 26},
        "inspection": [
            {"purpose": x["purpose"], "site": None if x["site"] < 0 else f'D{x["site"]+1:02}',
             "D10Probability": x["posterior"][9]}
            for x in job.report["history"]
        ],
        "recommended": choice,
        "minute15": forecasts,
        "options": {
            key: {
                "districtPeakCm": round(100 * x["peak"], 4),
                "cost": x["cost"],
                "clearingDelaySeconds": x["delay"],
                "pumpDelaySeconds": x["pumpDelay"],
                "completionProbability": x["completion"],
                "eligible": x["eligible"], "score": round(x["score"], 4),
            } for key, x in job.forecast.options.items()
        },
        "districtPeakCmOnReplay": {
            "wait": round(100 * check["untreated"]["peak"], 4),
            choice: round(100 * check["actual"]["peak"], 4),
        },
        "rechecked": len(check["recheck"]),
        "residualSites": check["remaining"],
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
