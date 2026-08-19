"""Pydantic data model — the owned primitive.

``CapabilityStep`` is the machine-checkable atom: one tool call paired with its
``tool_result.is_error`` outcome. Everything downstream (``Baseline``,
``DecayCurve``, ``DecayAlert``) is derived from a stream of these steps. No
field here is LLM-inferred — ``success`` is ``True``/``False``/``None`` only,
honoring the oracle-absence gate the plan sets.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class CapabilityStep(BaseModel):
    """One machine-checkable agent step, ordered by transcript turn."""

    turn: int = Field(description="Ordered step index from transcript order.")
    capability_class: str = Field(description="Mapped capability class.")
    # False -> the tool_result.is_error was False (a success).
    # True  -> the tool_result.is_error was True  (a failure).
    # None  -> no paired result / unknown outcome; excluded from every rate.
    success: bool | None = Field(
        default=None,
        description="True=success, False=fail, None=unknown (excluded).",
    )


class Baseline(BaseModel):
    """Per-class early-window success rate (Wilson 95% lower bound)."""

    capability_class: str
    n: int = Field(description="Known-outcome steps in the baseline window.")
    successes: int
    success_rate: float
    wilson_low: float


class DecayPoint(BaseModel):
    """One live sliding-window sample on a class's decay curve."""

    turn: int
    live_rate: float
    wilson_low: float
    window_size: int


class DecayCurve(BaseModel):
    """Per-class live curve measured against its baseline."""

    capability_class: str
    baseline: Baseline
    points: list[DecayPoint] = Field(default_factory=list)


class DecayAlert(BaseModel):
    """An early-stop signal: a class's live Wilson-low dropped past baseline."""

    capability_class: str
    baseline_rate: float
    live_rate: float
    drop: float = Field(description="baseline_rate - live_rate (>= 0).")
    fired_at_turn: int
    severity: str = Field(description="'warning' or 'critical'.")
