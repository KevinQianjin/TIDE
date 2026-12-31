"""Generate a bilingual coverage chart and a machine-readable audit table.

The table is descriptive. For each newer method, count its final correct
mobile confirmations first obtained within a common prefix of paid visits.
That prefix ends when the first of the four methods stops. Remote channels
are already matched. This retrospective comparison cannot forecast the
behaviour of a policy retrained for a different visit budget.
"""

import argparse
import csv
import io
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

from common import ROOT
from receipts import require

sys.path.insert(0, str(ROOT / "tools"))
from selection_bench import GRID, ARMS, NETWORKS, COST_STATION, VISIT
from selection_stats import rows

CSV = Path("reports/selection/coverage.csv")
CHART = Path("docs/response-recall.svg")
NEW = ARMS[1:]


def prefix(arm, hidden, cap):
    """Map a mobile visit number to its ordinal among *all* paid visits."""
    inspected = set(arm["fieldVisits"])
    local = [i for i in arm["planned"] if i >= 0]
    positions = [(j, i) for j, i in enumerate(local, 1) if i in inspected]
    require(
        [i for _, i in positions] == arm["fieldVisits"]
        and len(local) == arm["visits"]
        and 0 <= cap <= len(local),
        "Visit ordering",
    )
    count = 0
    for i, t in arm["fixedAt"]:
        require(1 <= t <= len(positions) and positions[t - 1][1] == i, "Confirmation ordinal")
        if i in hidden and positions[t - 1][0] <= cap:
            count += 1
    require(count <= arm["recovered"], "Common-cost comparison")
    return count


def compare(cases):
    caps = []
    remote = 0
    for r in cases:
        arms = [r["arms"][key] for key in NEW]
        require(
            all(a["channelLedger"] == arms[0]["channelLedger"] for a in arms), "Equipment differs"
        )
        caps.append(min(a["visits"] for a in arms))
        remote += arms[0]["channels"]
    answer = []
    for method in ARMS:
        ins = [r["arms"][method] for r in cases]
        recovered = sum(a["recovered"] for a in ins)
        counts = {
            f"recovered_by_mobile_{n}": sum(
                t <= n and i in r["missing"]
                for a, r in zip(ins, cases, strict=True)
                for i, t in a["fixedAt"]
            )
            for n in (1, 3, 6, 12, 24)
        }
        require(counts["recovered_by_mobile_24"] == recovered, "Mobile total")
        same = method in NEW
        answer.append(
            dict(
                method=method,
                cases=len(cases),
                faults=sum(len(r["truth"]) for r in cases),
                hits=sum(a["hits"] for a in ins),
                false_positives=sum(a["false"] for a in ins),
                sets_matched=sum(a["matched"] for a in ins),
                strict=sum(a["exact"] for a in ins),
                silent_faults=sum(len(r["missing"]) for r in cases),
                recovered=recovered,
                remote_channels=sum(a["channels"] for a in ins),
                visits=sum(a["visits"] for a in ins),
                mobile_visits=sum(a["mobile"] for a in ins),
                cost=round(sum(a["cost"] for a in ins), 2),
                **counts,
                common_visits=sum(caps) if same else "",
                common_cost=round(COST_STATION * remote + VISIT * sum(caps), 2) if same else "",
                recovered_by_common_visit=sum(
                    prefix(a, r["missing"], cap) for a, r, cap in zip(ins, cases, caps, strict=True)
                )
                if same
                else "",
            )
        )
    return answer


def table(network):
    data = []
    for mode in NETWORKS:
        available = [r for r in network if r["mode"] == mode]
        for pct in (*GRID, "partial"):
            subset = [
                r for r in available if (0 < r["pct"] < 100 if pct == "partial" else r["pct"] == pct)
            ]
            require(subset, "Missing coverage group")
            for metrics in compare(subset):
                data.append(dict(network=mode, responding_pct=pct, **metrics))
    return data


def chart(tab):
    # Fixed geometry keeps the labels legible even when the markers coincide.
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": "0 0 1200 672",
            "role": "img",
            "aria-labelledby": "heading desc",
            "width": "1200",
            "height": "672",
        },
    )
    ET.SubElement(
        svg, "title", id="heading"
    ).text = "失聯時的故障召回率 · Fault recall under partial coverage"
    ET.SubElement(svg, "desc", id="desc").text = (
        "The earlier paired survey and the automatic controller on the same synthetic cases. "
        "The controller can purchase extra channels and visits. Each row covers 192 cases per network. "
        "請參閱附表核對每組的命中、誤報、到場和成本。"
    )
    dark, sub, grid, base, auto = "#102A43", "#40576D", "#D7E2EA", "#53667A", "#006C65"

    def rect(x, y, w, h, col):
        ET.SubElement(svg, "rect", x=str(x), y=str(y), width=str(w), height=str(h), fill=col)

    def line(x, y, x1, y1, color, width=1):
        ET.SubElement(
            svg,
            "line",
            x1=str(x),
            y1=str(y),
            x2=str(x1),
            y2=str(y1),
            stroke=color,
            **{"stroke-width": str(width), "stroke-linecap": "round"},
        )

    def label(x, y, s, size=18, col=dark, weight=400, anchor="start"):
        ET.SubElement(
            svg,
            "text",
            x=str(x),
            y=str(y),
            fill=col,
            **{
                "font-family": "Segoe UI, Arial, Microsoft JhengHei, PingFang TC, sans-serif",
                "font-size": str(size),
                "font-weight": str(weight),
                "text-anchor": anchor,
            },
        ).text = str(s)

    def dot(x, y, col, solid):
        ET.SubElement(
            svg,
            "circle",
            cx=str(x),
            cy=str(y),
            r="5.5",
            fill=col if solid else "white",
            stroke=col,
            **{"stroke-width": "2.5"},
        )

    rect(0, 0, 1200, 672, "#F7FAFC")
    label(32, 46, "故障召回率  /  Fault recall", 29, dark, 700)
    label(32, 82, "按回應測站比例分組   ·   192 cases per network and response level", 18, sub)
    for x, text, col, solid in (
        (748, "前版查證  Paired", base, False),
        (957, "自動選模  Auto", auto, True),
    ):
        dot(x, 44, col, solid)
        label(x + 15, 51, text, 19, col, 600)
    index = {(r["network"], r["responding_pct"], r["method"]): r for r in tab}
    for mode, offset, title in (("supply", 24, "供水   Supply"), ("drain", 612, "雨水渠   Drainage")):
        rect(offset, 108, 564, 478, "#FFFFFF")
        label(offset + 19, 144, title, 23, dark, 700)
        label(offset + 19, 181, "回應", 16, sub, 600)
        left = offset + 85
        for k in (0, 25, 50, 75, 100):
            x = left + 2.92 * k
            label(x, 181, str(k) + "%", 15, sub, 400, "middle")
            line(x, 194, x, 568, grid)
        label(offset + 460, 181, "Paired", 16, base, 600, "end")
        label(offset + 545, 181, "Auto", 16, auto, 600, "end")
        for j, pct in enumerate(GRID[1:-1]):
            y = 214 + j * 42
            label(offset + 54, y + 6, str(pct) + "%", 17, dark, 600, "end")
            v = []
            for method in ("paired", "auto"):
                row = index[(mode, pct, method)]
                require(row["cases"] == 192 and row["faults"] == 888, "Unexpected network design")
                v.append(row["hits"] * 100 / row["faults"])
            x0, x1 = [round(left + 2.92 * rate, 3) for rate in v]
            line(x0, y + 4, x1, y - 4, "#91B7BD", 3)
            dot(x0, y + 4, base, False)
            dot(x1, y - 4, auto, True)
            label(offset + 460, y + 6, f"{v[0]:.1f}%", 18, base, 400, "end")
            label(offset + 545, y + 6, f"{v[1]:.1f}%", 18, auto, 700, "end")
    label(
        32,
        620,
        "同一批合成案例。自動選模可付費補測。各組均有失聯，無法通過全網嚴格判定。",
        18,
        dark,
        600,
    )
    label(
        32,
        651,
        "Same synthetic cases. Auto can buy additional measurements. Partial coverage prevents a conclusive network verdict.",
        17,
        sub,
    )
    ET.indent(svg)
    return ET.tostring(svg, encoding="unicode") + "\n"


def render(network):
    tab = table(network)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(tab[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(tab)
    return {CSV: buf.getvalue(), CHART: chart(tab)}


def check(network, write=False):
    for name, body in render(network).items():
        path = ROOT / name
        require(path.resolve().is_relative_to(ROOT) and not path.is_symlink())
        if write:
            path.write_text(body, encoding="utf-8", newline="\n")
        require(path.read_text(encoding="utf-8") == body, f"Wrong data in {name}")
    print("Common-visit analysis and coverage chart verified", flush=True)


if __name__ == "__main__":
    opt = argparse.ArgumentParser(description=__doc__)
    opt.add_argument("--write", action="store_true", help="Rebuild the chart and CSV in this copy")
    check(rows("network"), opt.parse_args().write)
