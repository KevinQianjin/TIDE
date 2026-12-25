"""Synthetic split calibration. Never refit intervals on a live or evaluation case."""
from functools import lru_cache
import json
from pathlib import Path


@lru_cache(maxsize=1)
def calibration():
    return json.loads(Path(__file__).with_name("bands.json").read_bytes())


def interval(lo, hi, group):
    margin = calibration()["groups"][group]["padding"]
    return [max(0., lo-margin), hi+margin]


def attach(option, selected, quality):
    """Only the untreated and normal-signal recommended policies are calibrated.

    Choosing another site by hand, or dispatching on a weak signal, changes the
    selection rule. Those cases get no calibrated-coverage claim.
    """
    group = quality if option["kind"] == "wait" else (
        "dispatch" if option["id"]==selected and quality=="normal" else None)
    band = interval(*option["interval"],group) if group else None
    return dict(**option, band=band)
