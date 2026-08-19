"""Baseline — per-class early-window success rate (Wilson 95% lower bound).

The novel unit of DecayWatch: derive each capability class's "normal" success
rate from its *earliest* known-outcome steps, then compare later behavior to
that. The baseline is a Wilson lower bound (not a naive proportion) so a class
with a small early sample isn't handed an artificially confident reference.
"""

from __future__ import annotations

from collections import defaultdict

from .models import Baseline, CapabilityStep
from .stats import success_rate, wilson_lower


def group_by_class(steps: list[CapabilityStep]) -> dict[str, list[CapabilityStep]]:
    """Group ordered steps by capability class, preserving turn order."""
    by_class: dict[str, list[CapabilityStep]] = defaultdict(list)
    for step in steps:
        by_class[step.capability_class].append(step)
    return dict(by_class)


def known_outcomes(steps: list[CapabilityStep]) -> list[CapabilityStep]:
    """Drop unknown-outcome steps (success is None) — they carry no signal."""
    return [s for s in steps if s.success is not None]


def compute_baselines(
    steps: list[CapabilityStep], k: int, min_sample: int
) -> list[Baseline]:
    """Compute a ``Baseline`` per class from its first ``k`` known-outcome steps.

    Classes with fewer than ``min_sample`` known outcomes are skipped — a
    baseline you can't trust is worse than none.
    """
    by_class = group_by_class(steps)
    baselines: list[Baseline] = []
    for cls, class_steps in sorted(by_class.items()):
        known = known_outcomes(class_steps)
        window = known[:k]
        n = len(window)
        if n < min_sample:
            continue
        successes = sum(1 for s in window if s.success)
        baselines.append(
            Baseline(
                capability_class=cls,
                n=n,
                successes=successes,
                success_rate=success_rate(successes, n),
                wilson_low=wilson_lower(successes, n),
            )
        )
    return baselines


def baseline_index(baselines: list[Baseline]) -> dict[str, Baseline]:
    return {b.capability_class: b for b in baselines}
