"""Adapter contract — ingest a transcript into a CapabilityStep stream.

The adapter owns parsing, tool_use <-> tool_result pairing, and the
is_error -> success translation. Classification is delegated to a
``CapabilityMapper`` passed in, so a new harness (a 信创 on-prem Qwen
stack, say) only needs to implement ``ingest`` against this contract.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from ..classes import CapabilityMapper
from ..models import CapabilityStep


class BaseAdapter(ABC):
    """Turn a finished transcript file into an ordered CapabilityStep list."""

    @abstractmethod
    def ingest(self, path: Path, mapper: CapabilityMapper) -> list[CapabilityStep]:
        """Return steps ordered by transcript turn; unmapped tools dropped."""
        raise NotImplementedError
