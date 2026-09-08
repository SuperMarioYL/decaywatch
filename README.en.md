[简体中文](README.md) | **English**

<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: dark)" srcset="assets/presentation/hero-mobile-dark.svg">
  <source media="(max-width: 640px)" srcset="assets/presentation/hero-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/presentation/hero-dark.svg">
  <img src="assets/presentation/hero-light.svg" width="960" alt="DecayWatch — See how tool outcomes change by capability.">
</picture>

**DecayWatch reads coding-agent JSONL records, compares early success baselines with later windows by capability class, and emits curves, alerts and exit codes for external checks.**

`Python 3.12+` · [MIT](LICENSE) · [GitHub](https://github.com/SuperMarioYL/decaywatch) · [Website](https://decaywatch.lei6393.com)

## Why it helps

A run-level result can hide deterioration in one class of tool outcomes. Grouping by purpose lets you inspect execution, file-reading or test results separately. DecayWatch uses recorded is_error signals without a model judge; an alert does not establish a causal decline in model capability.

<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: dark)" srcset="assets/presentation/process-mobile-dark.svg">
  <source media="(max-width: 640px)" srcset="assets/presentation/process-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/presentation/process-dark.svg">
  <img src="assets/presentation/process-light.svg" width="960" alt="Compare two forty-result traces">
</picture>

## Architecture

ClaudeCodeAdapter pairs tool calls and results by tool_use_id. CapabilityMapper maps tool names and optional command patterns to classes. baseline uses each class’s first k known outcomes; decay computes windows and Wilson lower bounds; report renders Rich or JSON. watch currently reads the file once and computes its curve; it does not continuously tail or directly stop an external agent.

<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: dark)" srcset="assets/presentation/architecture-mobile-dark.svg">
  <source media="(max-width: 640px)" srcset="assets/presentation/architecture-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/presentation/architecture-dark.svg">
  <img src="assets/presentation/architecture-light.svg" width="960" alt="Transcript outcomes to class alerts">
</picture>

## Install

Requires Python 3.12+. Installing dependencies may need network access; parsing and the demo call no model or external service.

```bash
git clone https://github.com/SuperMarioYL/decaywatch.git
cd decaywatch
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

## Quickstart

```bash
python examples/presentation_demo.py
```

The script creates two constructed traces with forty Bash outcomes each. All-successful input makes watch exit zero. The other input fails after twenty successes: watch exits one and first emits an exec warning at zero-based turn 20. The script itself exits zero after checking both expected statuses.

## Usage

```bash
decaywatch baseline tests/fixtures/decayed.jsonl --json
decaywatch watch tests/fixtures/decayed.jsonl --json
decaywatch watch session.jsonl --k 30 --window 30 --margin 0.10
decaywatch baseline session.jsonl --output baseline.json
```

watch returns one for an alert; insufficient samples can also return one, so inspect the JSON/message. Your CI or scheduler can consume the status, but stopping another process belongs to that integration. watch recomputes baselines from its input rather than loading a previous baseline output file.

## Capabilities and integrations

| Stage | Current support |
|---|---|
| Transcript | Claude Code-style tool_use/tool_result JSONL |
| Classification | Tool name and optional Bash command_regex |
| Baseline/curve | Known outcomes and per-class Wilson lower bounds |
| Output | Rich tables, JSON, files and exit status |
| External scheduling | Invoke the CLI and interpret its result |

<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: dark)" srcset="assets/presentation/integrations-mobile-dark.svg">
  <source media="(max-width: 640px)" srcset="assets/presentation/integrations-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/presentation/integrations-dark.svg">
  <img src="assets/presentation/integrations-light.svg" width="960" alt="Local analysis and external checks">
</picture>

## Configuration and limits

| Option | Default |
|---|---|
| --k | First 20 known outcomes per class |
| --window | 20 |
| --min-sample | 5 |
| --margin | 0.05 |
| --config | Custom YAML; built-in classes available when omitted |
| --output / --json | File or JSON stdout |

See the [class map](config/capability_classes.yaml). Command-pattern rules take priority over tool-only rules; unmatched tools contribute no class signal. An alert requires a full window, a Wilson lower bound below the baseline bound minus margin, and a lower point success rate. Only the first alert per class is retained even if the later curve deteriorates further.

## Recorded demo

Real v0.1.0 CLI detection results. The script extracts alerts and exit codes from two watch responses; this fixture does not measure alert accuracy on real long-running sessions.

[Inputs, commands and complete output](docs/demo-results.json)

[Retained terminal recording](assets/demo.gif) · [Recording script](docs/demo.tape). The replayable record above describes this example.

## Roadmap

- [x] Tool/result pairing and capability classes.
- [x] Early baselines, windows, JSON alerts and exit codes.
- [ ] Continuous monitoring and external early-stop integration.
- [ ] More transcript adapters and cross-run aggregation.

Hosted dashboards and paid services are not implemented.

## Development and license

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

The adapter contract lives in src/decaywatch/adapters/base.py.

[MIT](LICENSE) · [Issues](https://github.com/SuperMarioYL/decaywatch/issues)
