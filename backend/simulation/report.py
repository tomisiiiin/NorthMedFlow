"""
Summarises simulation results for SCRUM-53: mean +/- standard deviation over
seeds, paired policy comparisons, Markdown tables and an SVG bar chart.

Rows are plain dicts: {"seed", "noise", "capacity_scale", "policy", <metric>: value}.

A finding is only written as an improvement when the paired difference has the
same sign in every seed ("consistent"); otherwise it is reported as mixed. The
text never says more than the numbers in the tables beside it.
"""

import math
from statistics import mean, stdev

# (key, label, higher_is_better, format)
METRICS = [
    ("vital_stockout_days", "Vital stockout-days", False, "{:.0f}"),
    ("weighted_stockout_days", "Criticality-weighted stockout-days", False, "{:.0f}"),
    ("fill_rate", "Fill rate", True, "{:.1%}"),
    ("vital_fill_rate", "Vital fill rate", True, "{:.1%}"),
    ("capacity_use", "Capacity use", None, "{:.1%}"),
]
METRIC_INFO = {key: (label, better, fmt) for key, label, better, fmt in METRICS}

# Okabe-Ito colour-blind-safe palette.
POLICY_COLOURS = ["#E69F00", "#56B4E9", "#009E73", "#CC79A7", "#0072B2", "#D55E00", "#999999"]


def flatten(result) -> dict:
    """SimulationResult -> one row."""
    row = {**result.scenario_label, "policy": result.policy}
    for key, value in result.metrics.items():
        if isinstance(value, dict):
            for inner_key, inner_value in value.items():
                row[f"{key}_{inner_key}"] = inner_value
        else:
            row[key] = value
    return row


def summarize(values) -> tuple[float, float]:
    values = list(values)
    return mean(values), (stdev(values) if len(values) > 1 else 0.0)


def settings_of(rows):
    """(capacity_scale, noise) pairs, tightest capacity last, lowest noise first."""
    return sorted({(r["capacity_scale"], r["noise"]) for r in rows}, key=lambda s: (-s[0], s[1]))


def policies_of(rows):
    seen = []
    for r in rows:
        if r["policy"] not in seen:
            seen.append(r["policy"])
    return seen


def _select(rows, capacity, noise, policy):
    return {r["seed"]: r for r in rows
            if r["capacity_scale"] == capacity and r["noise"] == noise and r["policy"] == policy}


def aggregate(rows, metric, capacity, noise, policy):
    return summarize(r[metric] for r in _select(rows, capacity, noise, policy).values())


def paired_difference(rows, metric, capacity, noise, policy, baseline) -> dict:
    """
    Improvement of `policy` over `baseline`, paired by seed. Positive = policy better
    (fewer stockout-days, or higher fill rate). `direction` is "better"/"worse" only
    if every seed agrees.
    """
    ours = _select(rows, capacity, noise, policy)
    theirs = _select(rows, capacity, noise, baseline)
    seeds = sorted(set(ours) & set(theirs))
    higher_is_better = METRIC_INFO[metric][1]
    sign = 1 if higher_is_better else -1
    diffs = [sign * (ours[s][metric] - theirs[s][metric]) for s in seeds]
    m, sd = summarize(diffs) if diffs else (0.0, 0.0)
    better = sum(d > 0 for d in diffs)
    worse = sum(d < 0 for d in diffs)
    if diffs and better == len(diffs):
        direction = "better"
    elif diffs and worse == len(diffs):
        direction = "worse"
    elif diffs and better == worse == 0:
        direction = "same"
    else:
        direction = "mixed"
    baseline_mean = mean(theirs[s][metric] for s in seeds) if seeds else 0.0
    return {"mean": m, "sd": sd, "better": better, "worse": worse, "n": len(diffs),
            "direction": direction, "baseline_mean": baseline_mean}


def _fmt(metric, value):
    text = METRIC_INFO[metric][2].format(value)
    # "-0" / "-0.0%" is rounding noise, not a loss.
    return text[1:] if text.startswith("-") and not any(c in "123456789" for c in text) else text


def _fmt_pm(metric, m, sd):
    return f"{_fmt(metric, m)} ± {_fmt(metric, sd)}"


def _setting_label(capacity, noise):
    return f"{capacity:.0%} capacity, {noise:.0%} extra noise"


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------

def headline_table(rows) -> str:
    policies = policies_of(rows)
    lines = [
        "| Capacity | Extra noise | " + " | ".join(policies) + " |",
        "|---|---|" + "---:|" * len(policies),
    ]
    for capacity, noise in settings_of(rows):
        cells = [_fmt_pm("vital_stockout_days", *aggregate(rows, "vital_stockout_days", capacity, noise, p))
                 for p in policies]
        lines.append(f"| {capacity:.0%} | {noise:.0%} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def detailed_table(rows) -> str:
    keys = [key for key, *_ in METRICS]
    lines = [
        "| Capacity | Extra noise | Policy | " + " | ".join(METRIC_INFO[k][0] for k in keys) + " |",
        "|---|---|---|" + "---:|" * len(keys),
    ]
    for capacity, noise in settings_of(rows):
        for policy in policies_of(rows):
            cells = [_fmt_pm(k, *aggregate(rows, k, capacity, noise, policy)) for k in keys]
            lines.append(f"| {capacity:.0%} | {noise:.0%} | {policy} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def comparison_table(rows, comparisons, metric) -> str:
    """comparisons: list of (title, policy, baseline)."""
    lines = [
        "| Capacity | Extra noise | " + " | ".join(title for title, _, _ in comparisons) + " |",
        "|---|---|" + "---:|" * len(comparisons),
    ]
    for capacity, noise in settings_of(rows):
        cells = []
        for _, policy, baseline in comparisons:
            d = paired_difference(rows, metric, capacity, noise, policy, baseline)
            cells.append(f"{_fmt_pm(metric, d['mean'], d['sd'])} ({d['better']}/{d['n']} seeds better)")
        lines.append(f"| {capacity:.0%} | {noise:.0%} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def findings(rows, comparisons, metrics=("vital_stockout_days", "weighted_stockout_days", "fill_rate")) -> list[str]:
    """
    One sentence per (comparison, metric), generated from the paired differences.
    Only settings where every seed agrees are counted as better or worse.
    """
    settings = settings_of(rows)
    sentences = []
    for title, policy, baseline in comparisons:
        for metric in metrics:
            label = METRIC_INFO[metric][0].lower()
            results = [(s, paired_difference(rows, metric, *s, policy, baseline)) for s in settings]
            better = [(s, d) for s, d in results if d["direction"] == "better"]
            worse = [(s, d) for s, d in results if d["direction"] == "worse"]
            same = [(s, d) for s, d in results if d["direction"] == "same"]
            mixed = len(settings) - len(better) - len(worse) - len(same)
            text = (f"**{title}, {label}:** {policy} is better in every seed in {len(better)} of {len(settings)} "
                    f"settings, worse in every seed in {len(worse)}, identical in {len(same)} and mixed in {mixed}.")
            if better:
                (cap, noise), d = max(better, key=lambda x: x[1]["mean"])
                relative = (f" (a reduction of {d['mean'] / abs(d['baseline_mean']):.0%} from {baseline}'s "
                            f"{_fmt(metric, d['baseline_mean'])})"
                            if not METRIC_INFO[metric][1] and d["baseline_mean"] else "")
                change = "fewer" if not METRIC_INFO[metric][1] else "higher"
                amount = _fmt_pm(metric, d["mean"], d["sd"])
                text += f" Largest consistent gain: {amount} {change}{relative} at {_setting_label(cap, noise)}."
            if worse:
                (cap, noise), d = min(worse, key=lambda x: x[1]["mean"])
                text += (f" Largest consistent loss: {_fmt_pm(metric, -d['mean'], d['sd'])} "
                         f"{'more' if not METRIC_INFO[metric][1] else 'lower'} at {_setting_label(cap, noise)}.")
            sentences.append(text)
    return sentences


# ---------------------------------------------------------------------------
# SVG chart
# ---------------------------------------------------------------------------

def _escape(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _nice_max(value):
    if value <= 0:
        return 1
    magnitude = 10 ** math.floor(math.log10(value))
    for step in (1, 2, 2.5, 5, 10):
        if value <= step * magnitude:
            return step * magnitude
    return 10 * magnitude


def svg_chart(rows, metric="vital_stockout_days", title=None) -> str:
    """Grouped bars (mean, with +/- 1 sd error bars): one panel per noise level, groups = capacity, bars = policies."""
    policies = policies_of(rows)
    capacities = sorted({r["capacity_scale"] for r in rows}, reverse=True)
    noises = sorted({r["noise"] for r in rows})
    label = METRIC_INFO[metric][0]
    title = title or f"{label} over the 90-day replay (mean ± 1 sd over seeds; lower is better)"

    width, panel_h, top, left, right, legend_h = 860, 230, 50, 64, 20, 28 * math.ceil(len(policies) / 3) + 10
    height = top + panel_h * len(noises) + legend_h + 10
    plot_w = width - left - right
    stats = {(c, n, p): aggregate(rows, metric, c, n, p) for c in capacities for n in noises for p in policies}
    y_max = _nice_max(max(m + sd for m, sd in stats.values()))

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="12">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{width / 2}" y="24" text-anchor="middle" font-size="15" font-weight="600" fill="#1f2328">{_escape(title)}</text>',
    ]

    group_w = plot_w / len(capacities)
    bar_w = group_w * 0.8 / len(policies)
    for i, noise in enumerate(noises):
        y0 = top + i * panel_h
        plot_top, plot_bottom = y0 + 26, y0 + panel_h - 34
        scale = (plot_bottom - plot_top) / y_max
        out.append(f'<text x="{left}" y="{y0 + 14}" font-weight="600" fill="#1f2328">Extra demand noise {noise:.0%}</text>')
        for k in range(5):
            value = y_max * k / 4
            y = plot_bottom - value * scale
            out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="#d0d7de" stroke-width="1"/>')
            out.append(f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" fill="#57606a">{value:g}</text>')
        for g, capacity in enumerate(capacities):
            gx = left + g * group_w + group_w * 0.1
            for b, policy in enumerate(policies):
                m, sd = stats[(capacity, noise, policy)]
                x = gx + b * bar_w
                h = m * scale
                colour = POLICY_COLOURS[b % len(POLICY_COLOURS)]
                out.append(f'<rect x="{x:.1f}" y="{plot_bottom - h:.1f}" width="{bar_w - 2:.1f}" height="{h:.1f}" fill="{colour}">'
                           f'<title>{_escape(policy)}, {capacity:.0%} capacity: {m:.1f} ± {sd:.1f}</title></rect>')
                cx = x + (bar_w - 2) / 2
                lo, hi = plot_bottom - max(0, m - sd) * scale, plot_bottom - (m + sd) * scale
                out.append(f'<line x1="{cx:.1f}" y1="{lo:.1f}" x2="{cx:.1f}" y2="{hi:.1f}" stroke="#1f2328" stroke-width="1.2"/>')
                for yy in (lo, hi):
                    out.append(f'<line x1="{cx - 3:.1f}" y1="{yy:.1f}" x2="{cx + 3:.1f}" y2="{yy:.1f}" stroke="#1f2328" stroke-width="1.2"/>')
            out.append(f'<text x="{left + g * group_w + group_w / 2:.1f}" y="{plot_bottom + 18:.1f}" text-anchor="middle" '
                       f'fill="#1f2328">{capacity:.0%} capacity</text>')
        out.append(f'<line x1="{left}" y1="{plot_bottom}" x2="{width - right}" y2="{plot_bottom}" stroke="#57606a"/>')

    ly = top + panel_h * len(noises) + 6
    for b, policy in enumerate(policies):
        x = left + (b % 3) * (plot_w / 3)
        y = ly + (b // 3) * 28
        out.append(f'<rect x="{x:.1f}" y="{y}" width="14" height="14" fill="{POLICY_COLOURS[b % len(POLICY_COLOURS)]}"/>')
        out.append(f'<text x="{x + 20:.1f}" y="{y + 12}" fill="#1f2328">{_escape(policy)}</text>')
    out.append("</svg>")
    return "\n".join(out)
