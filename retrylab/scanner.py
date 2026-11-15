"""
RetryLab Automated Resilience & Security Hardening Scanner (retrylab.scanner).

Audits client retry configurations, scenario YAML definitions, codebases,
and HTTP traffic for zero-day resilience flaws, unbounded retry storm CVEs,
non-idempotent mutation hazards, credential leakage, and TLS misconfigurations.
Supports OASIS SARIF v2.1.0 output for GitHub Security tab integration.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

try:
    from rich.box import ROUNDED
    from rich.table import Table
    from rich.text import Text
except ImportError:  # pragma: no cover
    Table = Any  # type: ignore
    ROUNDED = None  # type: ignore
    Text = Any  # type: ignore


class FindingSeverity(str, Enum):
    """Severity classification for resilience and security audit findings."""
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"

    @property
    def penalty_weight(self) -> float:
        weights = {
            FindingSeverity.CRITICAL: 30.0,
            FindingSeverity.HIGH: 15.0,
            FindingSeverity.MEDIUM: 7.0,
            FindingSeverity.LOW: 2.5,
            FindingSeverity.INFO: 0.0,
        }
        return weights.get(self, 0.0)

    @property
    def color(self) -> str:
        colors = {
            FindingSeverity.CRITICAL: "bold red",
            FindingSeverity.HIGH: "red",
            FindingSeverity.MEDIUM: "yellow",
            FindingSeverity.LOW: "cyan",
            FindingSeverity.INFO: "dim white",
        }
        return colors.get(self, "white")


class AuditCategory(str, Enum):
    """Categorization of resilience and security vulnerabilities."""
    RETRY_STORM = "Retry Storm & Thundering Herd"
    IDEMPOTENCY = "Idempotency & Mutation Safety"
    CREDENTIAL_LEAK = "Secret & Credential Exposure"
    CIRCUIT_BREAKER = "Circuit Breaker & Cascading DoS"
    TRANSPORT_SECURITY = "Transport Security & TLS"
    TIMEOUT_RISK = "Timeout Amplification & Resource Starvation"


@dataclass
class AuditFinding:
    """Individual security or resilience violation finding."""
    rule_id: str
    severity: FindingSeverity
    category: AuditCategory
    title: str
    description: str
    remediation: str
    cwe_id: Optional[str] = None
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    evidence: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "category": self.category.value,
            "title": self.title,
            "description": self.description,
            "remediation": self.remediation,
            "cwe_id": self.cwe_id,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "evidence": self.evidence,
        }


@dataclass
class AuditScanReport:
    """Consolidated report produced by the Resilience & Security Scanner."""
    target: str
    timestamp: float
    scanned_items: int
    findings: List[AuditFinding]
    passed: bool
    security_score: float
    summary: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target": self.target,
            "timestamp": self.timestamp,
            "scanned_items": self.scanned_items,
            "passed": self.passed,
            "security_score": self.security_score,
            "summary": self.summary,
            "findings_count": len(self.findings),
            "findings": [f.to_dict() for f in self.findings],
        }

    def to_sarif(self) -> Dict[str, Any]:
        """
        Export report to OASIS SARIF v2.1.0 format for GitHub Code Scanning / Security Tab.
        """
        sarif_level_map = {
            FindingSeverity.CRITICAL: "error",
            FindingSeverity.HIGH: "error",
            FindingSeverity.MEDIUM: "warning",
            FindingSeverity.LOW: "note",
            FindingSeverity.INFO: "note",
        }

        rules_dict: Dict[str, Dict[str, Any]] = {}
        results: List[Dict[str, Any]] = []

        for f in self.findings:
            if f.rule_id not in rules_dict:
                rule_entry: Dict[str, Any] = {
                    "id": f.rule_id,
                    "name": f.title.replace(" ", ""),
                    "shortDescription": {"text": f.title},
                    "fullDescription": {"text": f.description},
                    "help": {
                        "text": f"Remediation: {f.remediation}\nCWE: {f.cwe_id or 'N/A'}",
                        "markdown": f"**Remediation:** {f.remediation}\n\n**CWE:** {f.cwe_id or 'N/A'}",
                    },
                    "properties": {
                        "category": f.category.value,
                        "cwe": f.cwe_id or "",
                    },
                }
                rules_dict[f.rule_id] = rule_entry

            loc_entry: Dict[str, Any] = {
                "physicalLocation": {
                    "artifactLocation": {
                        "uri": f.file_path or self.target,
                    },
                    "region": {
                        "startLine": f.line_number or 1,
                        "startColumn": 1,
                    },
                }
            }

            result_entry: Dict[str, Any] = {
                "ruleId": f.rule_id,
                "level": sarif_level_map.get(f.severity, "warning"),
                "message": {"text": f"{f.title}: {f.description}"},
                "locations": [loc_entry],
            }
            results.append(result_entry)

        return {
            "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json",
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "RetryLab Resilience & Security Scanner",
                            "semanticVersion": "0.3.0",
                            "informationUri": "https://github.com/VimalN2005/retrylab",
                            "rules": list(rules_dict.values()),
                        }
                    },
                    "results": results,
                }
            ],
        }


# ==============================================================================
# Rule Definitions & Detection Engine
# ==============================================================================

SECRET_PATTERNS = [
    (re.compile(r"(?i)(bearer\s+[a-z0-9_\-\.]{16,})"), "Bearer Token exposed in plaintext"),
    (re.compile(r"(?i)(api[_\-]?key\s*[:=]\s*['\"][a-z0-9_\-]{16,}['\"])"), "Hardcoded API Key"),
    (re.compile(r"(?i)(sk_live_[0-9a-zA-Z]{24})"), "Stripe Live Secret Key exposed"),
    (re.compile(r"(?i)(ghp_[0-9a-zA-Z]{36})"), "GitHub Personal Access Token exposed"),
    (re.compile(r"(?i)(AKIA[0-9A-Z]{16})"), "AWS Access Key ID exposed"),
    (re.compile(r"(?i)(-----BEGIN (?:RSA )?PRIVATE KEY-----)"), "Private RSA/SSH Key embedded"),
    (re.compile(r"(?i)(password\s*[:=]\s*['\"][^'\"]{6,}['\"])"), "Hardcoded Password credential"),
]

TLS_INSECURE_PATTERNS = [
    (re.compile(r"(?i)verify\s*=\s*False"), "verify=False (TLS certificate verification disabled)"),
    (re.compile(r"(?i)InsecureSkipVerify\s*:\s*true"), "InsecureSkipVerify: true (Go TLS verification disabled)"),
    (re.compile(r"(?i)rejectUnauthorized\s*:\s*false"), "rejectUnauthorized: false (Node.js TLS verification disabled)"),
    (re.compile(r"(?i)NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]?0['\"]?"), "NODE_TLS_REJECT_UNAUTHORIZED=0"),
]

PLAIN_HTTP_PATTERN = re.compile(r"http://(?!(?:127\.0\.0\.1|localhost|0\.0\.0\.0|\[::1\]))[a-zA-Z0-9\.\-]+", re.IGNORECASE)


class SecurityScanner:
    """
    Automated zero-day resilience and security vulnerability auditor.
    """

    def __init__(self, fail_on: FindingSeverity = FindingSeverity.HIGH) -> None:
        self.fail_on = fail_on

    def scan_scenario_dict(
        self,
        data: Dict[str, Any],
        source_name: str = "scenario.yaml",
    ) -> List[AuditFinding]:
        """
        Audit a parsed scenario dictionary for resilience anti-patterns.
        """
        findings: List[AuditFinding] = []

        # 1. Check for plain HTTP external endpoints
        target = data.get("target") or data.get("url") or data.get("base_url") or ""
        if isinstance(target, str) and target.startswith("http://"):
            if not any(local in target for local in ("127.0.0.1", "localhost", "0.0.0.0", "sidecar")):
                findings.append(
                    AuditFinding(
                        rule_id="RL-SEC-001",
                        severity=FindingSeverity.CRITICAL,
                        category=AuditCategory.TRANSPORT_SECURITY,
                        title="Insecure Plaintext HTTP Transport",
                        description=f"Target URL '{target}' transmits data over unencrypted HTTP.",
                        remediation="Upgrade target URL scheme to 'https://' to ensure TLS encryption.",
                        cwe_id="CWE-319",
                        file_path=source_name,
                        evidence=target,
                    )
                )

        # 2. Check retry bounds (Unbounded Retry Storm)
        max_retries = data.get("max_retries")
        if max_retries is None and "retry" in data:
            findings.append(
                AuditFinding(
                    rule_id="RL-RES-001",
                    severity=FindingSeverity.HIGH,
                    category=AuditCategory.RETRY_STORM,
                    title="Unbounded Retry Loop (Missing max_retries)",
                    description="Retry configuration lacks an explicit 'max_retries' ceiling, risking infinite retry storms.",
                    remediation="Configure 'max_retries' (recommended: 3 to 5 attempts) to prevent worker thread exhaustion.",
                    cwe_id="CWE-400",
                    file_path=source_name,
                    evidence="max_retries is null or omitted",
                )
            )
        elif isinstance(max_retries, int) and max_retries > 8:
            findings.append(
                AuditFinding(
                    rule_id="RL-RES-001",
                    severity=FindingSeverity.HIGH,
                    category=AuditCategory.RETRY_STORM,
                    title="Excessive Retry Storm Ceiling (max_retries > 8)",
                    description=f"Configured max_retries ({max_retries}) is dangerously high and will amplify downstream outages.",
                    remediation="Reduce 'max_retries' to <= 5 and implement exponential backoff with full jitter.",
                    cwe_id="CWE-400",
                    file_path=source_name,
                    evidence=f"max_retries: {max_retries}",
                )
            )

        # 3. Check for Non-Idempotent Mutation Retry
        methods = data.get("retry_methods") or data.get("methods") or []
        idempotency_key = data.get("idempotency_key") or data.get("require_idempotency")
        unsafe_methods = {"POST", "PATCH"}
        configured_methods = {str(m).upper() for m in methods} if isinstance(methods, list) else set()

        if configured_methods.intersection(unsafe_methods) and not idempotency_key:
            findings.append(
                AuditFinding(
                    rule_id="RL-RES-002",
                    severity=FindingSeverity.HIGH,
                    category=AuditCategory.IDEMPOTENCY,
                    title="Non-Idempotent Mutation Retry Hazard",
                    description=(
                        f"Retrying state-mutating HTTP methods ({', '.join(configured_methods.intersection(unsafe_methods))}) "
                        "without cryptographic idempotency verification risks duplicate transactions or data corruption."
                    ),
                    remediation="Enforce 'Idempotency-Key' / 'X-Idempotency-Key' header validation on retried POST/PATCH requests.",
                    cwe_id="CWE-841",
                    file_path=source_name,
                    evidence=f"methods: {list(configured_methods)}",
                )
            )

        # 4. Check for Missing Jitter in Backoff
        backoff_strategy = str(data.get("backoff_strategy", "")).lower()
        has_jitter = data.get("jitter", False)
        if ("exponential" in backoff_strategy or "fixed" in backoff_strategy) and not has_jitter:
            findings.append(
                AuditFinding(
                    rule_id="RL-RES-003",
                    severity=FindingSeverity.HIGH,
                    category=AuditCategory.RETRY_STORM,
                    title="Missing Retry Jitter (Synchronized Stampede Risk)",
                    description=(
                        f"Backoff strategy '{backoff_strategy}' lacks randomized jitter, causing synchronized thundering herds."
                    ),
                    remediation="Enable full jitter or decorrelated jitter (e.g., 'jitter: true') on backoff calculations.",
                    cwe_id="CWE-400",
                    file_path=source_name,
                    evidence=f"backoff_strategy: {backoff_strategy}, jitter: {has_jitter}",
                )
            )

        # 5. Check for Missing Circuit Breaker in High-Retry Scenarios
        if (isinstance(max_retries, int) and max_retries >= 3) and not data.get("circuit_breaker"):
            findings.append(
                AuditFinding(
                    rule_id="RL-RES-004",
                    severity=FindingSeverity.MEDIUM,
                    category=AuditCategory.CIRCUIT_BREAKER,
                    title="Missing Circuit Breaker Guardrail",
                    description="Multiple retries configured without a circuit breaker threshold to trip open on sustained failure.",
                    remediation="Attach a circuit breaker to fail-fast when downstream error rate exceeds 50%.",
                    cwe_id="CWE-755",
                    file_path=source_name,
                    evidence="circuit_breaker is null or omitted",
                )
            )

        # 6. Check for Cumulative Timeout Amplification
        timeout = data.get("timeout")
        if isinstance(timeout, (int, float)) and isinstance(max_retries, int):
            cumulative_timeout = timeout * (max_retries + 1)
            if cumulative_timeout > 60.0:
                findings.append(
                    AuditFinding(
                        rule_id="RL-RES-005",
                        severity=FindingSeverity.MEDIUM,
                        category=AuditCategory.TIMEOUT_RISK,
                        title="Cumulative Timeout Budget Amplification (>60s)",
                        description=(
                            f"Per-attempt timeout ({timeout}s) with {max_retries} retries allows worst-case request budget "
                            f"of {cumulative_timeout:.1f}s, exhausting web server connection pools."
                        ),
                        remediation="Apply an overall request deadline (e.g. 10s-15s total budget) across all retry attempts.",
                        cwe_id="CWE-400",
                        file_path=source_name,
                        evidence=f"timeout: {timeout}s x {max_retries + 1} = {cumulative_timeout}s",
                    )
                )

        return findings

    def scan_code_text(
        self,
        text: str,
        filename: str = "code.py",
    ) -> List[AuditFinding]:
        """
        Scan source code, config files, or scripts line-by-line for secrets, insecure TLS, and HTTP patterns.
        """
        findings: List[AuditFinding] = []
        lines = text.splitlines()

        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or stripped.startswith("//"):
                continue

            # 1. Plain HTTP Check
            match_http = PLAIN_HTTP_PATTERN.search(line)
            if match_http and "schemas" not in line and "w3.org" not in line:
                findings.append(
                    AuditFinding(
                        rule_id="RL-SEC-001",
                        severity=FindingSeverity.CRITICAL,
                        category=AuditCategory.TRANSPORT_SECURITY,
                        title="Plaintext HTTP URL in Code/Config",
                        description=f"Insecure HTTP URL detected: '{match_http.group(0)}'.",
                        remediation="Migrate to secure HTTPS transport to prevent eavesdropping and MITM tampering.",
                        cwe_id="CWE-319",
                        file_path=filename,
                        line_number=idx,
                        evidence=match_http.group(0),
                    )
                )

            # 2. TLS Insecure Skip Verify
            for pat, desc in TLS_INSECURE_PATTERNS:
                if pat.search(line):
                    findings.append(
                        AuditFinding(
                            rule_id="RL-SEC-002",
                            severity=FindingSeverity.CRITICAL,
                            category=AuditCategory.TRANSPORT_SECURITY,
                            title="Disabled TLS Certificate Verification",
                            description=f"TLS certificate validation bypassed: {desc}.",
                            remediation="Enable strict TLS certificate validation. Never disable certificate checks in production.",
                            cwe_id="CWE-295",
                            file_path=filename,
                            line_number=idx,
                            evidence=stripped,
                        )
                    )

            # 3. Secret & Credential Leakage
            for pat, desc in SECRET_PATTERNS:
                match_sec = pat.search(line)
                if match_sec:
                    # Obfuscate matched secret
                    val = match_sec.group(0)
                    masked = val[:6] + "..." + val[-4:] if len(val) > 12 else "****"
                    findings.append(
                        AuditFinding(
                            rule_id="RL-SEC-003",
                            severity=FindingSeverity.CRITICAL,
                            category=AuditCategory.CREDENTIAL_LEAK,
                            title="Hardcoded Secret / Credential Leakage",
                            description=f"Potential credential exposure detected: {desc}.",
                            remediation="Move secrets to environment variables, HashiCorp Vault, or AWS Secrets Manager.",
                            cwe_id="CWE-798",
                            file_path=filename,
                            line_number=idx,
                            evidence=masked,
                        )
                    )

        return findings

    def scan_path(
        self,
        path: Union[str, Path],
        extensions: Tuple[str, ...] = (".yaml", ".yml", ".py", ".go", ".ts", ".js", ".json"),
    ) -> AuditScanReport:
        """
        Scan a single file or an entire directory for resilience anti-patterns and security vulnerabilities.
        """
        target_path = Path(path)
        if not target_path.exists():
            raise FileNotFoundError(f"Path does not exist: {path}")

        files_to_scan: List[Path] = []
        if target_path.is_file():
            files_to_scan.append(target_path)
        else:
            for ext in extensions:
                files_to_scan.extend(target_path.rglob(f"*{ext}"))

        all_findings: List[AuditFinding] = []

        for p in files_to_scan:
            try:
                content = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue

            rel_name = p.as_posix()

            # If YAML/JSON, parse and scan scenario rules
            if p.suffix.lower() in (".yaml", ".yml", ".json"):
                try:
                    import yaml
                    data = yaml.safe_load(content)
                    if isinstance(data, dict):
                        yaml_findings = self.scan_scenario_dict(data, source_name=rel_name)
                        all_findings.extend(yaml_findings)
                except Exception:
                    pass

            # Scan line-by-line code patterns
            code_findings = self.scan_code_text(content, filename=rel_name)
            all_findings.extend(code_findings)

        # Calculate score and summary
        summary = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "INFO": 0}
        total_penalty = 0.0

        for f in all_findings:
            summary[f.severity.value] = summary.get(f.severity.value, 0) + 1
            total_penalty += f.severity.penalty_weight

        score = max(0.0, round(100.0 - total_penalty, 1))

        # Check pass criteria
        fail_weights = {
            FindingSeverity.CRITICAL: 1,
            FindingSeverity.HIGH: 2,
            FindingSeverity.MEDIUM: 3,
            FindingSeverity.LOW: 4,
            FindingSeverity.INFO: 5,
        }
        threshold_rank = fail_weights.get(self.fail_on, 2)

        passed = True
        for f in all_findings:
            if fail_weights.get(f.severity, 5) <= threshold_rank:
                passed = False
                break

        return AuditScanReport(
            target=str(path),
            timestamp=time.time(),
            scanned_items=len(files_to_scan),
            findings=all_findings,
            passed=passed,
            security_score=score,
            summary=summary,
        )


# ==============================================================================
# Terminal Visualization Helpers
# ==============================================================================

def render_audit_report_table(report: AuditScanReport) -> Table:
    """
    Render a Rich Table presenting the security and resilience audit report.
    """
    status_icon = "🛡️ [bold green]RESILIENT[/]" if report.passed else "⚠️ [bold red]VULNERABILITIES DETECTED[/]"
    score_color = "bold green" if report.security_score >= 85 else ("bold yellow" if report.security_score >= 65 else "bold red")

    title = (
        f"🔍 RetryLab Resilience & Security Audit: {report.target}\n"
        f"Status: {status_icon} | Security Score: [{score_color}]{report.security_score:.1f}/100[/] | Scanned Files: {report.scanned_items}"
    )

    table = Table(title=title, box=ROUNDED, header_style="bold cyan", expand=True)

    table.add_column("Rule ID", style="bold cyan", width=12, no_wrap=True)
    table.add_column("Severity", justify="center", width=11)
    table.add_column("Category", width=22)
    table.add_column("Vulnerability Title & Evidence", style="white")
    table.add_column("Remediation Guidance", style="dim cyan", width=34)

    if not report.findings:
        table.add_row(
            "—",
            "[green]PASS[/]",
            "All Categories",
            "[green]No zero-day resilience flaws or security anti-patterns detected.[/]",
            "Clean baseline compliance maintained.",
        )
        return table

    for f in report.findings:
        loc = f" ({f.file_path}:{f.line_number})" if f.file_path and f.line_number else ""
        desc = f"[bold]{f.title}[/]{loc}\n[dim]{f.description}[/]"
        if f.evidence:
            desc += f"\n[dim yellow]Evidence: {f.evidence}[/]"

        table.add_row(
            f.rule_id,
            f"[{f.severity.color}]{f.severity.value}[/]",
            f.category.value,
            desc,
            f.remediation,
        )

    return table
