#!/usr/bin/env bash
# Three-line happy path: install -> baseline -> watch (exits non-zero on decay).
# PyPI is not registered yet, so install from git (verified working; flip to
# `uv tool install decaywatch` once trusted publishing is enabled).
set -euo pipefail
uv tool install git+https://github.com/SuperMarioYL/decaywatch
decaywatch baseline "$1"
decaywatch watch "$1"   # exit 1 == a capability class decayed
