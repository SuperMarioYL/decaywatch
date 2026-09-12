"""Reporting — Rich TUI for humans, JSON for machines.

The Rich view renders a per-class decay curve as a block-character sparkline
against the baseline, then a red panel when an early-stop alert fires. The JSON
view dumps the pydantic models verbatim so a CI guardrail (m3/Pro) can consume
the same verdict without a TTY.
"""

from __future__ import annotations

import json

from rich.align import Align
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .models import Baseline, DecayAlert, DecayCurve

# 8 levels of vertical block, low -> high, for a zero-dependency sparkline.
_BARS = "▁▂▃▄▅▆▇█"


def _sparkline(values: list[float], floor: float = 0.0, ceil: float = 1.0) -> str:
    """Render a 0..1 series as a compact unicode bar series."""
    if not values:
        return ""
    span = ceil - floor or 1.0
    out = []
    for v in values:
        clamped = max(floor, min(ceil, v))
        idx = int((clamped - floor) / span * (len(_BARS) - 1))
        out.append(_BARS[idx])
    return "".join(out)


def _rate_cell(rate: float) -> Text:
    pct = f"{rate * 100:.0f}%"
    if rate >= 0.75:
        return Text(pct, style="green")
    if rate >= 0.5:
        return Text(pct, style="yellow")
    return Text(pct, style="red")


def render_baselines(baselines: list[Baseline], console: Console) -> None:
    table = Table(title="Per-capability baseline (early window, Wilson 95% lower bound)")
    table.add_column("Capability class", style="bold")
    table.add_column("n", justify="right")
    table.add_column("Success rate", justify="right")
    table.add_column("Wilson low", justify="right")
    for b in baselines:
        table.add_row(
            b.capability_class,
            str(b.n),
            _rate_cell(b.success_rate),
            _rate_cell(b.wilson_low),
        )
    console.print(table)


def render_decay(
    curves: list[DecayCurve], alerts: list[DecayAlert], console: Console
) -> None:
    alert_by_class = {a.capability_class: a for a in alerts}
    table = Table(title="Live decay — per capability class vs. baseline")
    table.add_column("Capability class", style="bold")
    table.add_column("Baseline", justify="right")
    table.add_column("Live", justify="right")
    table.add_column("Curve (low → high)", overflow="fold")
    table.add_column("Status", justify="center")

    for curve in curves:
        live_values = [p.live_rate for p in curve.points]
        spark = _sparkline(live_values)
        live_rate = curve.points[-1].live_rate if curve.points else curve.baseline.success_rate
        alert = alert_by_class.get(curve.capability_class)
        if alert is not None:
            status = Text("DECAYED", style="bold red")
            style = "red"
        elif not curve.points:
            status = Text("no live sample", style="dim")
            style = "dim"
        else:
            status = Text("ok", style="green")
            style = "green"
        table.add_row(
            Text(curve.capability_class, style=style),
            _rate_cell(curve.baseline.success_rate),
            _rate_cell(live_rate),
            Text(spark, style=style),
            status,
        )
    console.print(table)

    for alert in alerts:
        console.print(
            Panel(
                Align.center(
                    Text.assemble(
                        ("Early-stop: ", "bold red"),
                        (f"{alert.capability_class} decayed ", "bold"),
                        (f"{alert.baseline_rate * 100:.0f}%", "yellow"),
                        (" → ", "dim"),
                        (f"{alert.live_rate * 100:.0f}%", "red"),
                        (f"  (drop {alert.drop * 100:.0f} pts at turn {alert.fired_at_turn}, ", "dim"),
                        (alert.severity, "bold red" if alert.severity == "critical" else "yellow"),
                        (")", "dim"),
                    )
                ),
                border_style="red",
                title="DecayWatch alert",
            )
        )


def baselines_to_json(baselines: list[Baseline]) -> str:
    return json.dumps(
        {"baselines": [b.model_dump() for b in baselines]}, indent=2, ensure_ascii=False
    )


def decay_to_json(
    curves: list[DecayCurve],
    alerts: list[DecayAlert],
    reason: str | None = None,
) -> str:
    """Verdict payload for watch/guard; ``reason`` explains a cannot-judge result."""
    payload = {
        "curves": [c.model_dump() for c in curves],
        "alerts": [a.model_dump() for a in alerts],
        "alert_fired": bool(alerts),
    }
    if reason is not None:
        payload["reason"] = reason
    return json.dumps(payload, indent=2, ensure_ascii=False)
