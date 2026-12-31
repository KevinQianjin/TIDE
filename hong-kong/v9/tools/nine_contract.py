"""The original M contract runs first, unchanged. Extra invariants follow."""
import math
from eight_metric_contract import audit as retained
from receipts import canonical, digest, require
from seven_inverse import components
from nine_contrast import LEVELS, SEPARATION


def supplement(a):
    selection = a["decision"]["selection"]
    return selection.get("hydraulicSearch", {}).get("analysis", {}).get("v9")


def validate(a, missing):
    decision = a["decision"]
    analysis = decision["selection"]["hydraulicSearch"]["analysis"]
    d = analysis["v9"]
    require(set(d) == {"version","scope","severity","contrast","priority","additionalReadings"})
    require(d["version"] == 9 and d["scope"] == "locked-forecast-and-analysis" and d["additionalReadings"] == 0)
    rows = {r["i"]:r for r in decision["sites"]}
    mobile = set(a["mobilePlan"])
    found = set(rows) & mobile
    require(found == set(rows) & set(missing))
    require([r["link"] for r in d["severity"]] == sorted(found))
    for x in d["severity"]:
        require(set(x) == {"link","measured","localMedian","interval","estimate",
                            "conditionalMean","fieldUsed","paidRows","conditionedOn"})
        p = rows[x["link"]]
        require(x["measured"] == p["level"] and p["visits"] >= 1 and p["p"] >= .999)
        require(all(type(v) is int and 1 <= v <= 100 for v in
                   [x["localMedian"], x["estimate"], *x["interval"]]))
        require(1 <= x["conditionalMean"] <= 100 and
                x["interval"][0] <= x["estimate"] <= x["interval"][1])
        require(p["lo"] <= x["localMedian"] <= p["hi"] and p["lo"] <= x["estimate"] <= p["hi"])
        require(0 <= x["paidRows"] <= 16384 and 0 <= x["conditionedOn"] < len(rows))
        require(type(x["fieldUsed"]) is bool)
        if not x["fieldUsed"]:
            require(x["localMedian"] == x["estimate"] and x["interval"] == [p["lo"],p["hi"]])
        else:
            require(x["paidRows"] > 0)
    test = d["contrast"]
    require(test["level"] == list(LEVELS) and test["nominalCut"] == SEPARATION)
    require(test["scope"] == "isolated-hypotheses-only" and test["gainMarginalized"] is False)
    candidates = test["candidates"]
    old = {r["link"]:r for r in analysis["alternatives"]}
    require([r["link"] for r in candidates] == list(old))
    require(d["priority"] == [r["link"] for r in sorted(candidates,
            key=lambda v: (-v["projectedYield"],v["link"]))])
    g = components()
    for x in candidates:
        i = x["link"]
        require(0 <= i < len(g) and i not in mobile and i not in rows)
        require(0 < x["paidRows"] <= 16384 and 0 <= x["alternatives"] < len(g))
        require(0 <= x["conditionalPass"] <= 1 and 0 <= x["projectedYield"] <= 1)
        require(abs(x["conditionalPass"]*old[i]["physical"]-x["projectedYield"]) <= 6.e-9)
        require(len(x["healthySigma"]) == len(LEVELS))
        for v,w,j in zip(x["healthySigma"],x["nearestSigma"],x["competitor"], strict=True):
            require(math.isfinite(v) and 0. <= w <= v)
            require(j == -1 or (0 <= j < len(g) and j != i and g[j] == g[i] and j not in rows))


def audit(case, row):
    retained(case, row)
    require(set(row["arms"]) == {"v7","v8"})
    old = row["arms"]["v7"]
    new = row["arms"]["v8"]  # inherited IPC slot for the V9 observer
    for a in (old,new):
        require(a["lock"] == digest(canonical(dict(decision=a["decision"],limitations=a["reasons"]))))
    for key in ("plan","clocks","mobilePlan","readings","channels","seconds","cost","visits","steps",
                "hits","false","foundAt","detected","recovered","matched","exact","status","signal","mae"):
        require(old[key] == new[key], "Changed reference " + key)
    if row["mode"] != "drain" or row["pct"] in (0,100):
        require(old == new and supplement(new) is None)
    else:
        validate(new, row["missing"])
    return True
