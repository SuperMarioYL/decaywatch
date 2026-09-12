"""CLI bad-input contract tests (m4): unreadable transcripts, ~ expansion,
unwritable --output, and rejected zero-valued tuning options.

Every case asserts the v0.2 contract: a clean `error:` (or usage) message,
exit code 2, and never a raw traceback. At v0.1.0 each of these dumped a full
rich traceback with exit 1 (verified by runtime repro at the tag).
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from decaywatch.cli import app

runner = CliRunner()


def _write_session(path: Path, n: int = 6) -> Path:
    """A minimal valid transcript: n paired Bash exec calls, all successful."""
    lines: list[str] = []
    for i in range(n):
        assistant = {
            "type": "assistant",
            "message": {"content": [
                {"type": "tool_use", "id": f"toolu_{i:03d}", "name": "Bash",
                 "input": {"command": "ls"}}
            ]},
        }
        user = {
            "type": "user",
            "message": {"content": [
                {"type": "tool_result", "tool_use_id": f"toolu_{i:03d}",
                 "content": "ok", "is_error": False}
            ]},
        }
        lines += [json.dumps(assistant), json.dumps(user)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_missing_transcript_is_clean_error():
    result = runner.invoke(app, ["baseline", "/nonexistent/session.jsonl"])
    assert result.exit_code == 2
    assert "error:" in result.output
    assert "/nonexistent/session.jsonl" in result.output
    assert "Traceback" not in result.output


def test_directory_as_transcript_is_clean_error(tmp_path):
    result = runner.invoke(app, ["baseline", str(tmp_path)])
    assert result.exit_code == 2
    assert "error:" in result.output
    assert "Traceback" not in result.output


def test_non_utf8_transcript_is_clean_error(tmp_path):
    bad = tmp_path / "bad.jsonl"
    bad.write_bytes(b"\xff\xfe\x00 not utf-8")
    result = runner.invoke(app, ["baseline", str(bad)])
    assert result.exit_code == 2
    assert "error:" in result.output
    assert "Traceback" not in result.output


def test_output_into_missing_directory_is_clean_error(tmp_path):
    session = _write_session(tmp_path / "s.jsonl")
    out = tmp_path / "nodir" / "baseline.json"
    result = runner.invoke(app, ["baseline", str(session), "-o", str(out)])
    assert result.exit_code == 2
    assert "cannot write" in result.output
    assert "Traceback" not in result.output
    assert not out.exists()


def test_quoted_tilde_transcript_is_expanded(tmp_path, monkeypatch):
    # A quoted ~ never reaches the shell; the CLI must expand it itself.
    monkeypatch.setenv("HOME", str(tmp_path))
    _write_session(tmp_path / "sess.jsonl")
    result = runner.invoke(app, ["baseline", "~/sess.jsonl"])
    assert result.exit_code == 0, result.output


def test_tilde_output_path_is_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    session = _write_session(tmp_path / "sess.jsonl")
    result = runner.invoke(app, ["baseline", str(session), "-o", "~/baseline.json"])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "baseline.json").is_file()


def test_zero_window_is_rejected_as_usage_error(tmp_path):
    # v0.1.0 crashed with an IndexError (decay.py window[-1] on an empty
    # window) when --window 0 met --min-sample 0; the flag is now rejected.
    session = _write_session(tmp_path / "s.jsonl")
    result = runner.invoke(app, ["watch", str(session), "--window", "0"])
    assert result.exit_code == 2
    assert "Traceback" not in result.output


def test_zero_min_sample_is_rejected_as_usage_error(tmp_path):
    session = _write_session(tmp_path / "s.jsonl")
    result = runner.invoke(app, ["watch", str(session), "--min-sample", "0"])
    assert result.exit_code == 2
    assert "Traceback" not in result.output
