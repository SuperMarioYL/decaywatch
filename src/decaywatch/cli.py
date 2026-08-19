"""DecayWatch CLI — baseline per-capability success, then watch for decay.

    decaywatch baseline <transcript.jsonl>   # -> baseline table / baseline.json
    decaywatch watch   <transcript.jsonl>   # -> Rich decay curve + early-stop alert

Both commands are fully offline. The success signal is the transcript's own
``tool_result.is_error`` field; no model call, no server, no data leaves the
box (数据不出境).
"""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from .adapters.claude_code import ClaudeCodeAdapter
from .baseline import compute_baselines
from .classes import load_mapper
from .decay import compute_decay
from .report import baselines_to_json, decay_to_json, render_baselines, render_decay

app = typer.Typer(
    name="decaywatch",
    help="能力衰变哨兵 — baseline per-capability success and early-stop on decay.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


def _ingest(path: Path, config: Path | None) -> list:
    mapper = load_mapper(config)
    adapter = ClaudeCodeAdapter()
    return adapter.ingest(path, mapper)


@app.command()
def baseline(
    path: Path = typer.Argument(..., help="Claude Code session .jsonl transcript."),
    k: int = typer.Option(20, "--k", help="Known-outcome steps forming the early window."),
    min_sample: int = typer.Option(5, "--min-sample", help="Minimum sample to trust a baseline."),
    config: Path | None = typer.Option(None, "--config", help="capability_classes.yaml path."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Write baseline.json here."),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON to stdout instead of a table."),
) -> None:
    """Baseline per-capability success rate from the early window."""
    steps = _ingest(path, config)
    baselines = compute_baselines(steps, k=k, min_sample=min_sample)
    if not baselines:
        console.print("[yellow]No capability class met the minimum sample.[/yellow]")
        raise typer.Exit(code=1)
    if json_out or output is not None:
        payload = baselines_to_json(baselines)
        if output is not None:
            Path(output).write_text(payload + "\n", encoding="utf-8")
            console.print(f"[green]wrote[/green] {output}")
        else:
            console.print_json(payload)
    else:
        render_baselines(baselines, console)


@app.command()
def watch(
    path: Path = typer.Argument(..., help="Claude Code session .jsonl transcript."),
    k: int = typer.Option(20, "--k", help="Early-window known-outcome steps for the baseline."),
    window: int = typer.Option(20, "--window", help="Live sliding-window size."),
    min_sample: int = typer.Option(5, "--min-sample", help="Min sample for baseline and live window."),
    margin: float = typer.Option(0.05, "--margin", help="Drop below baseline Wilson-low to fire."),
    config: Path | None = typer.Option(None, "--config", help="capability_classes.yaml path."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Write decay verdict JSON here."),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON to stdout (CI-friendly)."),
) -> None:
    """Watch for per-capability decay; exit non-zero if a class decayed."""
    steps = _ingest(path, config)
    baselines = compute_baselines(steps, k=k, min_sample=min_sample)
    if not baselines:
        msg = "No capability class met the minimum sample."
        if json_out:
            console.print_json(decay_to_json([], []))
        else:
            console.print(f"[yellow]{msg}[/yellow]")
        raise typer.Exit(code=1)
    curves, alerts = compute_decay(
        steps, baselines, window_size=window, min_sample=min_sample, margin=margin
    )
    if json_out or output is not None:
        payload = decay_to_json(curves, alerts)
        if output is not None:
            Path(output).write_text(payload + "\n", encoding="utf-8")
            console.print(f"[green]wrote[/green] {output}")
        else:
            console.print_json(payload)
    else:
        render_baselines(baselines, console)
        render_decay(curves, alerts, console)
    if alerts:
        raise typer.Exit(code=1)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
