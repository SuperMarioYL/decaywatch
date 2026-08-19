# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-08-20

### Added
- `decaywatch baseline <transcript.jsonl>` — ingests a finished Claude Code
  session, pairs `tool_use` ↔ `tool_result` by `tool_use_id`, maps each step to
  a capability class, and computes a per-class Wilson 95% lower-bound baseline
  from the first `--k` known-outcome steps. Emits a Rich table or `baseline.json`.
- `decaywatch watch <transcript.jsonl>` — slides a live window per class and
  fires an early-stop alert when a class's live Wilson-lower drops below its
  baseline Wilson-lower by `--margin` (on a full window, with a real point-rate
  drop). Renders a Rich decay curve + alert panel and exits non-zero on decay.
- `ClaudeCodeAdapter` (verified signal substrate) + `BaseAdapter` contract for
  信创 on-prem adapters.
- Config-driven capability taxonomy (`config/capability_classes.yaml`) with
  `command_regex` refinement (e.g. Bash + `pytest` → `test-run`).
- Pure-Python Wilson score interval (`stats.py`) — no scipy dependency.
- CI workflow, release workflow (wheel + sdist), and vhs demo workflow.
- Bilingual README (Chinese primary, English sibling) with animated hero +
  architecture SVGs, pricing, and roadmap.

[0.1.0]: https://github.com/SuperMarioYL/decaywatch/releases/tag/v0.1.0
