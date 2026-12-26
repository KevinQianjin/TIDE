"""Independent calibration of intervals around the simulated peak depth.

No test records are read. Use the smallest extended 5–95% posterior interval
containing the independent outcome as the score, per sensor setting and policy.
"""
import argparse
import json
import math
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"experiments"))
from flood import batch, catalog, write_csv, RAIN

SEED_CAL = 74721255
COUNTS = dict(single=120,healthy=15,weak=40)
CHECKS = 16


def expansion(rows):
    scores = sorted(max(0., r["lo"]-r["actual"], r["actual"]-r["hi"]) for r in rows)
    k = math.ceil(.9*(len(scores)+1))
    return dict(n=len(rows),rank=k,padding=scores[k-1])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--release",action="store_true")
    args = parser.parse_args()
    output = ROOT/"reports" if args.release else ROOT/".work"/"calibration"
    output.mkdir(parents=True,exist_ok=True)
    target = ROOT/"app"/"harbour"/"flood"/"bands.json"
    start = time.perf_counter()
    rows = []
    for profile in range(len(RAIN)):
        batch_rows, actions = batch(profile,COUNTS,CHECKS,{},SEED_CAL)
        catalog.cache_clear()
        for x in batch_rows:
            rows.append(dict(profile=profile,trial=x["sample"],group="weak" if x["group"]=="weak" else "normal",
                             lo=x["lo"],hi=x["hi"],actual=x["observed"]))
        for x in actions:
            if x["pick"]!="wait":
                rows.append(dict(profile=profile,trial=x["sample"],group="dispatch",
                                 lo=x["lo"],hi=x["hi"],actual=x["actual"]))
        print(f"Calibration {profile+1}/{len(RAIN)} | {time.perf_counter()-start:.1f}s",flush=True)
    bands = {k:expansion([x for x in rows if x["group"]==k]) for k in ("normal","weak","dispatch")}
    write_csv(output/"flood-calibration.csv",rows)
    result = dict(schema=1,seed=SEED_CAL,nominal=.9,groups=bands)
    print(result)
    path = target if args.release else output/"bands.json"
    path.write_text(json.dumps(result,indent=2)+"\n","utf8",newline="\n")
    if not args.release:
        assert target.read_bytes()==path.read_bytes()
        assert (output/"flood-calibration.csv").read_bytes()==(ROOT/"reports"/"flood-calibration.csv").read_bytes()
        print("PASS  Calibration and trial records match byte for byte.")


if __name__=="__main__":
    main()
