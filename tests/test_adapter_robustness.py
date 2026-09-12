"""Adapter + config robustness tests (m5).

The Anthropic messages API permits plain-string content items alongside block
objects; the adapter must skip them, not crash. A malformed --config file
(broken YAML, invalid command_regex, missing tool/class key, non-mapping
document) must surface as a clean exit-2 error naming the config path — at
v0.1.0 these dumped yaml/re/KeyError tracebacks (verified at the tag).
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from decaywatch.adapters.claude_code import ClaudeCodeAdapter
from decaywatch.classes import default_mapper, load_mapper
from decaywatch.cli import app

runner = CliRunner()

FIXTURE = Path(__file__).parent / "fixtures" / "decayed.jsonl"


def _mixed_content_transcript(path: Path) -> Path:
    """Assistant content mixing a plain string and a tool_use block."""
    assistant = {
        "type": "assistant",
        "message": {"content": [
            "",
            {"type": "tool_use", "id": "toolu_001", "name": "Bash",
             "input": {"command": "ls"}},
        ]},
    }
    user = {
        "type": "user",
        "message": {"content": [
            {"type": "tool_result", "tool_use_id": "toolu_001",
             "content": "ok", "is_error": False}
        ]},
    }
    path.write_text(json.dumps(assistant) + "\n" + json.dumps(user) + "\n",
                    encoding="utf-8")
    return path


def test_adapter_skips_plain_string_content_items(tmp_path):
    path = _mixed_content_transcript(tmp_path / "mixed.jsonl")
    steps = ClaudeCodeAdapter().ingest(path, default_mapper())
    assert len(steps) == 1
    assert steps[0].capability_class == "exec"
    assert steps[0].success is True


def test_cli_ingests_mixed_content_transcript(tmp_path):
    path = _mixed_content_transcript(tmp_path / "mixed.jsonl")
    result = runner.invoke(app, ["baseline", str(path), "--min-sample", "1", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["baselines"][0]["capability_class"] == "exec"


def test_broken_yaml_config_is_clean_error(tmp_path):
    cfg = tmp_path / "broken.yaml"
    cfg.write_text("classes: [broken: yaml\n", encoding="utf-8")
    result = runner.invoke(app, ["watch", str(FIXTURE), "--config", str(cfg)])
    assert result.exit_code == 2
    assert "error:" in result.output
    assert cfg.name in result.output
    assert "Traceback" not in result.output


def test_invalid_regex_config_is_clean_error(tmp_path):
    cfg = tmp_path / "badre.yaml"
    cfg.write_text(
        "classes:\n  - class: x\n    match: {tool: Bash, command_regex: '('}\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["watch", str(FIXTURE), "--config", str(cfg)])
    assert result.exit_code == 2
    assert "error:" in result.output
    assert cfg.name in result.output
    assert "Traceback" not in result.output


def test_missing_class_key_config_is_clean_error(tmp_path):
    cfg = tmp_path / "noclass.yaml"
    cfg.write_text("classes:\n  - match: {tool: Bash}\n", encoding="utf-8")
    result = runner.invoke(app, ["watch", str(FIXTURE), "--config", str(cfg)])
    assert result.exit_code == 2
    assert "error:" in result.output
    assert cfg.name in result.output
    assert "Traceback" not in result.output


def test_non_mapping_config_is_clean_error(tmp_path):
    cfg = tmp_path / "notmap.yaml"
    cfg.write_text("- just\n- a list\n", encoding="utf-8")
    result = runner.invoke(app, ["watch", str(FIXTURE), "--config", str(cfg)])
    assert result.exit_code == 2
    assert "error:" in result.output
    assert cfg.name in result.output
    assert "Traceback" not in result.output


def test_missing_config_file_falls_back_to_default(tmp_path):
    # A --config path that does not exist is not an error: the bundled
    # default taxonomy takes over (v0.1.0 behavior, pinned).
    cfg = tmp_path / "does-not-exist.yaml"
    result = runner.invoke(app, ["watch", str(FIXTURE), "--config", str(cfg), "--json"])
    assert result.exit_code == 1, result.output
    payload = json.loads(result.stdout)
    assert payload["alert_fired"] is True


def test_valid_custom_config_still_classifies(tmp_path):
    cfg = tmp_path / "ok.yaml"
    cfg.write_text(
        "classes:\n"
        "  - class: build\n"
        "    match: {tool: Bash, command_regex: '\\bmake\\b'}\n"
        "  - class: exec\n"
        "    match: {tool: Bash}\n",
        encoding="utf-8",
    )
    mapper = load_mapper(cfg)
    assert mapper.classify("Bash", "make -j4") == "build"
    assert mapper.classify("Bash", "ls") == "exec"
