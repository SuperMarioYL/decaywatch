# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-09-12

### Fixed
- CLI crash-on-bad-input: a missing file, a directory, a quoted `~` path, a
  non-UTF-8 transcript, or an `--output` into a missing directory no longer
  dumps a raw traceback — every user path is `~`-expanded and failures print a
  clean red `error:` line and exit 2. `--k` / `--window` / `--min-sample` now
  reject 0 with a usage error (previously `--window 0 --min-sample 0` crashed
  with an `IndexError`).
- A plain-string item inside `message.content` (schema-legal in the Anthropic
  messages API) no longer kills the whole ingest with an `AttributeError` —
  non-dict content items are skipped.
- A malformed `--config` (broken YAML, invalid `command_regex`, missing
  `tool`/`class` key, non-mapping file) now fails with a clean config-path
  error and exit 2 instead of yaml/re/KeyError tracebacks.
- `examples/baseline-and-watch.sh` no longer installs from PyPI (the package
  is not registered there yet); it uses the verified
  `uv tool install git+https://github.com/SuperMarioYL/decaywatch` form.

### Changed
- **Exit-code contract** (breaking only for the no-signal path): `0` = judged
  healthy, `1` = a decay verdict fired, `2` = cannot judge (no class met the
  minimum sample, or bad input/config). Previously the no-sample path also
  exited 1, indistinguishable from decay for a CI consumer. `baseline --json`
  now emits `{"baselines": []}` on that path before exiting 2.

### Added
- `decaywatch guard <transcript.jsonl>` — the CI early-stop guardrail hook:
  the same baseline+decay pipeline as `watch` with the 3-way exit contract, a
  final verdict line, and GitHub Actions `::error ::DecayWatch: ...`
  annotations when running under `GITHUB_ACTIONS` (plain output mode). The
  hosted multi-run dashboard remains DecayWatch Pro.
- `decaywatch --version`.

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

[0.2.0]: https://github.com/SuperMarioYL/decaywatch/releases/tag/v0.2.0
[0.1.0]: https://github.com/SuperMarioYL/decaywatch/releases/tag/v0.1.0
