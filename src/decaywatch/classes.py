"""Capability-class taxonomy — config-driven mapping from tool calls to classes.

A ``CapabilityMapper`` turns a ``(tool_name, command)`` pair into a class name.
The taxonomy ships in-box via ``config/capability_classes.yaml``; a frozen
``DEFAULT_TAXONOMY`` mirrors it so an installed CLI works with no file present.
Rules with a ``command_regex`` win over tool-only rules (more specific), so a
Bash call running ``pytest`` maps to ``test-run`` rather than ``exec``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .models import CapabilityStep


@dataclass
class ClassRule:
    """One taxonomy entry: a tool name, an optional command regex, a class."""

    capability_class: str
    tool: str
    command_regex: str | None = None
    _compiled: re.Pattern | None = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.command_regex is not None:
            self._compiled = re.compile(self.command_regex, re.IGNORECASE)

    def matches(self, tool_name: str, command: str | None) -> bool:
        if tool_name != self.tool:
            return False
        if self.command_regex is None:
            return True
        if command is None or self._compiled is None:
            return False
        return bool(self._compiled.search(command))


@dataclass
class CapabilityMapper:
    """Map ``(tool_name, command)`` to a capability class."""

    rules: list[ClassRule]

    def classify(self, tool_name: str, command: str | None = None) -> str | None:
        # Specificity ordering: a rule that constrains the command is more
        # specific than a bare tool match, so check regex rules first.
        for rule in self.rules:
            if rule.command_regex is not None and rule.matches(tool_name, command):
                return rule.capability_class
        for rule in self.rules:
            if rule.command_regex is None and rule.matches(tool_name, command):
                return rule.capability_class
        return None

    def map_step(
        self, turn: int, tool_name: str, command: str | None, success: bool | None
    ) -> CapabilityStep | None:
        cls = self.classify(tool_name, command)
        if cls is None:
            return None
        return CapabilityStep(turn=turn, capability_class=cls, success=success)


def _rules_from_records(records: list[dict]) -> list[ClassRule]:
    rules: list[ClassRule] = []
    for rec in records:
        match = rec.get("match", {})
        if isinstance(match, str):
            rules.append(ClassRule(capability_class=rec["class"], tool=match))
            continue
        tool = match.get("tool")
        if not tool:
            raise ValueError(f"class rule for {rec['class']!r} has no tool")
        rules.append(
            ClassRule(
                capability_class=rec["class"],
                tool=tool,
                command_regex=match.get("command_regex"),
            )
        )
    return rules


# Frozen fallback so `uv tool install decaywatch` works with zero config.
# Keep in sync with config/capability_classes.yaml (the canonical, editable copy).
DEFAULT_TAXONOMY: list[dict] = [
    {"class": "test-run", "match": {"tool": "Bash", "command_regex": r"\b(pytest|unittest|npm test|yarn test|cargo test|go test|jest|mocha|rspec)\b"}},
    {"class": "file-mutation", "match": {"tool": "Bash", "command_regex": r"\b(git (commit|push|add|merge|rebase)|chmod|chown|mv|rm|mkdir|cp)\b"}},
    {"class": "exec", "match": {"tool": "Bash"}},
    {"class": "file-mutation", "match": {"tool": "Write"}},
    {"class": "file-mutation", "match": {"tool": "Edit"}},
    {"class": "file-mutation", "match": {"tool": "MultiEdit"}},
    {"class": "file-mutation", "match": {"tool": "NotebookEdit"}},
    {"class": "file-read", "match": {"tool": "Read"}},
    {"class": "file-read", "match": {"tool": "Glob"}},
    {"class": "file-read", "match": {"tool": "Grep"}},
    {"class": "file-read", "match": {"tool": "LS"}},
    {"class": "file-read", "match": {"tool": "TodoRead"}},
    {"class": "delegation", "match": {"tool": "Task"}},
    {"class": "search", "match": {"tool": "WebSearch"}},
    {"class": "search", "match": {"tool": "WebFetch"}},
]


def default_mapper() -> CapabilityMapper:
    return CapabilityMapper(rules=_rules_from_records(DEFAULT_TAXONOMY))


def load_mapper(config_path: Path | None = None) -> CapabilityMapper:
    """Load a mapper from yaml, falling back to the bundled default.

    Resolution order: explicit ``config_path`` -> ``config/capability_classes.yaml``
    in the current dir -> ``DEFAULT_TAXONOMY``. A candidate file that exists but
    cannot be parsed raises ``ValueError`` carrying the config path — a
    hand-edited taxonomy is user input the CLI must fail on cleanly, not a
    traceback.
    """
    candidates: list[Path] = []
    if config_path is not None:
        candidates.append(config_path)
    else:
        candidates.append(Path("config") / "capability_classes.yaml")
        candidates.append(Path("capability_classes.yaml"))

    for path in candidates:
        if path.is_file():
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            except yaml.YAMLError as exc:
                raise ValueError(f"{path}: invalid YAML: {exc}") from exc
            if not isinstance(data, dict):
                raise ValueError(f"{path}: expected a top-level mapping with a 'classes' list")
            records = data.get("classes", [])
            if not isinstance(records, list):
                raise ValueError(f"{path}: 'classes' must be a list of rules")
            if records:
                try:
                    return CapabilityMapper(rules=_rules_from_records(records))
                except (re.error, KeyError, ValueError, AttributeError, TypeError) as exc:
                    raise ValueError(f"{path}: invalid class rule: {exc}") from exc
            break
    return default_mapper()
