"""Guard command tests (m8): the CI early-stop guardrail hook.

`decaywatch guard` runs the same pipeline as `watch` under the 3-way exit
contract (0 healthy / 1 decayed / 2 cannot judge), prints a verdict line, and
emits GitHub Actions `::error ::DecayWatch: ...` annotations when running
under GITHUB_ACTIONS.
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from decaywatch.cli import app

runner = CliRunner()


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


def _decayed_path(tmp_path: Path) -> Path:
    return _write_transcript(
        tmp_path / "decayed.jsonl",
        [("Bash", "ls -la", False)] * 20 + [("Bash", "ls -la", True)] * 20,
    )


def _clean_path(tmp_path: Path) -> Path:
    return _write_transcript(
        tmp_path / "clean.jsonl", [("Bash", "ls -la", False)] * 40
    )


def _no_sample_path(tmp_path: Path) -> Path:
    return _write_transcript(
        tmp_path / "nosample.jsonl", [("UnknownTool", None, False)]
    )


def test_guard_decayed_exits_1(tmp_path):
    result = runner.invoke(app, ["guard", str(_decayed_path(tmp_path))])
    assert result.exit_code == 1
    assert "guard verdict: DECAYED" in result.output
    assert "exec" in result.output


def test_guard_decaded_json_payload(tmp_path):
    result = runner.invoke(app, ["guard", str(_decayed_path(tmp_path)), "--json"])
    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    assert payload["alert_fired"] is True
    assert payload["alerts"][0]["capability_class"] == "exec"


def test_guard_clean_exits_0(tmp_path):
    result = runner.invoke(app, ["guard", str(_clean_path(tmp_path))])
    assert result.exit_code == 0
    assert "guard verdict: healthy" in result.output


def test_guard_clean_json_exits_0(tmp_path):
    result = runner.invoke(app, ["guard", str(_clean_path(tmp_path)), "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["alert_fired"] is False


def test_guard_no_sample_exits_2_with_reason(tmp_path):
    result = runner.invoke(
        app, ["guard", str(_no_sample_path(tmp_path)), "--json"]
    )
    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    assert payload["reason"]
    assert payload["alert_fired"] is False


def test_guard_missing_file_exits_2(tmp_path):
    result = runner.invoke(app, ["guard", str(tmp_path / "missing.jsonl")])
    assert result.exit_code == 2
    assert "error:" in result.output
    assert "Traceback" not in result.output


def test_guard_github_annotation_when_in_actions(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    result = runner.invoke(app, ["guard", str(_decayed_path(tmp_path))])
    assert result.exit_code == 1
    assert "::error ::DecayWatch: exec decayed" in result.output


def test_guard_no_annotation_outside_actions(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    result = runner.invoke(app, ["guard", str(_decayed_path(tmp_path))])
    assert result.exit_code == 1
    assert "::error" not in result.output


def test_guard_output_writes_verdict_json(tmp_path):
    session = _decayed_path(tmp_path)
    out = tmp_path / "verdict.json"
    result = runner.invoke(
        app, ["guard", str(session), "-o", str(out), "--min-sample", "5"]
    )
    assert result.exit_code == 1, result.output
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["alert_fired"] is True
