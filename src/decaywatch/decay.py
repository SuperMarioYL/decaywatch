"""Decay detection — live sliding window vs. the per-class baseline.

For each class with a baseline, a window of the last ``window_size`` known-outcome
steps slides through the session. At every position with enough sample, the
live Wilson lower bound is compared to the baseline Wilson lower bound. An
early-stop alert fires the first time the live lower bound drops below the
baseline lower bound by ``margin`` — statistically honest at small n, so a 3/4
bad window can't cry wolf against a 9/10 baseline, but a real collapse can.
"""

from __future__ import annotations

from .baseline import baseline_index, group_by_class, known_outcomes
from .models import Baseline, CapabilityStep, DecayAlert, DecayCurve, DecayPoint
from .stats import success_rate, wilson_lower


def compute_decay(
    steps: list[CapabilityStep],
    baselines: list[Baseline],
    *,
    window_size: int,
    min_sample: int,
    margin: float,
) -> tuple[list[DecayCurve], list[DecayAlert]]:
    """Return per-class decay curves and the alerts that fired."""
    by_class = group_by_class(steps)
    base_idx = baseline_index(baselines)

    curves: list[DecayCurve] = []
    alerts: list[DecayAlert] = []
    for cls, class_steps in sorted(by_class.items()):
        baseline = base_idx.get(cls)
        if baseline is None:
            continue  # no trusted baseline -> nothing to compare against
        known = known_outcomes(class_steps)
        curve, alert = _slide_class(known, baseline, window_size, min_sample, margin)
        curves.append(curve)
        if alert is not None:
            alerts.append(alert)
    return curves, alerts


def _slide_class(
    known: list[CapabilityStep],
    baseline: Baseline,
    window_size: int,
    min_sample: int,
    margin: float,
) -> tuple[DecayCurve, DecayAlert | None]:
    points: list[DecayPoint] = []
    alert: DecayAlert | None = None
    threshold = baseline.wilson_low - margin
    for i in range(len(known)):
        start = max(0, i - window_size + 1)
        window = known[start : i + 1]
        n = len(window)
        if n < min_sample:
            continue
        successes = sum(1 for s in window if s.success)
        live_rate = success_rate(successes, n)
        wl = wilson_lower(successes, n)
        points.append(
            DecayPoint(turn=window[-1].turn, live_rate=live_rate, wilson_low=wl, window_size=n)
        )
        # The alert needs three things together, or it cries wolf:
        #  1. a *full* window (n >= window_size) — a stable, fair sample;
        #  2. the live Wilson-lower below the baseline Wilson-lower by `margin`
        #     (the plan's rule — statistically honest at small n);
        #  3. the live point rate actually below the baseline rate — guards
        #     against the small-n Wilson widening that fires on a perfect run.
        if (
            alert is None
            and n >= window_size
            and wl < threshold
            and live_rate < baseline.success_rate
        ):
            drop = baseline.success_rate - live_rate
            severity = "critical" if live_rate < baseline.success_rate / 2 else "warning"
            alert = DecayAlert(
                capability_class=baseline.capability_class,
                baseline_rate=baseline.success_rate,
                live_rate=live_rate,
                drop=drop,
                fired_at_turn=window[-1].turn,
                severity=severity,
            )
    return DecayCurve(
        capability_class=baseline.capability_class, baseline=baseline, points=points
    ), alert
