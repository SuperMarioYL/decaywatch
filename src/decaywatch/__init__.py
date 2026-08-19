"""DecayWatch — capability-decay sentinel for long agent runs.

Baselines per-capability success rates from early turns using machine-checkable
signals (``tool_result.is_error``), then watches each class's live rate and
fires an early-stop alert when a class decays past its baseline. Offline,
deterministic, no model call.
"""

from __future__ import annotations

__version__ = "0.1.0"

__all__ = ["__version__"]
