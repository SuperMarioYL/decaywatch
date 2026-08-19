<div align="right"><sub><b>English</b> | [简体中文](./README.md)</sub></div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/hero-light.svg">
  <img src="./assets/hero-light.svg" width="880" alt="DecayWatch — per-capability decay sentinel">
</picture>

<p align="center"><sub>A capability-decay sentinel for long-running agent operators: it baselines per-capability success rates from early turns using machine-checkable signals and fires an early-stop alert when a class decays as context fills — fully offline, no model calls, no data leaves your box.</sub></p>

<p align="center"><b>One capability silently broke at turn 200 and failed for 150 turns while the agent never stopped and never said a word — DecayWatch raises the alarm within minutes of it crossing the baseline.</b></p>

<p align="center">
  <a href="./LICENSE"><img alt="license" src="https://img.shields.io/github/license/SuperMarioYL/decaywatch?color=blue"></a>
  <a href="https://github.com/SuperMarioYL/decaywatch/releases"><img alt="release" src="https://img.shields.io/github/v/release/SuperMarioYL/decaywatch?color=blue&label=release"></a>
  <a href="https://github.com/SuperMarioYL/decaywatch/actions/workflows/ci.yml"><img alt="ci" src="https://img.shields.io/github/actions/workflow/status/SuperMarioYL/decaywatch/ci.yml?branch=main&label=ci"></a>
  <img alt="python" src="https://img.shields.io/badge/python-3.12+-blue">
  <img alt="signal" src="https://img.shields.io/badge/signal-is__error-8A2BE2">
  <img alt="stat" src="https://img.shields.io/badge/stat-Wilson%20interval-5E5CE6">
</p>

<h2><img src="https://api.iconify.design/tabler:topology-star-3.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Architecture</h2>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/atlas-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/atlas-light.svg">
  <img src="./assets/atlas-light.svg" width="880" alt="Architecture: Transcript → Ingest → Baseline+Decay → Report">
</picture>

A single process, a single binary. No server, no microservices, no background daemon. The success signal is the transcript's own `tool_result.is_error` field, so the whole pipeline is deterministic, reproducible, and keeps data on your box. The Claude Code adapter ships out of the box; 信创 on-prem adapters plug into the same `adapters/base.py` contract on demand.

## Contents

- [Why this exists](#why-this-exists)
- [Quickstart](#quickstart)
- [Usage](#usage)
- [Demo](#demo)
- [Configuration](#configuration)
- [Pricing](#pricing)
- [Roadmap](#roadmap)
- [License](#license)

## Why this exists

Every operator of long agent runs has lived this scene: kick off a multi-hour autonomous coding job at 9pm, sleep, and wake up to find a single tool class (file edits, or bash execution) has been failing for 150 turns — the agent never stopped and never told anyone. The cause isn't the model getting dumber; it's that "a capability decays as context fills" is something nothing currently measures. DecayWatch turns that blind spot into a decay curve and an early-stop alert: it fires within minutes of the class crossing its baseline, instead of after wasting the next hour.

It deliberately uses only machine-checkable signals (`tool_result.is_error`, test exit codes) and never asks an LLM to "infer capability" — that is precisely the oracle-absence anti-pattern the verdict set out to dodge. Success is a transcript field, not a model guess.

<h2><img src="https://api.iconify.design/tabler:rocket.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Quickstart</h2>

Three commands from a cold clone to a first visible result (<30s, no server, no GPU, no model call):

```bash
uv tool install decaywatch                              # 1. install (if you have uv, <60s)
decaywatch baseline ~/.claude/projects/<slug>/s.jsonl   # 2. baseline: per-class early success rate (Wilson)
decaywatch watch   ~/.claude/projects/<slug>/s.jsonl    # 3. watch: decay curve + early-stop alert, non-zero exit = decay
```

<details><summary>Sample output (exec class decays)</summary>

```
  Per-capability baseline (early window, Wilson 95% lower bound)
┏━━━━━━━━━━━━━━━━━━┳━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━┓
┃ Capability class ┃  n ┃ Success rate ┃ Wilson low ┃
┡━━━━━━━━━━━━━━━━━━╇━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━━━┩
│ exec             │ 20 │          100% │        84% │
│ file-read        │ 20 │          100% │        84% │
└──────────────────┴────┴──────────────┴──────────────┘
           Live decay — per capability class vs. baseline
┏━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━┓
┃ Capability class ┃ Baseline ┃ Live ┃ Curve         ┃ Status  ┃
┡━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━┩
│ exec             │     100% │  10% │ ████████▇▇▆▅▄▃▂ │ DECAYED │
│ file-read        │     100% │ 100% │ ██████████████ │   ok    │
└──────────────────┴──────────┴──────┴───────────────┴─────────┘
╭────────────────── DecayWatch alert ──────────────────────────╮
│  Early-stop: exec decayed 100% → 95%  (drop 5 pts, warning) │
╰──────────────────────────────────────────────────────────────╯
```
</details>

No real transcript handy? The repo ships `tests/fixtures/decayed.jsonl` — try it directly:

```bash
decaywatch watch tests/fixtures/decayed.jsonl
```

<h2><img src="https://api.iconify.design/tabler:terminal-2.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Usage</h2>

The five most common workflows. Every command runs offline; no data leaves your machine.

```bash
# 1. baseline and write baseline.json (the m1 deliverable; also the falsification probe)
decaywatch baseline session.jsonl -o baseline.json

# 2. CI-friendly: JSON verdict, exit 1 on any class decaying (a guardrail hook just reads exit code)
decaywatch watch session.jsonl --json

# 3. tune sensitivity: bigger early window / bigger live window / looser margin
decaywatch watch session.jsonl --k 30 --window 30 --margin 0.10

# 4. use a custom capability taxonomy
decaywatch watch session.jsonl --config config/capability_classes.yaml

# 5. just the baseline (no noise for CI)
decaywatch baseline session.jsonl --json
```

| Flag | Type | Default | Meaning |
|---|---|---|---|
| `--k` | int | 20 | Known-outcome steps forming the early baseline window |
| `--window` | int | 20 | Live sliding-window size (watch) |
| `--min-sample` | int | 5 | Minimum sample to trust a baseline / fire an alert |
| `--margin` | float | 0.05 | How far the live Wilson-low must drop below the baseline Wilson-low |
| `--config` | path | `config/capability_classes.yaml` | Capability taxonomy path |
| `--output` | path | - | Write JSON to a file |
| `--json` | flag | false | Emit JSON to stdout (CI-friendly) |

<h2><img src="https://api.iconify.design/tabler:photo.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Demo</h2>

![demo](assets/demo.gif)

Running `decaywatch watch` on a realistically structured Claude Code transcript: the `exec` (Bash) class decays from a 100% baseline down to 10%, the curve goes red, the early-stop alert fires, exit 1 — while the `file-read` class stays healthy throughout. Fully offline, no model call, no server.

The recording script is [`docs/demo.tape`](./docs/demo.tape) (vhs); the raw Asciinema cast is [`assets/demo.cast`](./assets/demo.cast).

<h2><img src="https://api.iconify.design/tabler:adjustments.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Configuration</h2>

The capability taxonomy lives in [`config/capability_classes.yaml`](./config/capability_classes.yaml). It maps `tool_use.name` to a capability class, with an optional `command_regex` refinement for Bash (so running `pytest` → `test-run` rather than `exec`). Rules with a `command_regex` are more specific and match first. Unmapped tools are ignored (they carry no baseline signal).

```yaml
classes:
  - class: test-run
    match: { tool: Bash, command_regex: '\b(pytest|unittest|cargo test|...)\b' }
  - class: exec
    match: { tool: Bash }
  - class: file-mutation
    match: { tool: Write }
  # ... see config/capability_classes.yaml
```

Works out of the box: with no `--config` and no file in the current directory, the CLI falls back to a built-in default taxonomy (mirroring the repo-root yaml). Detection parameters are in the table above.

<h2><img src="https://api.iconify.design/tabler:currency-dollar.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Pricing</h2>

| Tier | Price | Includes |
|---|---|---|
| **OSS CLI** | Free | Offline, single-machine, data stays local; baseline + decay alert + Rich/JSON output |
| **DecayWatch Pro** | ~$15/seat/mo | CI early-stop guardrail (fail the build when a class decays) + hosted multi-run decay dashboard + per-seat alerts |

The OSS CLI is the same detection Pro wraps — free and offline; Pro wires it into CI and aggregates across a team. The **data-stays-local** split: heavy transcript parsing stays on your box; only the aggregate decay curve + alert state leave (anonymized decay metrics only), which is 信创-compatible. Smallest paying-conversion path: the free CLI catches a decay on the team's own real run (proof) → a 14-day Pro trial wires detection into CI → a scheduled run fails fast instead of burning an hour → conversion.

<h2><img src="https://api.iconify.design/tabler:map-2.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> Roadmap</h2>

- [x] **m1 baseline ingest** — adapter pairs by `tool_use_id`, maps capability classes, Wilson baseline, `baseline.json` (doubles as the falsification probe: proves a real class's `is_error` rate rises on a real long transcript)
- [x] **m2 decay alert** — sliding window + Wilson-interval detection, decay curve (JSON) + Rich TUI + early-stop alert + non-zero exit
- [ ] **m3 guardrail + Pro** — CI early-stop guardrail hook + hosted multi-run decay dashboard (~$15/seat/mo)
- [ ] cross-harness federation: 信创 on-prem Qwen adapter (via the `adapters/base.py` contract)
- [ ] v0.2: only if m1 proves `is_error` too coarse, evaluate content heuristics (**never** LLM-inferred capability)

> Falsification triggers (either fires → abandon): ① if m1 cannot show a real class whose `is_error` rate rises on a real long transcript → no measurement, stop before m2; ② after launch with 3 activities, if <50 stars and no organic issue reporting hours lost to silent mid-run decay → the pain was KOL hype, stop.

<h2><img src="https://api.iconify.design/tabler:license.svg?color=%230071E3&width=24" height="22" align="absmiddle" alt=""> License</h2>

MIT — see [`LICENSE`](./LICENSE). File an issue or PR on [Issues](https://github.com/SuperMarioYL/decaywatch/issues).

## Share this

```
DecayWatch — a capability-decay sentinel for long agent runs. It baselines per-class success from is_error on early turns and early-stops on Wilson-interval decay. Offline, no model, no data leaves your box. https://github.com/SuperMarioYL/decaywatch
```

<p align="center"><sub><a href="./LICENSE">MIT</a> © 2026 SuperMarioYL</sub></p>
