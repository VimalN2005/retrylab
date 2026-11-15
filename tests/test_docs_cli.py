"""
Tests for 'retrylab docs' CLI command.
"""

from __future__ import annotations

from pathlib import Path
from typer.testing import CliRunner

from retrylab.cli.main import app

runner = CliRunner()


def test_docs_cli_build_command(tmp_path: Path):
    """Verify 'retrylab docs build' compiles documentation portal into target directory."""
    site_dir = tmp_path / "custom_site"
    result = runner.invoke(app, ["docs", "build", "--output-dir", str(site_dir)])

    assert result.exit_code == 0
    assert "Documentation Portal Compiled" in result.stdout
    assert "Successfully compiled" in result.stdout

    assert (site_dir / "index.html").exists()
    assert (site_dir / "quickstart.html").exists()
    assert (site_dir / "assets" / "style.css").exists()
    assert (site_dir / "manifest.json").exists()


def test_docs_cli_export_embed():
    """Verify 'retrylab docs export' outputs embed snippet HTML."""
    result = runner.invoke(app, ["docs", "export", "--embed", "Stripe Resiliency"])

    assert result.exit_code == 0
    assert "retrylab-embed" in result.stdout
    assert "Stripe Resiliency" in result.stdout
    assert "<!-- Embed snippet ready" in result.stdout


def test_docs_cli_unknown_action_fails():
    """Verify unknown action raises error with exit code 1."""
    result = runner.invoke(app, ["docs", "deploy-to-cloud"])

    assert result.exit_code == 1
    assert "Unknown action 'deploy-to-cloud'" in result.stdout
