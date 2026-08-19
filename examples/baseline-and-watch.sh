#!/usr/bin/env bash
# Three-line happy path: install -> baseline -> watch (exits non-zero on decay).
set -euo pipefail
uv tool install decaywatch
decaywatch baseline "$1"
decaywatch watch "$1"   # exit 1 == a capability class decayed
