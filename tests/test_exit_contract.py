"""Exit-code contract tests (m6): 0 healthy / 1 decayed / 2 cannot judge.

v0.1.0 exited 1 both when a class decayed and when no class met the minimum
sample, so a CI consumer reading exit codes could not tell a decay verdict
from an unmeasurable transcript (verified at the tag). The contract is now:
0 = judged healthy, 1 = decay verdict fired, 2 = cannot judge.
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from decaywatch.cli import app

runner = CliRunner()

FIXTURE = Path(__file__).parent / "fixtures" / "decayed.jsonl"


def _write_transcript(path: Path, calls: list[tuple[str, str | None, bool]]) -> Path:
    lines: list[str] = []
    for i, (tool, cmd, is_error) in enumerate(calls):
        assistant = {
            "type": "assistant",
            "message": {"content": [
                {"type": "tool_use", "id": f"toolu_{i:03d}", "name": tool,
                 "input": {"command": cmd} if cmd is not None else {}}
            ]},
        }
        user = {
            "type": "user",
            "message": {"content": [
                {"type": "tool_result", "tool_use_id": f"toolu_{i:03d}",
                 "content": "ok", "is_error": is_error}
            ]},
        }
        lines += [json.dumps(assistant), json.dumps(user)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _no_sample_path(tmp_path: Path) -> Path:
    """One call to a tool no taxonomy maps -> no capability class at all."""
    return _write_transcript(
        tmp_path / "nosample.jsonl", [("UnknownTool", None, False)]
    )


def _clean_path(tmp_path: Path) -> Path:
    return _write_transcript(
        tmp_path / "clean.jsonl", [("Bash", "ls -la", False)] * 40
    )


def test_watch_no_sample_exits_2_json(tmp_path):
    result = runner.invoke(app, ["watch", str(_no_sample_path(tmp_path)), "--json"])
    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    assert payload["alert_fired"] is False
    assert payload["alerts"] == []


def test_watch_no_sample_exits_2_plain(tmp_path):
    result = runner.invoke(app, ["watch", str(_no_sample_path(tmp_path))])
    assert result.exit_code == 2
    assert "No capability class met the minimum sample." in result.output
    assert "Traceback" not in result.output


def test_baseline_no_sample_exits_2(tmp_path):
    result = runner.invoke(app, ["baseline", str(_no_sample_path(tmp_path))])
    assert result.exit_code == 2
    assert "No capability class met the minimum sample." in result.output


def test_baseline_no_sample_json_emits_empty_baselines(tmp_path):
    result = runner.invoke(
        app, ["baseline", str(_no_sample_path(tmp_path)), "--json"]
    )
    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    assert payload["baselines"] == []


def test_watch_decayed_still_exits_1():
    result = runner.invoke(app, ["watch", str(FIXTURE), "--json"])
    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    assert payload["alert_fired"] is True


def test_watch_clean_still_exits_0(tmp_path):
    result = runner.invoke(app, ["watch", str(_clean_path(tmp_path)), "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["alert_fired"] is False
