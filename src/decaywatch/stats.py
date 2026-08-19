"""Wilson score interval — pure Python, no scipy.

The Wilson score interval is statistically honest at small n (unlike the naive
proportion's normal approximation). DecayWatch uses its lower bound both for the
per-class baseline and for the live sliding-window rate, so a class is only
declared "decayed" when the live lower bound drops below the baseline lower
bound by a margin. That keeps a 3/4 live window from crying wolf against a
9/10 baseline.
"""

from __future__ import annotations

import math

# 95% two-sided z. Hardcoded rather than pulled from scipy so the dependency
# list stays at the five pinned libs the plan locks.
Z_95 = 1.959963984540054


def wilson_interval(
    successes: int, total: int, z: float = Z_95
) -> tuple[float, float, float]:
    """Return ``(center, lower, upper)`` of the Wilson score interval.

    ``successes`` are the positive outcomes (``success is True`` steps) out of
    ``total`` known-outcome steps. For ``total == 0`` every value is ``0.0``
    so callers can treat an empty window as "no signal" without branching.
    """
    if total <= 0:
        return 0.0, 0.0, 0.0
    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    margin = (z * math.sqrt(p * (1.0 - p) / total + z2 / (4.0 * total * total))) / denom
    return center, center - margin, center + margin


def wilson_lower(successes: int, total: int, z: float = Z_95) -> float:
    """Lower bound of the Wilson 95% interval — the value DecayWatch compares on."""
    return wilson_interval(successes, total, z)[1]


def success_rate(successes: int, total: int) -> float:
    """Naive proportion; used only for display, never for the alert decision."""
    if total <= 0:
        return 0.0
    return successes / total
