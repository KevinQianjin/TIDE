"""Replay the D10 example with fixed instrument noise."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app'))

from harbour.flood.dispatch import DrainJob
from harbour.flood.hydro import Case, Pulse


def main():
    # Case indexes are zero-based. The sensor seed is fixed here for repeatability.
    job = DrainJob(Pulse(140), Case(9, 82), seed=26)
    while job.pending:
        job.inspect()
    job.predict()  # Freeze the choices before the simulator evaluates the intervention.
    choice = job.forecast.choice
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
