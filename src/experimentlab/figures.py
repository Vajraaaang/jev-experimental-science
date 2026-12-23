"""Dependency-free SVG figures. All plotted quantities come from the replay."""

from collections import Counter
from html import escape

INK = "#132b40"
MUTED = "#496175"
RULE = "#d2dfe2"
TEAL = "#00756b"
OCHRE = "#b14321"
BLUE = "#3758a5"
PAPER = "#f8faf9"


class Chart:
    def __init__(self, title, height, description):
        self.items = [
            (
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {height}" '
                f'width="1000" height="{height}" role="img" font-family="Arial, Helvetica, sans-serif">'
            ),
            f"<title>{escape(title)}</title><desc>{escape(description)}</desc>",
        ]
        self.box(0, 0, 1000, height, PAPER)
        self.text(36, 48, title, 29, bold=True)

    def box(self, x, y, w, h, color, radius=0):
        self.items.append(
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
            f'rx="{radius}" fill="{color}"/>'
        )

    def text(self, x, y, value, size=18, color=INK, anchor="start", bold=False):
        weight = 700 if bold else 400
        self.items.append(
            f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{color}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(value))}</text>'
        )

    def dot(self, x, y, r, color):
        self.items.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{color}"/>')

    def flow(self, x1, y1, x2, y2, width, color):
        mid = (x1 + x2) / 2
        self.items.append(
            f'<path d="M{x1} {y1} C{mid} {y1} {mid} {y2} {x2} {y2}" '
            f'stroke="{color}" stroke-width="{width}" fill="none"/>'
        )

    def render(self):
        return "\n".join([*self.items, "</svg>", ""])


def decision_paths(summary, rows):
    paths = Counter(row["measurements"] for row in rows)
    labels = {"": "Stop immediately", "3": "One control", "3 7 1": "Control → test → control"}
    if paths.keys() != labels.keys() or any(row["jev"] != 36 for row in rows):
        raise ValueError("Update path labels for new decisions")
    n = len(rows)
    hits = summary["decisions"]["jev"]["best"]
    g = Chart(
        "Three paths to the same final decision",
        363,
        "Band width counts systems. All paths end without an intervention.",
    )
    for x, label in [(36, "MEASUREMENTS"), (501, "JEV’S CHOICE"), (738, "HINDSIGHT CHECK")]:
        g.text(x, 93, label, 15, MUTED, bold=True)
    g.box(36, 108, 928, 1, RULE)
    tick = 11
    top = 215 - tick * n / 2
    cursor = top
    for (key, label), y in zip(labels.items(), (150, 218, 286), strict=True):
        count = paths[key]
        width = tick * count
        g.text(36, y + 7, count, 24, BLUE, bold=True)
        g.text(73, y + 6, label, 19)
        g.flow(302, y, 480, cursor + width / 2, width, "#b9caeb")
        g.box(296, y - width / 2, 6, width, BLUE)
        cursor += width
    g.box(478, top, 6, n * tick, BLUE)
    g.text(566, 213, f"{n} of {n}", 33, INK, "middle", True)
    g.text(566, 242, "No change", 20, INK, "middle")
    cursor = top
    for count, y, label, color, light in [
        (hits, 164, "Best available choice", TEAL, "#94d5c6"),
        (n - hits, 259, "Better choice available", OCHRE, "#f2c1ab"),
    ]:
        width = tick * count
        g.flow(648, cursor + width / 2, 728, y, width, light)
        g.box(728, y - width / 2, 6, width, color)
        g.text(752, y + 7, count, 25, color, bold=True)
        g.text(781, y + 6, label, 18)
        cursor += width
    g.text(
        36,
        339,
        "Each band counts systems. A control measures the system without changing any input.",
        17,
        MUTED,
    )
    return g.render()


def forecast_gap(stats):
    g = Chart(
        "Where the forecast error came from",
        367,
        "Mean Brier scores for the same questions, split by whether a causal path exists.",
    )
    g.text(36, 82, "Mean Brier score   ·   lower is better", 18, MUTED)
    for x, label, color in [(563, "Bayesian reference", TEAL), (809, "Jev", OCHRE)]:
        g.dot(x, 76, 7, color)
        g.text(x + 15, 82, label, 18, color, bold=True)

    def scale(value):
        return 316 + (value - 0.14) * 2950

    for tick in (0.15, 0.20, 0.25, 0.30):
        x = scale(tick)
        g.text(x, 121, f"{tick:.2f}", 16, MUTED, "middle")
        g.box(x, 133, 1, 157, RULE)
    g.text(956, 121, "Gap", 17, MUTED, "end")
    for k, (key, label) in enumerate(
        [("no_path", "No causal path"), ("path", "Causal path"), ("all", "All forecasts")]
    ):
        group = stats[key]
        y = 158 + k * 55
        a, b = [group["brier"][method] for method in ("posterior", "jev")]
        g.text(36, y + 6, label, 19, bold=True)
        g.text(285, y + 5, f"n = {group['n']}", 17, MUTED, "end")
        g.box(scale(a), y - 2, scale(b) - scale(a), 4, "#a5b7bf")
        for value, delta, color, anchor in [(a, -14, TEAL, "end"), (b, 14, OCHRE, "start")]:
            g.dot(scale(value), y, 8, color)
            g.text(scale(value) + delta, y + 6, f"{value:.3f}", 18, color, anchor, True)
        g.text(956, y + 6, f"{group['gap']:+.3f}", 19, INK, "end", True)
    g.box(36, 303, 928, 1, RULE)
    g.text(
        36,
        339,
        f"{stats['no_path_gap_share']:.0%} of the total gap came from measurements the intervention could not affect.",
        19,
    )
    return g.render()


def time_and_cost(rows, calls):
    g = Chart(
        "Time and input cost for each decision run",
        455,
        "Bars sum request times and remaining elapsed time. All eight cases are shown.",
    )
    shades = ("#3d61ac", "#008274", "#c5d1d8")
    for x, label, color in zip(
        (36, 211, 368), ("Forecast calls", "Choice calls", "Other time"), shades, strict=True
    ):
        g.box(x, 72, 15, 15, color, 2)
        g.text(x + 24, 86, label, 17, MUTED)
    for x, label in ((36, "System"), (183, "Calls"), (807, "Total"), (963, "Input USD")):
        g.text(x, 129, label, 17, MUTED, "start" if x == 36 else "end", True)
    for t in range(5):
        x = 221 + t * 120
        g.text(x, 129, f"{t / 2:g} s", 16, MUTED, "middle")
        g.box(x, 141, 1, 247, RULE)
    for i, case in enumerate(sorted(rows, key=lambda r: r["decision_seconds"])):
        name, seconds = case["case"], case["decision_seconds"]
        receipts = [r for r in calls if r["role"] == "decision" and r["case"] == name]
        parts = [
            sum(r["latency_ms"] for r in receipts if r["stage"] == k) / 1000
            for k in ("forecast", "choice")
        ]
        parts.append(seconds - sum(parts))
        x, y = 221, 156 + 31 * i
        g.text(36, y + 6, name, 18)
        g.text(183, y + 6, len(receipts), 18, INK, "end")
        for value, color in zip(parts, shades, strict=True):
            g.box(x, y - 9, 240 * value, 18, color)
            x += 240 * value
        g.text(807, y + 6, f"{seconds:.2f} s", 18, INK, "end", True)
        g.text(963, y + 6, f"${case['decision_usd']:.6f}", 18, INK, "end")
    g.box(36, 400, 928, 1, RULE)
    g.text(
        36,
        431,
        "Other time includes reset, reference calculations, simulation and logging.",
        17,
        MUTED,
    )
    return g.render()


def figures(summary, tables):
    return {
        "decisions.svg": decision_paths(summary, tables["cases"]),
        "forecast-gap.svg": forecast_gap(summary["forecasts"]),
        "time-and-cost.svg": time_and_cost(tables["cases"], tables["calls"]),
    }
