"""
Tests verifying polyglot version consistency across Python core, Go SDK, TypeScript SDK, and CLI manifests.
"""

from __future__ import annotations

import json
from pathlib import Path
from typer.testing import CliRunner

import retrylab
from retrylab.cli.main import app

runner = CliRunner()


def test_python_core_version():
    """Verify Python package version is exactly 1.0.0."""
    assert retrylab.__version__ == "1.0.0"


def test_pyproject_version_matches():
    """Verify pyproject.toml matches 1.0.0 and specifies Production/Stable classifier."""
    repo_root = Path(__file__).resolve().parent.parent
    pyproject_text = (repo_root / "pyproject.toml").read_text(encoding="utf-8")

    assert 'version = "1.0.0"' in pyproject_text
    assert "Development Status :: 5 - Production/Stable" in pyproject_text


def test_typescript_sdk_version_matches():
    """Verify TypeScript/Node.js package.json matches 1.0.0."""
    repo_root = Path(__file__).resolve().parent.parent
    pkg_json_path = repo_root / "sdk" / "ts" / "package.json"
    assert pkg_json_path.exists()

    pkg = json.loads(pkg_json_path.read_text(encoding="utf-8"))
    assert pkg["version"] == "1.0.0"


def test_go_sdk_version_matches():
    """Verify Go SDK version.go defines v1.0.0."""
    repo_root = Path(__file__).resolve().parent.parent
    ver_go_path = repo_root / "sdk" / "go" / "retrylab" / "version.go"
    assert ver_go_path.exists()

    ver_text = ver_go_path.read_text(encoding="utf-8")
    assert 'const Version = "v1.0.0"' in ver_text


def test_cli_version_command():
    """Verify 'retrylab version' and 'retrylab system --format json' report v1.0.0."""
    res_ver = runner.invoke(app, ["version"])
    assert res_ver.exit_code == 0
    assert "v1.0.0" in res_ver.stdout

    res_sys = runner.invoke(app, ["system", "--format", "json"])
    assert res_sys.exit_code == 0
    data = json.loads(res_sys.stdout)
    assert data["version"] == "v1.0.0"
    assert "Phase 4" in data["phase"]
