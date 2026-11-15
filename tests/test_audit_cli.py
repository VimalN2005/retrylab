"""
Tests for 'retrylab audit' and 'retrylab scan' CLI command.
"""

from __future__ import annotations

import json
from pathlib import Path
from typer.testing import CliRunner

from retrylab.cli.main import app

runner = CliRunner()


def test_audit_cli_scenario_clean(tmp_path: Path):
    """Verify auditing a clean compliant scenario passes with exit code 0."""
    scenario_file = tmp_path / "clean_scenario.yaml"
    scenario_file.write_text(
        """
target: https://api.stripe.com/v1/charges
max_retries: 3
retry_methods: ["GET", "POST"]
idempotency_key: true
backoff_strategy: exponential
jitter: true
circuit_breaker:
  failure_threshold: 5
timeout: 5.0
""",
        encoding="utf-8",
    )

    result = runner.invoke(app, ["audit", "--scenario", str(scenario_file)])
    assert result.exit_code == 0
    assert "Resilience & Security Audit" in result.stdout
    assert "Resilience Audit Passed" in result.stdout


def test_audit_cli_scenario_vulnerable(tmp_path: Path):
    """Verify auditing a scenario with unbounded retries and plain HTTP fails with exit code 1."""
    scenario_file = tmp_path / "unsafe_scenario.yaml"
    scenario_file.write_text(
        """
target: http://api.unencrypted.com/v1/data
max_retries: 15
backoff_strategy: fixed
jitter: false
""",
        encoding="utf-8",
    )

    result = runner.invoke(app, ["audit", "--scenario", str(scenario_file)])
    assert result.exit_code == 1
    assert "VULNERABILITIES DETECTED" in result.stdout
    assert "RL-SEC-001" in result.stdout
    assert "Audit failed" in result.stdout


def test_audit_cli_format_json(tmp_path: Path):
    """Verify 'retrylab audit --format json' outputs machine-parseable JSON report."""
    clean_file = tmp_path / "clean.yaml"
    clean_file.write_text("target: https://api.example.com\nmax_retries: 3\njitter: true\n", encoding="utf-8")

    result = runner.invoke(app, ["audit", "--scenario", str(clean_file), "--format", "json"])
    assert result.exit_code == 0

    data = json.loads(result.stdout)
    assert "security_score" in data
    assert "findings" in data
    assert data["passed"] is True


def test_audit_cli_format_sarif(tmp_path: Path):
    """Verify 'retrylab audit --format sarif' produces valid OASIS SARIF 2.1.0 payload."""
    clean_file = tmp_path / "clean.yaml"
    clean_file.write_text("target: https://api.example.com\nmax_retries: 3\njitter: true\n", encoding="utf-8")

    result = runner.invoke(app, ["audit", "--scenario", str(clean_file), "--format", "sarif"])
    assert result.exit_code == 0

    data = json.loads(result.stdout)
    assert data["version"] == "2.1.0"
    assert "runs" in data
    assert len(data["runs"]) == 1
    assert data["runs"][0]["tool"]["driver"]["name"] == "RetryLab Resilience & Security Scanner"


def test_audit_cli_out_file_export(tmp_path: Path):
    """Verify '--out <path>' exports JSON report to file."""
    clean_file = tmp_path / "clean.yaml"
    clean_file.write_text("target: https://api.example.com\nmax_retries: 3\njitter: true\n", encoding="utf-8")
    out_file = tmp_path / "audit_report.json"

    result = runner.invoke(app, ["audit", "--scenario", str(clean_file), "--format", "json", "--out", str(out_file)])
    assert result.exit_code == 0
    assert out_file.exists()

    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["passed"] is True


def test_audit_cli_url_insecure():
    """Verify '--url http://...' flags plaintext transport and exits code 1."""
    result = runner.invoke(app, ["audit", "--url", "http://api.plaintext.com/v1"])
    assert result.exit_code == 1
    assert "RL-SEC-001" in result.stdout
    assert "Audit failed" in result.stdout


def test_audit_cli_url_secure():
    """Verify '--url https://...' passes transport check."""
    result = runner.invoke(app, ["audit", "--url", "https://api.secure-endpoint.com/v1"])
    assert result.exit_code == 0
    assert "Resilience Audit Passed" in result.stdout


def test_audit_cli_scan_alias(tmp_path: Path):
    """Verify 'retrylab scan' functions as alias for 'retrylab audit'."""
    clean_file = tmp_path / "clean.yaml"
    clean_file.write_text("target: https://api.example.com\nmax_retries: 3\njitter: true\n", encoding="utf-8")

    result = runner.invoke(app, ["scan", "--scenario", str(clean_file)])
    assert result.exit_code == 0
    assert "Resilience Audit Passed" in result.stdout


def test_audit_cli_invalid_fail_on():
    """Verify invalid '--fail-on' severity raises error."""
    result = runner.invoke(app, ["audit", "--fail-on", "SUPER_CRITICAL"])
    assert result.exit_code == 1
    assert "Invalid severity threshold" in result.stdout
