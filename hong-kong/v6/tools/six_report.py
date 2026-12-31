"""Build the standalone bilingual report from verified records and aggregates."""

import base64
import json
import sys
from common import ROOT
from receipts import require, digest, canonical

sys.path.insert(0, str(ROOT / "tools"))

REPORT = ROOT / "docs/v6-results.html"
SOURCE = ROOT / "reports/autonomy"
TEMPLATE = ROOT / "tools/six_results.html"


def encode(name):
    return base64.b64encode((ROOT / name).read_bytes()).decode("ascii")


def decision_data(report):
    # Compact numeric rows for the four independent outcome strata. Exclude
    # site IDs, random draws and the measurement transcript.
    from six_impact import grade, check_protocol

    seed = check_protocol()["seed"]
    results = {}
    for row in report["trials"]:
        assessment = grade(row, seed)
        key = row["mode"] + "-" + str(row["availability"])
        lock = row["lock"]
        review = row["review"]
        actual = row["observed"]
        predicted = lock["projected"]
        offered = []
        for option in lock["decision"]["alternatives"]:
            plan = option["id"]
            offered.append(
                dict(
                    id=plan,
                    cost=option["cost"],
                    delay=option["delay"],
                    work=option["work"],
                    leak=actual[plan]["metrics"].get("loss"),
                    surface=actual[plan]["metrics"].get("waterHeld"),
                    pumped=actual[plan]["metrics"].get("pumped"),
                    before=option["score"],
                    after=actual[plan]["loss"],
                    estimate=round(predicted["wait"]["volume"] - predicted[plan]["volume"], 4),
                    result=round(
                        actual["wait"]["metrics"]["volume"] - actual[plan]["metrics"]["volume"], 4
                    ),
                )
            )
        p = lock["prediction"]
        record = dict(
            index=row["index"],
            noise=row["noise"],
            status=p["status"],
            truth=assessment["truth"],
            hits=assessment["hits"],
            residual=assessment["residual"],
            afterExact=assessment.get("exactAfter"),
            afterHits=assessment.get("hitsAfter"),
            confirmed=len(p["sites"]),
            selected=lock["chosen"],
            plans=offered,
            review=review["prediction"]["status"] if review else None,
            reviewed=len(review["prediction"]["sites"]) if review else None,
            commitment=row["commitment"],
        )
        results.setdefault(key, []).append(record)
    return results


def compact(src):
    metrics = {}
    fields = "byPoint n exact strictRate strict95 missed matched hits false recovered hiddenRecall hiddenAt mobile visits actions recall missing inconclusiveMatch".split()
    for key in ("stress", "network", "regression", "placed"):
        records = src["trials"][key]["networks"]
        nets = {}
        for mode, slices in records.items():
            items = {}
            for name, view in slices.items():
                arms = {
                    a: {k: v[k] for k in fields}
                    for a, v in view["arms"].items()
                    if a in ("v5", "v6", "v6fixed")
                }
                item = dict(arms=arms, change={"v5": view["change"]["v5"]})
                if name == "partial":
                    item["bootstrap"] = {
                        "v5": {"hiddenRecall": view["bootstrap"]["v5"]["hiddenRecall"]}
                    }
                items[name] = item
            nets[mode] = items
        metrics[key] = dict(networks=nets)
    if src.get("development"):
        impact = src.get("impact", {})
    else:
        impact = decision_data(json.loads((SOURCE / "impact.json").read_bytes()))
        require(set(impact) == {m + "-" + r for m in ("drain", "supply") for r in ("100", "37")})
        require(all([e["index"] for e in group] == list(range(24)) for group in impact.values()))
    return dict(
        protocol=src["protocol"],
        trials=metrics,
        impact=impact,
        development=bool(src.get("development")),
    )


def render(src):
    meta = canonical(compact(src)).replace("<", "\\u003c")
    font = ROOT / "web/vendor/manrope.woff2"
    page = (
        TEMPLATE.read_text(encoding="utf8")
        .replace("@FONT@", encode(font))
        .replace("@MARK@", encode("web/mark.svg"))
        .replace("@METRICS@", meta)
    )
    return page.encode("utf8")


def release(write=False):
    src = json.loads((SOURCE / "metrics.json").read_bytes())
    require(
        not src.get("development")
        and src["protocol"] == digest((SOURCE / "protocol.json").read_bytes())
    )
    page = render(src)
    if write:
        REPORT.write_bytes(page)
    require(REPORT.read_bytes() == page)
    print("Standalone results match the v6 ledger", len(page), "bytes", flush=True)


if __name__ == "__main__":
    release(True)
