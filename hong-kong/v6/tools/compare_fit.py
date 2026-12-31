"""Compare fine-tuning, ranking and calibration across independent local runs.

With no arguments, check the archived second set of reports. With --run,
also compare the six parameter files in the new retrain.py workspace.
This tool never executes code from the training copy or modifies a model.
"""

import argparse
from copy import deepcopy
import json
from pathlib import Path
from common import ROOT
from receipts import digest, require


ORIGINAL = ROOT / "reports/selection"
REPEAT = ORIGINAL / "retraining"
STAGES = {"training": "selection", "priority": "priority", "policy": "policy"}


def metrics(record):
    """Scheduling and elapsed time vary with CPU load and process count."""
    result = deepcopy(record)
    result.pop("seconds", None)
    if "inputs" in result:
        result["inputs"].pop("elapsed", None)
        result["inputs"].pop("workers", None)
    return result


def check(source=REPEAT, weights=None):
    for mode in ("supply", "drain"):
        for stage, model in STAGES.items():
            name = f"{mode}-{stage}.json"
            path = source / name
            require(path.resolve().is_relative_to(source.resolve()) and not path.is_symlink(), name)
            base = json.loads((ORIGINAL / name).read_bytes())
            other = json.loads(path.read_bytes())
            bundle = f"{mode}-{model}.npz"
            released = ROOT / "data/adaptive" / bundle
            require(
                digest(released.read_bytes()) == base["weights"], f"{bundle} in the release changed"
            )
            if weights is not None:
                w = weights / bundle
                require(w.resolve().is_relative_to(weights.resolve()) and not w.is_symlink())
                require(digest(w.read_bytes()) == other["weights"], f"{bundle} in this run changed")
            a, b = metrics(base), metrics(other)
            fields = sorted(k for k in set(a) | set(b) if k not in a or k not in b or a[k] != b[k])
            require(not fields, f"{name} differs in {', '.join(fields)}")
        print(
            mode, "matched three weight digests, model histories and calibration metrics", flush=True
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, help="Path of a completed .work/fit-* training copy")
    opt = parser.parse_args()
    if opt.run is None:
        check()
        return
    folder = opt.run.resolve(strict=True)
    require(
        folder.parent == ROOT / ".work" and folder.name.startswith("fit-"),
        "Use the local retrain.py copy",
    )
    reports = folder / "reports/selection"
    models = folder / "data/adaptive"
    require(all(p.resolve().is_relative_to(folder) for p in (reports, models)))
    check(reports, models)


if __name__ == "__main__":
    main()
