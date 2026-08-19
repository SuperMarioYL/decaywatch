"""DecayWatch decay-detection tests.

Builds synthetic Claude Code JSONL transcripts in a tmp dir (decayed vs. clean),
then asserts: the adapter pairs tool_use↔tool_result by id and translates
is_error→success; the classifier maps Bash+pytest→test-run; the baseline is the
Wilson lower bound of the early window; `watch` fires an alert + non-zero exit
on a decayed class and exits 0 silently on a clean one.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from decaywatch.baseline import compute_baselines, group_by_class, known_outcomes
from decaywatch.classes import default_mapper
from decaywatch.cli import app
from decaywatch.decay import compute_decay
from decaywatch.models import CapabilityStep
from decaywatch.stats import wilson_interval, wilson_lower
from decaywatch.adapters.claude_code import ClaudeCodeAdapter

runner = CliRunner()


def _event(tool_id: str, tool: str, command: str | None, is_error: bool, i: int) -> list[str]:
    """Return the assistant (tool_use) + user (tool_result) JSONL lines."""
    tu_input = {"command": command} if command is not None else {}
    assistant = {
        "type": "assistant",
        "message": {
            "role": "assistant",
            "content": [
                {"type": "tool_use", "id": tool_id, "name": tool, "input": tu_input}
            ],
        },
        "uuid": f"a{i}",
        "parentUuid": f"u{i-1}" if i else None,
        "timestamp": f"2026-01-01T00:00:{i % 60:02d}Z",
    }
    user = {
        "type": "user",
        "message": {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": tool_id, "content": "ok", "is_error": is_error}
            ],
        },
        "uuid": f"u{i}",
        "parentUuid": f"a{i}",
        "timestamp": f"2026-01-01T00:00:{i % 60:02d}Z",
    }
    return [json.dumps(assistant), json.dumps(user)]


def _write(path: Path, calls: list[tuple[str, str | None, bool]]) -> None:
    lines: list[str] = []
    for i, (tool, cmd, is_error) in enumerate(calls):
        lines.extend(_event(f"toolu_{i:03d}", tool, cmd, is_error, i))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _decayed_calls() -> list[tuple[str, str | None, bool]]:
    # 20 successful Bash exec calls, then 20 failing — the exec class decays.
    return [("Bash", "ls -la", False)] * 20 + [("Bash", "ls -la", True)] * 20


def _clean_calls() -> list[tuple[str, str | None, bool]]:
    return [("Bash", "ls -la", False)] * 40


def _write_decayed(tmp_path: Path) -> Path:
    p = tmp_path / "decayed.jsonl"
    _write(p, _decayed_calls())
    return p


def _write_clean(tmp_path: Path) -> Path:
    p = tmp_path / "clean.jsonl"
    _write(p, _clean_calls())
    return p


# --- unit: stats ----------------------------------------------------------------

def test_wilson_bounds_empty_and_extremes():
    assert wilson_interval(0, 0) == (0.0, 0.0, 0.0)
    center, low, high = wilson_interval(0, 20)
    # All-fail: center pulled toward 0 by the Wilson correction, low is 0.
    assert low == 0.0
    assert 0.0 < center < 0.2
    c2, low2, high2 = wilson_interval(20, 20)
    # All-success: lower bound is well above 0.8 for n=20.
    assert low2 > 0.8
    assert high2 <= 1.0
    assert wilson_lower(20, 20) == low2


# --- unit: classifier ----------------------------------------------------------

def test_classifier_maps_bash_pytest_to_test_run():
    mapper = default_mapper()
    assert mapper.classify("Bash", "pytest -q tests") == "test-run"
    assert mapper.classify("Bash", "ls -la") == "exec"
    assert mapper.classify("Read", None) == "file-read"
    assert mapper.classify("Write", None) == "file-mutation"
    assert mapper.classify("Task", None) == "delegation"
    assert mapper.classify("UnknownTool", None) is None


# --- unit: adapter -------------------------------------------------------------

def test_adapter_pairs_and_translates_is_error(tmp_path):
    path = _write_decayed(tmp_path)
    steps = ClaudeCodeAdapter().ingest(path, default_mapper())
    # All calls are Bash exec, no unmapped, so every step is class "exec".
    assert len(steps) == 40
    assert all(s.capability_class == "exec" for s in steps)
    # turns are 0..39 in file order
    assert [s.turn for s in steps] == list(range(40))
    # first 20 success True, last 20 success False
    assert all(s.success is True for s in steps[:20])
    assert all(s.success is False for s in steps[20:])


def test_adapter_drops_unknown_outcome_when_no_result(tmp_path):
    # A tool_use with no paired result -> success None, still a step if mapped.
    path = tmp_path / "orphan.jsonl"
    assistant = {
        "type": "assistant",
        "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "toolu_x", "name": "Bash", "input": {"command": "echo hi"}}
        ]},
    }
    path.write_text(json.dumps(assistant) + "\n", encoding="utf-8")
    steps = ClaudeCodeAdapter().ingest(path, default_mapper())
    assert len(steps) == 1
    assert steps[0].success is None
    assert known_outcomes(steps) == []


# --- unit: baseline + decay (core primitive) ----------------------------------

def test_baseline_is_wilson_lower_of_early_window(tmp_path):
    path = _write_decayed(tmp_path)
    steps = ClaudeCodeAdapter().ingest(path, default_mapper())
    baselines = compute_baselines(steps, k=20, min_sample=5)
    assert len(baselines) == 1
    b = baselines[0]
    assert b.capability_class == "exec"
    assert b.n == 20
    assert b.successes == 20
    assert b.success_rate == 1.0
    assert b.wilson_low > 0.8  # 20/20 -> honest lower bound


def test_watch_fires_alert_on_decayed_class(tmp_path):
    path = _write_decayed(tmp_path)
    steps = ClaudeCodeAdapter().ingest(path, default_mapper())
    baselines = compute_baselines(steps, k=20, min_sample=5)
    curves, alerts = compute_decay(
        steps, baselines, window_size=20, min_sample=5, margin=0.05
    )
    assert len(alerts) == 1
    alert = alerts[0]
    assert alert.capability_class == "exec"
    assert alert.live_rate < alert.baseline_rate
    assert alert.drop > 0
    assert alert.severity in {"warning", "critical"}
    # the curve has live points past the baseline window
    assert len(curves) == 1
    assert curves[0].points  # non-empty


def test_watch_clean_transcript_no_alert(tmp_path):
    path = _write_clean(tmp_path)
    steps = ClaudeCodeAdapter().ingest(path, default_mapper())
    baselines = compute_baselines(steps, k=20, min_sample=5)
    _, alerts = compute_decay(steps, baselines, window_size=20, min_sample=5, margin=0.05)
    assert alerts == []


# --- cli: baseline + watch exit codes -----------------------------------------

def test_cli_baseline_writes_json(tmp_path):
    path = _write_decayed(tmp_path)
    out = tmp_path / "baseline.json"
    result = runner.invoke(app, ["baseline", str(path), "--output", str(out)])
    assert result.exit_code == 0, result.output
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["baselines"][0]["capability_class"] == "exec"
    assert data["baselines"][0]["success_rate"] == 1.0


def test_cli_watch_exits_nonzero_on_decay(tmp_path):
    path = _write_decayed(tmp_path)
    result = runner.invoke(app, ["watch", str(path), "--json"])
    assert result.exit_code == 1, result.output
    payload = json.loads(result.stdout)
    assert payload["alert_fired"] is True
    assert payload["alerts"][0]["capability_class"] == "exec"


def test_cli_watch_exits_zero_on_clean(tmp_path):
    path = _write_clean(tmp_path)
    result = runner.invoke(app, ["watch", str(path), "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["alert_fired"] is False
    assert payload["alerts"] == []


# --- edge: min_sample filters weak classes ------------------------------------

def test_baseline_skips_classes_below_min_sample(tmp_path):
    # Only 2 exec calls -> below min_sample=5, no baseline emitted.
    path = tmp_path / "tiny.jsonl"
    _write(path, [("Bash", "ls", False), ("Bash", "ls", False)])
    steps = ClaudeCodeAdapter().ingest(path, default_mapper())
    baselines = compute_baselines(steps, k=20, min_sample=5)
    assert baselines == []
