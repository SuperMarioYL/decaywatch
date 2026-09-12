"""Version lockstep tests (m9): every live version surface reads the same
version, the CHANGELOG carries both release sections, and no shipped doc
points at an install path that does not work (decaywatch is not on PyPI).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
from typer.testing import CliRunner

import decaywatch
from decaywatch.cli import app

runner = CliRunner()

REPO_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_VERSION = "0.2.0"

# Docs whose install instructions must stay working (m7). The bare PyPI form
# fails on a clean machine (404) and must not reappear anywhere.
DOC_FILES = [
    REPO_ROOT / "README.md",
    REPO_ROOT / "README.en.md",
    REPO_ROOT / "examples" / "baseline-and-watch.sh",
]
BARE_PYPI_INSTALL = "uv tool install decaywatch"


def test_version_file_matches():
    assert (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip() == EXPECTED_VERSION


def test_pyproject_version_matches():
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["version"] == EXPECTED_VERSION


def test_dunder_version_matches():
    assert decaywatch.__version__ == EXPECTED_VERSION


def test_version_flag_matches():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert f"decaywatch {EXPECTED_VERSION}" in result.output


def test_site_json_meta_version_matches():
    site = REPO_ROOT / "web" / "site.json"
    if not site.is_file():
        pytest.skip("web/site.json not present in this checkout (site lives on main)")
    meta = json.loads(site.read_text(encoding="utf-8"))["meta"]
    assert meta["implementation_version"] == EXPECTED_VERSION


def test_changelog_has_both_release_sections():
    text = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [0.1.0]" in text
    assert f"## [{EXPECTED_VERSION}]" in text


def test_readmes_document_a_working_install():
    for name in ("README.md", "README.en.md"):
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        assert "pip install -e ." in text, f"{name} lost its working install path"


def test_no_doc_shows_the_404ing_pypi_install():
    for path in DOC_FILES:
        text = path.read_text(encoding="utf-8")
        assert BARE_PYPI_INSTALL not in text, (
            f"{path.name} documents `uv tool install decaywatch`, which 404s "
            "on PyPI (trusted publishing not yet registered)"
        )


def test_installed_binary_version_matches():
    binary = shutil.which("decaywatch")
    if binary is None:
        pytest.skip("decaywatch console script not on PATH")
    out = subprocess.run(
        [binary, "--version"], capture_output=True, text=True, check=True
    )
    assert EXPECTED_VERSION in out.stdout
