"""Generate the result sections of the two manuals from the checked ledgers."""

from decimal import Decimal, ROUND_HALF_UP
from common import ROOT
from receipts import require, digest
import json
import sys

if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

FOLDER = ROOT / "reports/autonomy"
HEAD = "<!-- six:results -->"
END = "<!-- /six:results -->"
NOISE = {"100": "1×", "150": "1.5×", "200": "2×"}


def table(header, rows):
    data = ["| " + " | ".join(h) + " |" for h in (header, ["---"] + ["---:"] * (len(header) - 1))]
    for row in rows:
        require(len(row) == len(header))
        data.append("| " + " | ".join(map(str, row)) + " |")
    return "\n".join(data)


def percent(x):
    # Match the report's decimal half-up formatting, including 464 / 512.
    value = (100 * Decimal(str(x))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{value}%"


def count(a, b):
    if not b:
        return "—"
    return f"{a:,}/{b:,} · {percent(Decimal(a) / Decimal(b))}"


def rate(t):
    return count(t["exact"], t["n"])


def interval(x, pp=False):
    if not x:
        return "—"
    if pp:
        return f"{100 * x[0]:+.2f} ~ {100 * x[1]:+.2f}"
    return f"{percent(x[0])} ~ {percent(x[1])}"


def value(a, b, key):
    return f"{a[key]:.2f} → {b[key]:.2f}"


def section(doc, en, short):
    def desc(zh, eng):
        return eng if en else zh

    def arm(suite, m, group, method="v6"):
        return doc["trials"][suite]["networks"][m][group]["arms"][method]

    parts = []
    systems = {"supply": desc("供水", "Supply"), "drain": desc("雨水渠", "Drains")}
    network = desc("管網", "Network")
    visits = desc("平均到場", "Mean visits")
    false = desc("誤報", "Extra sites")
    scene = desc("條件", "Condition")
    strict = desc("完整成功", "Exact passes")
    missing = desc("失聯區找回", "Recovered in gaps")
    points = desc("逐點召回", "All-site recall")
    trial = desc("獨立題", "Fresh")
    old = desc("原題", "v5 cases")
    if short:
        rows = []
        for m, label in systems.items():
            for z, scale in NOISE.items():
                a, b = (arm("stress", m, "noise-" + z, t) for t in ("v5", "v6"))
                rows.append(
                    [
                        label + " · " + scale,
                        percent(a["strictRate"]),
                        rate(b),
                        value(a, b, "visits"),
                        b["false"],
                    ]
                )
        parts.append(table([scene, "v5", "v6 " + strict, visits + " · v5 → v6", "v6 " + false], rows))
        rows = []
        for m, label in systems.items():
            a, b = (arm("network", m, "partial", t) for t in ("v5", "v6"))
            rows.append(
                [
                    label,
                    count(b["hits"], b["truth"]),
                    count(a["recovered"], a["missing"]),
                    count(b["recovered"], b["missing"]),
                    value(a, b, "mobile"),
                ]
            )
        parts.append("### " + desc("部分失聯，另計找回多少故障", "Partial coverage, scored by fault"))
        parts.append(
            table(
                [
                    network,
                    "v6 " + points,
                    "v5 " + missing,
                    "v6 " + missing,
                    desc("平均補查", "Mean extra visits") + " · v5 → v6",
                ],
                rows,
            )
        )
        return "\n\n".join(parts)

    parts.append("### " + desc("全站回應時的逐題比較", "Paired results with full coverage"))
    for m, label in systems.items():
        rows = []
        for suite, tag in [("stress", trial), ("regression", old)]:
            for z, scale in NOISE.items():
                group = "noise-" + z
                a, b = (arm(suite, m, group, t) for t in ("v5", "v6"))
                row = doc["trials"][suite]["networks"][m][group]
                d = row["change"]["v5"]
                fixed = row["arms"].get("v6fixed")
                rows.append(
                    [
                        tag + " · " + scale,
                        rate(a),
                        rate(fixed) if fixed else "—",
                        rate(b),
                        interval(b["strict95"]),
                        f"+{d['wins']} / −{d['losses']}",
                        value(a, b, "visits"),
                        b["false"],
                    ]
                )
        parts.append("#### " + label)
        parts.append(
            table(
                [
                    scene,
                    "v5",
                    desc("v6 固定時機", "v6 fixed"),
                    "v6",
                    "v6 · 95%",
                    desc("轉對 / 轉錯", "Gains / losses"),
                    visits + " · v5 → v6",
                    "v6 " + false,
                ],
                rows,
            )
        )
        rows = []
        for z, scale in NOISE.items():
            b = arm("stress", m, "noise-" + z)
            rows.append(
                [
                    scale,
                    b["strictWrong"],
                    b["inconclusiveMatch"],
                    b["negative"]["alerts"],
                    f"{b['severityMAE']:.3f}",
                    f"{b['mapMetres']:.2f}",
                    b["p95Visits"],
                    f"{b['actions']:.2f}",
                    f"{b['channels']:,.2f}",
                ]
            )
        parts.append(
            table(
                [
                    trial,
                    desc("錯誤定案", "Wrong verdict"),
                    desc("全中但未確定", "Inconclusive match"),
                    desc("空白題誤報", "False alarms on blanks"),
                    desc("程度誤差 · 百分點", "Severity MAE · pp"),
                    desc("點位誤差 · m", "Pin MAE · m"),
                    desc("到場 P95", "Visits P95"),
                    desc("平均步數", "Mean actions"),
                    desc("平均遠端通道", "Mean channels"),
                ],
                rows,
            )
        )

    parts.append("### " + desc("鎖定時的異常數量估計", "Fault-count estimates at lock"))
    rows = []
    for m, label in systems.items():
        strata = [("stress", "noise-" + z, x) for z, x in NOISE.items()]
        strata.append(("network", "partial", desc("部分失聯", "Gaps")))
        for suite, key, name in strata:
            entry = arm(suite, m, key)
            b = entry["conditionalCount"]
            rows.append(
                [
                    label + " · " + name,
                    f"{b['n']:,}/{entry['n']:,}",
                    count(b["inBand"], b["n"]),
                    count(b["centre"], b["n"]),
                    "—" if b["width"] is None else f"{b['width']:.3f}",
                ]
            )
    parts.append(
        table(
            [
                scene,
                desc("有估計的題數", "With estimate"),
                desc("90% 區間涵蓋", "In 90% band"),
                desc("眾數正確", "Mode correct"),
                desc("平均寬度", "Mean width"),
            ],
            rows,
        )
    )
    parts.append(
        desc(
            "本表只檢查鎖定時的數量估計。區間寬度為上限減下限。失聯題以回應區的實際故障數加上獨立查證的正確補查數作對照。尚未觀測的故障不在這個數量估計之內，仍全部計入逐點召回分母。數量正確也可能選錯管段。",
            "This checks only the count estimate at lock. Width is the upper bound minus the lower bound. Under outages, the reference count includes true faults in responding areas and correctly recovered faults elsewhere. All unseen faults still count in site recall. A correct count can include incorrect sites.",
        )
    )

    parts.append("### " + desc("部分失聯時的逐點查證", "Faults found under partial coverage"))
    rows = []
    for suite, tag in [("network", trial), ("placed", old)]:
        for m, label in systems.items():
            g = doc["trials"][suite]["networks"][m]["partial"]
            for key in g["arms"]:
                t = g["arms"][key]
                rows.append(
                    [
                        tag + " · " + label,
                        key,
                        count(t["hits"], t["truth"]),
                        count(t["recovered"], t["missing"]),
                        t["false"],
                        f"{t['mobile']:.2f}",
                        f"{t['visits']:.2f}",
                        f"{t['cost']:,.2f}",
                    ]
                )
    parts.append(
        table(
            [
                scene,
                desc("策略", "Policy"),
                points,
                missing,
                false,
                desc("補查", "Extra"),
                visits,
                desc("平均成本", "Mean cost"),
            ],
            rows,
        )
    )

    rows = []
    for suite, tag in [("network", trial), ("placed", old)]:
        for m, label in systems.items():
            g = doc["trials"][suite]["networks"][m]["partial"]
            pair = g["bootstrap"]["v5"]
            x = pair["hiddenRecall"]
            weak = [g["arms"][k]["byPoint"]["1-4"] for k in ("v5", "v6")]
            rows.append(
                [
                    tag + " · " + label,
                    f"{100 * x['effect']:+.2f}",
                    interval(x["paired95"], True),
                    " ~ ".join(f"{q:+.2f}" for q in pair["mobile"]["paired95"]),
                    *[count(w["recovered"], w["missing"]) for w in weak],
                ]
            )
    parts.append(
        table(
            [
                scene,
                desc("失聯找回差 · 百分點", "Recovery Δ · pp"),
                desc("配對 95% · 百分點", "Paired 95% · pp"),
                desc("補查差 95% · 次", "Extra visits Δ · 95%"),
                "1–4% · v5",
                "1–4% · v6",
            ],
            rows,
        )
    )
    parts.append(
        desc(
            "「1–4%」只計本身屬於這個程度、且初查時沒有回應的故障。差值以 v6 減 v5。補查也包含在總到場次數內。",
            "The 1–4% columns count only individual faults in that severity range whose station failed to respond. Differences are v6 minus v5. Total visits include the extra visits.",
        )
    )

    rows = []
    for m, label in systems.items():
        for layout, desc_layout in (
            ("scattered", desc("分散", "Scattered")),
            ("cluster", desc("成片", "Clustered")),
        ):
            a, b = (arm("network", m, "pct-37-" + layout, key) for key in ("v5", "v6"))
            require(a["n"] == b["n"] and a["truth"] == b["truth"] and a["missing"] == b["missing"])
            rows.append(
                [
                    label + " · " + desc_layout,
                    b["n"],
                    count(a["hits"], a["truth"]),
                    count(b["hits"], b["truth"]),
                    count(a["recovered"], a["missing"]),
                    count(b["recovered"], b["missing"]),
                    value(a, b, "mobile"),
                ]
            )
    parts.append(
        "#### "
        + desc("同為 37% 回應，失聯位置有多重要？", "What changes at the same 37% response rate?")
    )
    parts.append(
        table(
            [
                trial,
                desc("題數", "Cases"),
                "v5 " + points,
                "v6 " + points,
                "v5 " + missing,
                "v6 " + missing,
                desc("平均補查", "Mean extra visits") + " · v5 → v6",
            ],
            rows,
        )
    )
    parts.append(
        desc(
            "每行使用相同題目比較 v5 和 v6。分散和成片兩組各自抽題，不能把它們的差距全部歸因於測站分布。下方 50% 回應率的分布對照另用同一批題目更換失聯位置。重新抽取量測雜訊也不會令離線測站恢復回應。",
            "Each row compares v5 and v6 on the same incidents. Scattered and clustered rows use different incidents, so station layout alone may not explain their difference. The 50% layout comparison below holds incidents fixed across both layouts. Fresh measurement noise does not restore offline stations.",
        )
    )

    parts.append("### " + desc("相同補查上限下的失聯區找回率", "Recovery at common extra-visit caps"))
    rows = []
    for m, label in systems.items():
        for a in ("v5", "v6"):
            t = arm("network", m, "partial", a)
            rows.append(
                [label + " · " + a] + [percent(t["hiddenAt"][str(n)]) for n in (1, 2, 4, 8, 12, 24)]
            )
    parts.append(table([trial, "1", "2", "4", "8", "12", "24"], rows))
    parts.append(
        desc(
            "按每題的實際到場次序截取前 K 次補查，只計入最終已鎖定的正確位置。重測佔用次數，提早停下的策略沒有額外補查。這個比較保留原路徑，未重新訓練各個上限下的策略。",
            "These are prefixes of actual extra visits, including repeats. Only final locked hits count. A policy that stops early receives no additional checks. The policies were not retrained for each cap.",
        )
    )

    parts.append(
        "### " + desc("分布、容量及連續讀數相關性", "Layout, capacity and correlated readings")
    )
    rows = []
    for m, label in systems.items():
        for s, k, c in [
            ("layout", "scattered", desc("50% 分散", "50% scattered")),
            ("layout", "cluster", desc("50% 成片", "50% clustered")),
            ("capacity", "pct-100-noise-100", "96 · 100% · 1×"),
            ("capacity", "pct-100-noise-200", "96 · 100% · 2×"),
            ("capacity", "pct-37-noise-150", "96 · 37% · 1.5×"),
            ("correlated", "noise-200", desc("相關雜訊 2×", "Correlated 2×")),
        ]:
            a, b = (arm(s, m, k, t) for t in ("v5", "v6"))
            rows.append(
                [
                    label + " · " + c,
                    rate(a),
                    rate(b),
                    percent(a["recall"]),
                    percent(b["recall"]),
                    value(a, b, "visits"),
                    b["false"],
                ]
            )
    parts.append(
        table(
            [
                scene,
                "v5 " + strict,
                "v6 " + strict,
                "v5 " + points,
                "v6 " + points,
                visits + " · v5 → v6",
                "v6 " + false,
            ],
            rows,
        )
    )
    parts.append(
        desc(
            "50% 分布對照沿用 v5 的同題測試，每網 128 題重用兩次。容量對照每網 8 題，各有 96 處故障。額外相關雜訊測試每網 1,024 題，未與主要測試合併。",
            "The original 50% layout comparison uses 128 cases twice per network. The capacity check has eight cases per network, each with 96 faults. The extra correlated-noise study uses 1,024 cases per network and is reported separately.",
        )
    )
    parts.extend(impact_tables(en))
    return "\n\n".join(parts)


def review_breakdown(report):
    """Descriptive, post-opening check. Use only published synthetic cases."""
    from collections import Counter
    import numpy as np
    from six_impact import equipment, make_world, JudgeDevice, perform, check_protocol

    seed = check_protocol()["seed"]
    detail = {"supply": Counter(), "drain": Counter()}
    for row in report["trials"]:
        if row["availability"] != 37:
            continue
        m, i = row["mode"], row["index"]
        world = make_world(m, seed, i)
        d = JudgeDevice(m, world, equipment(seed, m, i), "adaptive", 37, row["noise"])
        linked = d.plant.pairs[d.online].ravel()
        online = set(linked[linked >= 0].tolist())
        truth = {pos for pos, *_ in world["sites"]}
        hidden = truth - online
        lock = row["lock"]
        seen = {s["i"] for s in lock["prediction"]["sites"]}
        g = detail[m]
        g.update(
            dict(
                cases=1,
                total=len(truth),
                hits=len(truth & seen),
                missing=len(hidden),
                recovered=len(hidden & seen),
            )
        )
        if row["review"] is None:
            continue
        rev = row["review"]
        require(rev["sameStations"] and rev["newDraws"])
        p = rev["prediction"]
        option = lock["actions"][lock["chosen"]]
        remaining = set(np.flatnonzero(perform(option, d.plant.levels)["after"]).tolist())
        found = {s["i"] for s in p["sites"]}
        require(remaining <= truth)
        g.update(
            dict(
                active=1,
                affected=bool(remaining),
                residual=len(remaining),
                silent=len(remaining & hidden),
                new=len(remaining - seen),
                extra=p["selection"]["extra"],
                visits=p["visits"],
                after=len(remaining & found),
            )
        )
    for m, g in detail.items():
        group = report["summary"]["outcomes"][m]["37"]
        a = group["interventions"]
        require(
            g["cases"] == group["n"] and g["total"] == group["truth"] and g["hits"] == group["hits"]
        )
        require(
            g["active"] == a["n"] and g["residual"] == a["residual"] and g["after"] == a["hitsAfter"]
        )
        require(0 <= g["recovered"] <= g["missing"] <= g["total"] and 0 <= g["extra"] <= g["visits"])
    return detail


def impact_tables(en):
    def localize(zh, eng):
        return eng if en else zh

    def fmt(x):
        if x is None:
            return "—"
        value = Decimal(str(x)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        return f"{value:,.3f}"

    report = json.loads((FOLDER / "impact.json").read_bytes())
    cfg = digest((FOLDER / "impact-protocol.json").read_bytes())
    info = report["summary"]
    require(info["protocol"] == cfg and info["inspections"] == 96)
    scene = localize("管網及回應率", "Network and response")
    rows, changes, reviews = [], [], []
    worst = 0
    for m, label in (("supply", localize("供水", "Supply")), ("drain", localize("雨水渠", "Drains"))):
        for rate in ("100", "37"):
            value = info["outcomes"][m][rate]
            a = value["interventions"]
            worst = max(worst, value["maximumImbalance"])
            key = label + " · " + rate + "%"
            n = a["n"]
            require(n + value["choice"].get("wait", 0) == value["n"] == 24 and n > 0)
            rows.append(
                [
                    key,
                    value["n"],
                    value["n"] - n,
                    n,
                    a["better"],
                    a["equal"],
                    value["higherCostThanWaiting"],
                    count(value["best"], value["n"]),
                ]
            )
            changes.append(
                [
                    key,
                    fmt(value["baselineMAE"]),
                    fmt(a["meanExpected"]),
                    fmt(a["meanSaved"]),
                    fmt(a["effectMAE"]),
                    a["positiveVolume"],
                    a["negativeVolume"],
                ]
            )
            reviews.append(
                [
                    key,
                    n,
                    count(a["exactAfter"], n),
                    count(a["matchedAfter"], n),
                    a["residual"],
                    a["hitsAfter"],
                    a["falseAfter"],
                    value["remaining"],
                ]
            )
    return [
        "### " + localize("選了這個方案，結果有沒有改善？", "Did the selected action help?"),
        localize(
            "另外抽取每網 24 題，各在 100% 與 37% 測站回應下測一次。每個故障數與雜訊組合各一題，包含空白題。先以隔離程序鎖定診斷，再以已交出的讀數和位置鎖定預測及建議。揭曉後，在同一合成世界重算所有候選方案和不處理的結果。全部 96 組均保留，與定位主試驗分開。",
            "Each network has 24 extra incidents, one per fault-count and noise combination including blanks. Each was run with 100% and 37% station response. An isolated worker locked the diagnosis. Observations and committed sites determined the forecast and recommendation. After opening, every offered action and waiting were simulated in the same incident. All 96 conditions are retained separately from the main detection study.",
        ),
        table(
            [
                scene,
                localize("題數", "Cases"),
                localize("監測", "Wait"),
                localize("執行", "Act"),
                localize("較好", "Better"),
                localize("相同", "Equal"),
                localize("較差", "Worse"),
                localize("事後最優", "Best offered"),
            ],
            rows,
        ),
        localize(
            "較好、相同及較差只比較有執行的題目，對照是同題不處理。評分包括影響、殘餘異常、延誤和費用。選擇前計入預測風險，事後按模擬結果評分。事後最優以所有題目為分母，包含監測及並列最優，只比較當時可選的方案。",
            "Better, equal and worse compare executed actions with waiting on the same incident. The loss score includes impact, residual faults, delay and cost. Selection includes an uncertainty allowance. Outcomes use realized simulated loss. Best offered includes all cases, waiting and ties, and compares only the options actually offered.",
        ),
        "#### " + localize("30 分鐘內的水量改變 · m³", "Thirty-minute volume changes · m³"),
        table(
            [
                scene,
                localize("不處理 MAE", "Wait MAE"),
                localize("預計減少", "Expected"),
                localize("模擬減少", "Realized"),
                localize("減量 MAE", "Effect MAE"),
                localize("減少題數", "Decreased"),
                localize("增加題數", "Increased"),
            ],
            changes,
        ),
        localize(
            "供水計漏水量，雨水渠計溢流量。不處理 MAE 為全部題目的水量預測平均絕對誤差。其餘各欄只計執行題。減量為不處理減去處理後的水量。兩個減量欄列平均值，減量 MAE 按逐題差距取絕對值再平均。減少和增加均不包括水量相同的題目。",
            "Volume means leakage for supply and overflow for drains. Wait MAE is mean absolute error of untreated volume across all cases. Remaining columns cover executed actions only. Savings are untreated minus treated volume. Expected and realized are means. Effect MAE averages the absolute prediction error for each paired difference. Unchanged cases are excluded from the increase and decrease counts.",
        ),
        "#### " + localize("獨立複查", "Independent reinspection"),
        table(
            [
                scene,
                localize("複查題數", "Rechecks"),
                localize("完整成功", "Strict"),
                localize("位置全中", "Set match"),
                localize("殘餘處數", "Residuals"),
                localize("複查命中", "Found"),
                localize("多報", "Extra"),
                localize("含監測的殘餘", "Residuals incl. waits"),
            ],
            reviews,
        ),
        localize(
            f"執行後共 {info['rechecks']} 次新盲查，保留測站佈局和雜訊檔，改抽獨立誤差。新的隔離程序不接收上一輪預測或工作單。殘餘包括未處理、未發現及處理後仍有異常的位置。最後一欄另計監測題的未處理異常。所有候選方案的預測及揭曉後模擬，最大相對水量誤差為 {worst:.3e}。樣本小且共用模擬器，不能推論真實工程的效益。",
            f"After execution, {info['rechecks']} new blind inspections kept the station layout and noise level but used fresh measurement errors. A new isolated worker received no previous prediction or work order. Residual sites include untreated, missed and incompletely treated faults. The last column also includes all untreated faults in wait cases. Maximum relative water balance error across projected and opened options was {worst:.3e}. This small study uses a shared simulator and cannot establish real-world effectiveness.",
        ),
        "#### "
        + localize("37% 回應時，哪些故障留了下來？", "Which faults remained at 37% response?"),
        localize(
            "以下為揭曉後的補充分析。首查兩欄包含每網 24 題，使用分散失聯。其餘各欄只計已執行的題目。複查到場包含對照、重測和補查，補查是到場總數的一部分。",
            "This is a descriptive analysis after opening. The first two detection columns include all 24 incidents per network with scattered outages. Remaining columns cover interventions only. Review visits include controls, repeated measurements and extra dispatches. The extra column is a subset of visits.",
        ),
        table(
            [
                localize("管網", "Network"),
                localize("首查命中", "Initial hits"),
                localize("首查失聯區命中", "Initial hits in gaps"),
                localize("仍有異常的題目", "Cases with residuals"),
                localize("殘餘中仍失聯", "Still offline"),
                localize("殘餘中首查未發現", "Unseen at first"),
                localize("複查到場", "Review visits"),
                localize("其中補查", "Extra"),
                localize("複查命中", "Found again or newly"),
            ],
            [
                [
                    localize("供水", "Supply") if m == "supply" else localize("雨水渠", "Drains"),
                    count(g["hits"], g["total"]),
                    count(g["recovered"], g["missing"]),
                    count(g["affected"], g["active"]),
                    count(g["silent"], g["residual"]),
                    count(g["new"], g["residual"]),
                    g["visits"],
                    g["extra"],
                    count(g["after"], g["residual"]),
                ]
                for m, g in review_breakdown(report).items()
            ],
        ),
        localize(
            "相同測站佈局下，換一批雜訊仍可能留下相同的盲區。複查沒有新增命中時，應保留未查證範圍，不能據此判定整個管網已恢復正常。這項分析不改動既定評分。",
            "Fresh measurement errors can leave the same gaps in coverage. When a recheck finds no additional sites, unobserved areas still require verification. The result cannot establish that the entire network is clear. This analysis leaves the original grades unchanged.",
        ),
        localize(
            "[成效規格](../reports/autonomy/impact-protocol.json) · [逐題結果](../reports/autonomy/impact.json) · [重播工具](../tools/six_impact.py)",
            "[Design](../reports/autonomy/impact-protocol.json) · [Outcomes](../reports/autonomy/impact.json) · [Replay](../tools/six_impact.py)",
        ),
    ]


def render(write=False):
    doc = json.loads((FOLDER / "metrics.json").read_bytes())
    require(
        doc["protocol"] == digest((FOLDER / "protocol.json").read_bytes())
        and not doc.get("development")
    )
    for en in (False, True):
        ext = ".en.md" if en else ".md"
        for short in (False, True):
            path = ROOT / (("README" if short else "docs/V6") + ext)
            raw = path.read_text(encoding="utf8")
            require(raw.count(HEAD) == raw.count(END) == 1)
            s = (
                raw.split(HEAD)[0]
                + HEAD
                + "\n\n"
                + section(doc, en, short)
                + "\n\n"
                + END
                + raw.split(END)[1]
            )
            if write:
                path.write_text(s, encoding="utf8", newline="\n")
            require(
                path.read_text(encoding="utf8") == s, "Changed result tables in " + str(path.name)
            )
    print("Chinese and English summaries match the trial ledger.", flush=True)


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["--write"]))
    render("--write" in sys.argv)
