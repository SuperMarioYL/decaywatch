"""Transcript adapters — ingest a finished session into CapabilitySteps."""

from .base import BaseAdapter
from .claude_code import ClaudeCodeAdapter

__all__ = ["BaseAdapter", "ClaudeCodeAdapter"]
