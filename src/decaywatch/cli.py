"""DecayWatch CLI — baseline per-capability success, then watch for decay.

    decaywatch baseline <transcript.jsonl>   # -> baseline table / baseline.json
    decaywatch watch   <transcript.jsonl>   # -> Rich decay curve + early-stop alert
    decaywatch guard   <transcript.jsonl>   # -> CI guardrail (exit 0/1/2 verdict)

All commands are fully offline. The success signal is the transcript's own
``tool_result.is_error`` field; no model call, no server, no data leaves the
box (数据不出境).

Exit contract (the single source of truth; CI guardrails read it directly):

    0  judged healthy — no capability class decayed past its baseline
    1  decay verdict fired — at least one class decayed (early-stop)
    2  cannot judge — no class met the minimum sample, or bad input/config
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import NoReturn

import typer
from rich.console import Console

from . import __version__
from .adapters.claude_code import ClaudeCodeAdapter
from .baseline import compute_baselines
from .classes import load_mapper
from .decay import compute_decay
from .models import DecayAlert
from .report import baselines_to_json, decay_to_json, render_baselines, render_decay

app = typer.Typer(
    name="decaywatch",
    help="能力衰变哨兵 — baseline per-capability success and early-stop on decay.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()

# 0 = judged healthy, 1 = decay fired, 2 = cannot judge (no signal / bad input).
EXIT_OK = 0
EXIT_DECAYED = 1
EXIT_CANNOT_JUDGE = 2

NO_SAMPLE_MSG = "No capability class met the minimum sample."


def _fail(message: str) -> NoReturn:
    """Print a clean red error and exit 2 — a local CLI never shows a traceback."""
    console.print(f"[bold red]error:[/bold red] {message}")
    raise typer.Exit(code=EXIT_CANNOT_JUDGE)


def _expand(path: Path | None) -> Path | None:
    """Expand ``~`` in a user-supplied path (a quoted tilde never reaches the shell)."""
    if path is None:
        return None
    return Path(os.path.expanduser(str(path)))


def _ingest(path: Path, config: Path | None) -> list:
    expanded = _expand(path)
    try:
        mapper = load_mapper(_expand(config))
    except (ValueError, OSError) as exc:
        # load_mapper's errors already carry the offending config path.
        _fail(f"cannot load config: {exc}")
    adapter = ClaudeCodeAdapter()
    try:
        return adapter.ingest(expanded, mapper)
    except (OSError, UnicodeDecodeError) as exc:
        _fail(f"cannot read transcript {expanded}: {exc}")


def _write_output(output: Path, payload: str) -> None:
    try:
        output.write_text(payload + "\n", encoding="utf-8")
    except OSError as exc:
        _fail(f"cannot write {output}: {exc}")
    console.print(f"[green]wrote[/green] {output}")


def _ga_annotation(alert: DecayAlert) -> str:
    """GitHub Actions workflow-command form of an alert (renders inline in CI)."""
    return (
        f"::error ::DecayWatch: {alert.capability_class} decayed "
        f"{alert.baseline_rate * 100:.0f}% -> {alert.live_rate * 100:.0f}% "
        f"at turn {alert.fired_at_turn} ({alert.severity})"
    )


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"decaywatch {__version__}")
        raise typer.Exit()


@app.callback()
def _app_callback(
    version: bool = typer.Option(
        False,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Show the version and exit.",
    ),
) -> None:
    """能力衰变哨兵 — baseline per-capability success and early-stop on decay."""


@app.command()
def baseline(
    path: Path = typer.Argument(..., help="Claude Code session .jsonl transcript."),
    k: int = typer.Option(20, "--k", min=1, help="Known-outcome steps forming the early window."),
    min_sample: int = typer.Option(5, "--min-sample", min=1, help="Minimum sample to trust a baseline."),
    config: Path | None = typer.Option(None, "--config", help="capability_classes.yaml path."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Write baseline.json here."),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON to stdout instead of a table."),
) -> None:
    """Baseline per-capability success rate from the early window."""
    steps = _ingest(path, config)
    baselines = compute_baselines(steps, k=k, min_sample=min_sample)
    if not baselines:
        if json_out:
            console.print_json(baselines_to_json(baselines))
        else:
            console.print(f"[yellow]{NO_SAMPLE_MSG}[/yellow]")
        raise typer.Exit(code=EXIT_CANNOT_JUDGE)
    if json_out or output is not None:
        payload = baselines_to_json(baselines)
        if output is not None:
            _write_output(_expand(output), payload)
        else:
            console.print_json(payload)
    else:
        render_baselines(baselines, console)


@app.command()
def watch(
    path: Path = typer.Argument(..., help="Claude Code session .jsonl transcript."),
    k: int = typer.Option(20, "--k", min=1, help="Early-window known-outcome steps for the baseline."),
    window: int = typer.Option(20, "--window", min=1, help="Live sliding-window size."),
    min_sample: int = typer.Option(5, "--min-sample", min=1, help="Min sample for baseline and live window."),
    margin: float = typer.Option(0.05, "--margin", help="Drop below baseline Wilson-low to fire."),
    config: Path | None = typer.Option(None, "--config", help="capability_classes.yaml path."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Write decay verdict JSON here."),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON to stdout (CI-friendly)."),
) -> None:
    """Watch for per-capability decay; exit non-zero if a class decayed."""
    steps = _ingest(path, config)
    baselines = compute_baselines(steps, k=k, min_sample=min_sample)
    if not baselines:
        if json_out:
            console.print_json(decay_to_json([], []))
        else:
            console.print(f"[yellow]{NO_SAMPLE_MSG}[/yellow]")
        raise typer.Exit(code=EXIT_CANNOT_JUDGE)
    curves, alerts = compute_decay(
        steps, baselines, window_size=window, min_sample=min_sample, margin=margin
    )
    if json_out or output is not None:
        payload = decay_to_json(curves, alerts)
        if output is not None:
            _write_output(_expand(output), payload)
        else:
            console.print_json(payload)
    else:
        render_baselines(baselines, console)
        render_decay(curves, alerts, console)
    if alerts:
        raise typer.Exit(code=EXIT_DECAYED)


@app.command()
def guard(
    path: Path = typer.Argument(..., help="Claude Code session .jsonl transcript."),
    k: int = typer.Option(20, "--k", min=1, help="Early-window known-outcome steps for the baseline."),
    window: int = typer.Option(20, "--window", min=1, help="Live sliding-window size."),
    min_sample: int = typer.Option(5, "--min-sample", min=1, help="Min sample for baseline and live window."),
    margin: float = typer.Option(0.05, "--margin", help="Drop below baseline Wilson-low to fire."),
    config: Path | None = typer.Option(None, "--config", help="capability_classes.yaml path."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Write the guard verdict JSON here."),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON to stdout (CI-friendly)."),
) -> None:
    """CI early-stop guardrail: 0 healthy, 1 decayed, 2 cannot judge."""
    steps = _ingest(path, config)
    baselines = compute_baselines(steps, k=k, min_sample=min_sample)
    if not baselines:
        reason = "no capability class met the minimum sample"
        if json_out:
            console.print_json(decay_to_json([], [], reason=reason))
        else:
            console.print(f"[yellow]{reason}[/yellow]")
        raise typer.Exit(code=EXIT_CANNOT_JUDGE)
    curves, alerts = compute_decay(
        steps, baselines, window_size=window, min_sample=min_sample, margin=margin
    )
    if json_out or output is not None:
        payload = decay_to_json(curves, alerts)
        if output is not None:
            _write_output(_expand(output), payload)
        else:
            console.print_json(payload)
    else:
        render_baselines(baselines, console)
        render_decay(curves, alerts, console)
        if alerts:
            if os.environ.get("GITHUB_ACTIONS") == "true":
                for alert in alerts:
                    console.print(_ga_annotation(alert))
            classes = ", ".join(a.capability_class for a in alerts)
            console.print(
                f"[bold red]guard verdict: DECAYED[/bold red] ({classes}) — exit 1"
            )
        else:
            console.print(
                "[green]guard verdict: healthy — all classes at or above baseline — exit 0[/green]"
            )
    if alerts:
        raise typer.Exit(code=EXIT_DECAYED)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
