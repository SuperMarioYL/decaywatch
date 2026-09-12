"""Claude Code transcript adapter (verified signal substrate).

A Claude Code session is a JSONL file: one event per line. Assistant events
carry ``tool_use`` blocks (the call: name + input); later user events carry
``tool_result`` blocks (the outcome, with ``is_error``). This adapter pairs the
two by ``tool_use_id`` and translates the field the whole primitive rests on:

    tool_result.is_error == False (or absent) -> success = True
    tool_result.is_error == True             -> success = False
    no paired result                          -> success = None  (unknown, excluded)

``turn`` is the order in which the tool_use appears in the file, so the stream
is deterministic regardless of timestamp parsing. No content heuristics, no LLM
inference — only the machine-checkable ``is_error`` field, per the
oracle-absence gate.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..classes import CapabilityMapper
from ..models import CapabilityStep
from .base import BaseAdapter


class ClaudeCodeAdapter(BaseAdapter):
    """Ingest a finished Claude Code session .jsonl into CapabilitySteps."""

    def ingest(self, path: Path, mapper: CapabilityMapper) -> list[CapabilityStep]:
        # tool_use_id -> (turn, tool_name, command); insertion order == file order.
        tool_uses: dict[str, tuple[int, str, str | None]] = {}
        results: dict[str, bool] = {}
        seen_result_ids: set[str] = set()

        turn = 0
        with Path(path).open(encoding="utf-8") as fh:
            for raw_line in fh:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    # Skip non-JSON lines rather than abort the whole session.
                    continue
                content = _content_blocks(event)
                if content is None:
                    continue
                for block in content:
                    if not isinstance(block, dict):
                        # Plain-string content items are schema-legal and carry
                        # no tool signal — skip instead of crashing on .get.
                        continue
                    btype = block.get("type")
                    if btype == "tool_use":
                        tool_id = block.get("id")
                        name = block.get("name", "")
                        if not tool_id:
                            continue
                        command = _extract_command(block.get("input"))
                        tool_uses[tool_id] = (turn, name, command)
                        turn += 1
                    elif btype == "tool_result":
                        tool_id = block.get("tool_use_id")
                        if not tool_id or tool_id in seen_result_ids:
                            continue
                        seen_result_ids.add(tool_id)
                        results[tool_id] = _success_from_result(block)

        steps: list[CapabilityStep] = []
        # Iterate in insertion order (== transcript turn order).
        for tool_id, (t, name, command) in tool_uses.items():
            success = results.get(tool_id)  # None if no paired result
            step = mapper.map_step(t, name, command, success)
            if step is not None:
                steps.append(step)
        return steps


def _content_blocks(event: dict) -> list[dict] | None:
    """Return the message.content blocks, or None if the event carries none."""
    message = event.get("message")
    if not isinstance(message, dict):
        return None
    content = message.get("content")
    if isinstance(content, str):
        return None
    if isinstance(content, list):
        return content
    return None


def _extract_command(tool_input: object) -> str | None:
    """Pull the shell command out of a Bash tool_use input, if present."""
    if isinstance(tool_input, dict):
        cmd = tool_input.get("command")
        if isinstance(cmd, str):
            return cmd
    return None


def _success_from_result(result_block: dict) -> bool:
    """Translate a tool_result's is_error flag into a success boolean.

    Claude Code sets ``is_error`` explicitly; an absent flag means the call did
    not error, so it counts as a success. Only a missing *result* yields
    ``success=None`` upstream (handled by the absent-key path in ``ingest``).
    """
    return not bool(result_block.get("is_error", False))
