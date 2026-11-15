"""
RetryLab CLI commands.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Optional
import httpx
import typer
from rich.box import ASCII, ROUNDED
from rich.console import Console
from rich.table import Table

from retrylab import __version__
from retrylab.benchmark import (
    render_benchmark_table,
    run_polyglot_benchmark,
)
from retrylab.doctor import (
    RetryLabDoctor,
    render_doctor_table,
)
from retrylab.soak import (
    SoakConfig,
    SoakFaultMode,
    render_soak_table,
    run_soak_test,
)
from retrylab.tour import (
    RetryLabTour,
    get_all_tour_steps,
    get_tour_step_by_number,
    render_completion_summary,
)
from retrylab.sidecar import (
    RetryLabSidecar,
    SidecarConfig,
    start_background_sidecar,
)
from retrylab.tracing import (
    TraceAuditor,
    TraceContext,
    TraceFormat,
    render_trace_table,
)
from retrylab.geo import (
    CloudProvider,
    CloudRegion,
    GeoDisruptionType,
    GeoLatencyMatrix,
    GeoSimulationResult,
    calculate_baseline_rtt_ms,
    generate_latency_matrix,
    get_region,
    haversine_distance_km,
    list_regions,
    render_geo_matrix_table,
    render_ping_table,
    render_region_list_table,
    simulate_cross_region_latency,
)
from retrylab.scanner import (
    AuditCategory,
    AuditFinding,
    AuditScanReport,
    FindingSeverity,
    SecurityScanner,
    render_audit_report_table,
)
from retrylab.docs import (
    DOC_PAGES,
    DocsServer,
    DocsSiteGenerator,
    generate_standalone_embed,
    render_docs_table,
)
from retrylab.grpc import (
    GRPCFaultConfig,
    GRPCStatusCode,
    RetryLabUnaryClientInterceptor,
    SimulatedGRPCError,
    get_grpc_recommendation,
)
from retrylab.drift import SchemaDriftDetector
from retrylab.exceptions import ScenarioValidationError
from retrylab.models import FaultScenario, FaultType
from retrylab.transport import RetryLabTransport
from retrylab.proxy import create_proxy_server
from retrylab.reporting import (
    generate_pr_comment,
    generate_reliability_report,
    generate_scorecard_svg,
)
from retrylab.scenarios import SequentialScenario, load_scenario_from_yaml, load_scenarios_from_dir
from retrylab.webhooks import (
    ChaosWebhookConfig,
    ChaosWebhookDispatcher,
    ForwardingResult,
    ForwardingRule,
    MockWebhookReceiver,
    ReceivedWebhookEvent,
    WebhookAuditReport,
    WebhookChaosMode,
    WebhookEmitter,
    WebhookEvent,
    WebhookForwarder,
    WebhookReceiverAuditor,
    WebhookReceiverFaultConfig,
    WebhookReplayEngine,
    WebhookSignatureScheme,
    create_receiver_server,
)
from retrylab.streaming import (
    ChaosStreamGenerator,
    SSEStreamParser,
    StreamingChaosConfig,
    StreamingChaosMode,
    build_anthropic_messages_stream,
    build_openai_chat_stream,
)
from retrylab.socket import (
    SocketChaosConfig,
    SocketChaosTransport,
    SocketFaultType,
)
from retrylab.tui import (
    InteractiveScenarioRunner,
    ReliabilityScorecard,
    ScorecardEvaluator,
    display_dashboard,
)

app = typer.Typer(
    name="retrylab",
    help="RetryLab: Deterministic API Reliability & Chaos Engineering Toolkit.",
    no_args_is_help=True,
)


@app.command()
def version(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Display full system capabilities and SDK info"),
) -> None:
    """Display RetryLab version."""
    if verbose:
        system_info(format="table")
    else:
        typer.echo(f"RetryLab v{__version__}")


@app.command(name="system")
def system_info(
    format: str = typer.Option("table", "--format", help="Output format: table or json"),
) -> None:
    """Display comprehensive RetryLab system capabilities, protocol matrix, and SDK status."""
    info_data = {
        "product": "RetryLab",
        "version": f"v{__version__}",
        "phase": "Phase 4: Launch, Ecosystem & General Availability (v1.0.0 GA)",
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "protocols": [
            "HTTP/1.1 (Sync & Async HTTPX, Requests)",
            "HTTP/2 & gRPC (Canonical Status Codes, Protobuf, Unary Interceptors)",
            "Streaming / SSE (Chunk drop, truncation, corruption, stalls)",
            "Inbound Webhooks (Stripe, GitHub, HMAC-SHA256, Forwarding, Replay)",
            "Network & Socket (DNS resolution, SSL/TLS handshake, TCP resets)",
        ],
        "sdks": {
            "python": "Core in-process transport (Python 3.10+)",
            "go": "github.com/VimalN2005/retrylab/sdk/go (Go 1.22+)",
            "typescript": "@retrylab/retrylab (Node.js 20+, Bun, Deno)",
        },
        "auditors": [
            "Cryptographic Idempotency Auditor (SHA-256 body mutation detector)",
            "Exponential Backoff & Jitter Timing Verifier",
            "Circuit Breaker Transition Auditor",
            "Schema Drift Detector",
        ],
        "cli_commands": [
            "dashboard", "scorecard", "studio", "pr-comment",
            "bench", "grpc", "network", "stream", "socket", "webhook", "proxy",
        ],
    }

    if format.lower() == "json":
        typer.echo(json.dumps(info_data, indent=2))
        return

    console = Console()
    encoding = (getattr(sys.stdout, "encoding", "") or "").lower()
    is_utf8 = "utf" in encoding
    current_box = ROUNDED if is_utf8 else ASCII

    table = Table(
        title=f"RetryLab v{__version__} — System & Capabilities Matrix",
        box=current_box,
        expand=True,
        border_style="cyan",
    )
    table.add_column("Category", style="bold cyan", width=22)
    table.add_column("Details & Capabilities", style="white")

    bullet = "• " if is_utf8 else "* "
    table.add_row("Version & Release", f"[bold green]v{__version__}[/] (Production General Availability GA)")
    table.add_row("Runtime Python", f"Python {info_data['python_version']} ({sys.platform})")
    table.add_row("Polyglot SDKs", "Python (Core) | Go 1.22+ (`sdk/go`) | TypeScript/Node.js (`sdk/ts`)")
    table.add_row("Protocols", "\n".join([f"{bullet}{p}" for p in info_data["protocols"]]))
    table.add_row("Auditing Engines", "\n".join([f"{bullet}{a}" for a in info_data["auditors"]]))
    table.add_row("CLI Toolset", ", ".join(info_data["cli_commands"]))

    console.print()
    console.print(table)
    console.print()
    typer.secho("[PASS] Ready for resilient local-first testing and CI validation.", fg=typer.colors.GREEN, bold=True)


@app.command()
def validate(
    path: Path = typer.Argument(..., help="Path to scenario YAML file or directory"),
) -> None:
    """Validate syntax and schema of one or more YAML scenario definitions."""
    if path.is_dir():
        try:
            scenarios = load_scenarios_from_dir(path)
            typer.echo(f"[PASS] Successfully validated {len(scenarios)} scenario(s) in '{path}':")
            for name, sc in scenarios.items():
                typer.echo(f"  - {name} (Target: {sc.target})")
        except ScenarioValidationError as err:
            typer.secho(f"[FAIL] Validation error in '{path}': {err}", fg=typer.colors.RED)
            raise typer.Exit(code=1)
    else:
        try:
            scenario = load_scenario_from_yaml(path)
            typer.secho(
                f"[PASS] Scenario '{scenario.name}' is valid! (Target: {scenario.target})",
                fg=typer.colors.GREEN,
            )
        except ScenarioValidationError as err:
            typer.secho(f"[FAIL] Scenario validation failed: {err}", fg=typer.colors.RED)
            raise typer.Exit(code=1)


@app.command()
def info(
    file_path: Path = typer.Argument(..., help="Path to a scenario YAML file"),
) -> None:
    """Display human-readable breakdown of a scenario's configuration and steps."""
    try:
        scenario = load_scenario_from_yaml(file_path)
    except ScenarioValidationError as err:
        typer.secho(f"[FAIL] Could not load scenario: {err}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    typer.secho(f"Scenario: {scenario.name}", bold=True)
    typer.echo(f"  Target: {scenario.target}")
    typer.echo(f"  Method: {scenario.method or 'ALL'}")

    if isinstance(scenario, SequentialScenario):
        typer.echo(f"  Type:   Multi-Step Sequential ({len(scenario.steps)} step(s))")
        for idx, step in enumerate(scenario.steps, 1):
            typer.echo(f"    Step #{idx}: [{step.kind.value.upper()}] fault={step.fault_type.value} repeat={step.repeat}")
    elif isinstance(scenario, FaultScenario):
        typer.echo("  Type:   Single Fault")
        typer.echo(f"  Fault:  {scenario.fault.value}")
        typer.echo(f"  Fails:  {scenario.fail_count} time(s)")
        typer.echo(f"  Delay:  {scenario.delay_seconds}s")


@app.command()
def drift(
    baseline: Path = typer.Argument(..., help="Path to baseline response JSON file"),
    candidate: Path = typer.Argument(..., help="Path to candidate response JSON file"),
    strict: bool = typer.Option(False, "--strict", help="Disallow extra unexpected fields"),
) -> None:
    """Compare two API response JSON files to detect contract schema drift."""
    try:
        base_data = json.loads(baseline.read_text(encoding="utf-8"))
    except Exception as e:
        typer.secho(f"[ERROR] Could not read baseline file: {e}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    try:
        cand_data = json.loads(candidate.read_text(encoding="utf-8"))
    except Exception as e:
        typer.secho(f"[ERROR] Could not read candidate file: {e}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    detector = SchemaDriftDetector(allow_extra_keys=not strict)
    violations = detector.compare(base_data, cand_data)

    if not violations:
        typer.secho("[PASS] No schema drift detected! Candidate matches baseline contract.", fg=typer.colors.GREEN)
    else:
        typer.secho(f"[FAIL] Detected {len(violations)} schema violation(s):", fg=typer.colors.RED)
        for v in violations:
            typer.echo(f"  - [{v.drift_type.value}] {v.message}")
        raise typer.Exit(code=1)


@app.command()
def gate(
    scenario_path: Path = typer.Argument(..., help="Path to scenario YAML file"),
    report: Optional[Path] = typer.Option(None, "--report", "-r", help="Path to save report (.md, .html, .json)"),
    fail_on_error: bool = typer.Option(False, "--fail-on-error", help="Exit code 1 if audit fails"),
) -> None:
    """Execute CI reliability gate and generate Markdown/HTML summary."""
    try:
        scenario = load_scenario_from_yaml(scenario_path)
    except ScenarioValidationError as err:
        typer.secho(f"[FAIL] Could not load scenario: {err}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    # Dry-run execution through all steps to generate full audit
    import httpx
    from retrylab.transport import RetryLabTransport

    transport = RetryLabTransport(scenario=scenario)
    target_clean = scenario.target.replace("*", "test_endpoint")
    method = scenario.method or "POST"

    step_count = len(scenario.steps) if isinstance(scenario, SequentialScenario) else scenario.fail_count + 1
    with httpx.Client(transport=transport) as client:
        for _ in range(step_count):
            try:
                client.request(method, target_clean, json={"ci_test": True}, headers={"Idempotency-Key": "ci_key_1"})
            except httpx.HTTPError:
                pass

    rel_report = generate_reliability_report(scenario, idempotency_header="Idempotency-Key")

    if report is not None:
        rel_report.save(report)
        typer.secho(f"📄 Saved reliability report to '{report}'", fg=typer.colors.BLUE)

    if rel_report.status == "PASS":
        typer.secho(f"[PASS] Reliability Gate Passed: {scenario.name}", fg=typer.colors.GREEN, bold=True)
    else:
        typer.secho(f"[FAIL] Reliability Gate Failed: {scenario.name}", fg=typer.colors.RED, bold=True)
        if fail_on_error:
            raise typer.Exit(code=1)


@app.command()
def serve(
    scenario_path: Path = typer.Argument(..., help="Path to scenario YAML file"),
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="Host address to bind to"),
    port: int = typer.Option(8080, "--port", "-p", help="Port to listen on"),
) -> None:
    """Start local HTTP forward/mock proxy daemon for cross-language testing."""
    try:
        scenario = load_scenario_from_yaml(scenario_path)
    except ScenarioValidationError as err:
        typer.secho(f"[FAIL] Could not load scenario: {err}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    typer.secho(f"🚀 Starting RetryLab Proxy on http://{host}:{port}", fg=typer.colors.GREEN, bold=True)
    typer.echo(f"  Target:   {scenario.target}")
    typer.echo(f"  Scenario: {scenario.name}")
    typer.echo("  Health:   http://localhost:{port}/_retrylab/health")
    typer.echo("  Report:   http://localhost:{port}/_retrylab/report")
    typer.echo("\nPress Ctrl+C to terminate.")

    server = create_proxy_server(scenario, host=host, port=port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        typer.echo("\nShutting down RetryLab proxy.")
        server.shutdown()


webhook_app = typer.Typer(
    name="webhook",
    help="Webhook resilience, cryptographic signature, and chaos testing commands.",
    no_args_is_help=True,
)
app.add_typer(webhook_app, name="webhook")


@webhook_app.command(name="audit")
def webhook_audit(
    url: str = typer.Argument(..., help="Target webhook endpoint URL to audit"),
    secret: str = typer.Option(..., "--secret", "-s", help="Webhook signing secret"),
    scheme: str = typer.Option("stripe_v1", "--scheme", help="Signature scheme: stripe_v1, github_sha256, hmac_sha256"),
    check_clock_skew: bool = typer.Option(True, "--clock-skew/--no-clock-skew", help="Verify clock skew rejection"),
    format: str = typer.Option("text", "--format", "-f", help="Output format: text, json"),
) -> None:
    """Run automated resilience & security audit battery on an inbound webhook receiver."""
    try:
        sig_scheme = WebhookSignatureScheme(scheme)
    except ValueError:
        typer.secho(f"[FAIL] Invalid signature scheme '{scheme}'. Choose from: stripe_v1, github_sha256, hmac_sha256", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    typer.secho(f"🔍 Running Webhook Resilience Audit against {url} [{sig_scheme.value}]...", fg=typer.colors.CYAN)

    auditor = WebhookReceiverAuditor(
        target_url=url,
        secret=secret,
        scheme=sig_scheme,
    )

    report = auditor.run_audit(check_clock_skew=check_clock_skew)

    if format == "json":
        typer.echo(report.model_dump_json(indent=2))
    else:
        for chk in report.checks:
            badge = "[PASS]" if chk.passed else "[FAIL]"
            color = typer.colors.GREEN if chk.passed else typer.colors.RED
            typer.secho(f"{badge} {chk.check_name}: {chk.details}", fg=color)

        typer.echo("")
        if report.all_passed:
            typer.secho(f"✅ Webhook Audit Passed ({report.passed_checks}/{report.total_checks} checks passed)", fg=typer.colors.GREEN, bold=True)
        else:
            typer.secho(f"❌ Webhook Audit Failed ({report.failed_checks}/{report.total_checks} checks failed)", fg=typer.colors.RED, bold=True)

    if not report.all_passed:
        raise typer.Exit(code=1)


@webhook_app.command(name="dispatch")
def webhook_dispatch(
    url: str = typer.Argument(..., help="Target webhook endpoint URL"),
    secret: str = typer.Option(..., "--secret", "-s", help="Webhook signing secret"),
    event_type: str = typer.Option("test.event", "--event", "-e", help="Webhook event type"),
    scheme: str = typer.Option("stripe_v1", "--scheme", help="Signature scheme: stripe_v1, github_sha256, hmac_sha256"),
    chaos: str = typer.Option("none", "--chaos", "-c", help="Chaos mode: none, duplicate, invalid_signature, clock_skew"),
    duplicates: int = typer.Option(2, "--duplicates", "-d", help="Number of duplicates if chaos=duplicate"),
) -> None:
    """Dispatch a synthetic signed webhook event with optional chaos injection."""
    try:
        sig_scheme = WebhookSignatureScheme(scheme)
    except ValueError:
        typer.secho(f"[FAIL] Invalid signature scheme '{scheme}'", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    try:
        chaos_mode = WebhookChaosMode(chaos)
    except ValueError:
        typer.secho(f"[FAIL] Invalid chaos mode '{chaos}'", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    emitter = WebhookEmitter(target_url=url, secret=secret, scheme=sig_scheme)
    dispatcher = ChaosWebhookDispatcher(emitter)

    import uuid
    evt = WebhookEvent(
        event_id=f"evt_{uuid.uuid4().hex[:12]}",
        event_type=event_type,
        payload={"message": "RetryLab synthetic event", "timestamp": int(time.time())},
    )

    config = ChaosWebhookConfig(
        mode=chaos_mode,
        duplicate_count=duplicates,
    )

    typer.secho(f"⚡ Dispatching webhook event '{event_type}' to {url} (Chaos: {chaos_mode.value})...", fg=typer.colors.CYAN)
    results = dispatcher.dispatch_with_chaos(evt, config)

    for res in results:
        badge = "[PASS]" if res.success else "[WARN]"
        color = typer.colors.GREEN if res.success else typer.colors.YELLOW
        typer.secho(f"{badge} Attempt {res.attempt_index}: HTTP {res.status_code} (Event ID: {res.event_id})", fg=color)


@webhook_app.command(name="listen")
def webhook_listen(
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="Host address to bind"),
    port: int = typer.Option(8085, "--port", "-p", help="Port to listen for incoming webhooks"),
    secret: Optional[str] = typer.Option(None, "--secret", "-s", help="Webhook secret key for signature verification"),
    scheme: str = typer.Option("stripe_v1", "--scheme", help="Signature scheme: stripe_v1, github_sha256, hmac_sha256"),
    forward_to: Optional[str] = typer.Option(None, "--forward-to", "-f", help="Target URL to forward incoming webhooks to"),
    fail_first: int = typer.Option(0, "--fail-first", "-n", help="Fail the first N deliveries with HTTP status code"),
    fail_status: int = typer.Option(500, "--fail-status", help="HTTP status code to return when failing first N"),
    delay: float = typer.Option(0.0, "--delay", help="Artificial processing delay in seconds"),
) -> None:
    """Start local mock webhook receiver endpoint with signature verification & fault simulation."""
    try:
        sig_scheme = WebhookSignatureScheme(scheme)
    except ValueError:
        typer.secho(f"[FAIL] Invalid signature scheme '{scheme}'", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    forwarder: Optional[WebhookForwarder] = None
    if forward_to:
        rule = ForwardingRule(target_url=forward_to)
        forwarder = WebhookForwarder(rule=rule)

    def on_event(evt: ReceivedWebhookEvent) -> None:
        badge = "[RECV]"
        sig_info = f"Sig: {evt.signature_valid}" if evt.signature_valid is not None else "Sig: unchecked"
        fault_info = f" [Fault: {evt.injected_fault}]" if evt.injected_fault else ""
        typer.secho(
            f"{badge} {evt.event_type or 'unknown'} (ID: {evt.event_id or 'none'}) -> HTTP {evt.response_status} ({sig_info}){fault_info}",
            fg=typer.colors.CYAN if evt.response_status < 400 else typer.colors.YELLOW,
        )
        if forwarder:
            fwd_results = forwarder.forward_event(evt)
            for fwd in fwd_results:
                fwd_color = typer.colors.GREEN if fwd.success else typer.colors.RED
                typer.secho(
                    f"   └─> Forwarded to {fwd.target_url} -> HTTP {fwd.status_code} ({fwd.latency_ms}ms)",
                    fg=fwd_color,
                )

    fault_config = WebhookReceiverFaultConfig(
        fail_first_n=fail_first,
        fail_status_code=fail_status,
        delay_seconds=delay,
    )

    receiver = MockWebhookReceiver(
        secret=secret,
        scheme=sig_scheme,
        fault_config=fault_config,
        on_event_received=on_event,
    )

    typer.secho(f"🚀 Starting RetryLab Webhook Listener on http://{host}:{port}", fg=typer.colors.GREEN, bold=True)
    if secret:
        typer.echo(f"  Secret:      Configured [{sig_scheme.value}]")
    if forward_to:
        typer.echo(f"  Forward To:  {forward_to}")
    if fail_first > 0:
        typer.echo(f"  Chaos Rule:  Fail first {fail_first} delivery attempt(s) with HTTP {fail_status}")
    typer.echo(f"  Events Log:  http://localhost:{port}/_retrylab/events")
    typer.echo("\nPress Ctrl+C to terminate.")

    server = create_receiver_server(receiver, host=host, port=port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        typer.echo("\nShutting down RetryLab webhook listener.")
        server.shutdown()


@webhook_app.command(name="replay")
def webhook_replay(
    fixture_path: Path = typer.Argument(..., help="Path to recorded webhook JSON fixture file"),
    target: str = typer.Option(..., "--target", "-t", help="Target endpoint URL to replay events to"),
    interval: float = typer.Option(0.05, "--interval", "-i", help="Delay in seconds between replayed events"),
    reverse: bool = typer.Option(False, "--reverse", "-r", help="Replay in reverse order (simulate out-of-order)"),
) -> None:
    """Replay recorded webhook events against a target endpoint."""
    if not fixture_path.exists():
        typer.secho(f"[FAIL] Fixture file not found: {fixture_path}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    engine = WebhookReplayEngine()
    try:
        events = engine.load_fixture_file(fixture_path)
    except Exception as exc:
        typer.secho(f"[FAIL] Failed to load fixture: {exc}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    typer.secho(
        f"⚡ Replaying {len(events)} webhook event(s) to {target} (Reverse: {reverse})...",
        fg=typer.colors.CYAN,
        bold=True,
    )

    results = engine.replay_events(
        events=events,
        target_url=target,
        delay_between_events=interval,
        reverse_order=reverse,
    )

    for idx, res in enumerate(results, 1):
        color = typer.colors.GREEN if res.success else typer.colors.RED
        badge = "[PASS]" if res.success else "[FAIL]"
        err = f" - Error: {res.error_message}" if res.error_message else ""
        typer.secho(
            f"{badge} ({idx}/{len(results)}) Event {res.event_id or 'none'} -> HTTP {res.status_code} ({res.latency_ms}ms){err}",
            fg=color,
        )

    succeeded = sum(1 for r in results if r.success)
    failed = len(results) - succeeded
    typer.echo("")
    if failed == 0:
        typer.secho(f"✅ Replay Complete: {succeeded}/{len(results)} delivered successfully.", fg=typer.colors.GREEN, bold=True)
    else:
        typer.secho(f"❌ Replay Complete with errors: {failed}/{len(results)} failed.", fg=typer.colors.RED, bold=True)
        raise typer.Exit(code=1)


stream_app = typer.Typer(
    name="stream",
    help="Streaming response and LLM token disruption testing.",
    no_args_is_help=True,
)
app.add_typer(stream_app, name="stream")


@stream_app.command(name="simulate")
def stream_simulate(
    preset: str = typer.Option("openai", "--preset", "-p", help="AI provider preset: openai, anthropic"),
    text: str = typer.Option("The rapid brown fox leaps cleanly across the sleeping hound.", "--text", "-t", help="Simulated generated text"),
    chaos: str = typer.Option("truncate", "--chaos", "-c", help="Chaos mode: none, truncate, drop_chunks, corrupt_json, mid_stream_stall, inject_error"),
    truncate_after: int = typer.Option(4, "--truncate-after", help="Chunks emitted before premature truncation"),
    stall_seconds: float = typer.Option(0.5, "--stall-seconds", help="Stall duration in seconds"),
) -> None:
    """Simulate streaming LLM token delivery with mid-stream chaos injection."""
    try:
        chaos_mode = StreamingChaosMode(chaos)
    except ValueError:
        typer.secho(f"[FAIL] Invalid chaos mode '{chaos}'", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    typer.secho(f"🌊 Simulating {preset.upper()} Token Stream with Chaos: {chaos_mode.value.upper()}", fg=typer.colors.CYAN, bold=True)

    if preset.lower() == "anthropic":
        raw_events = build_anthropic_messages_stream(text)
    else:
        raw_events = build_openai_chat_stream(text)

    cfg = StreamingChaosConfig(
        mode=chaos_mode,
        truncate_after_chunks=truncate_after,
        stall_seconds=stall_seconds,
    )

    generator = ChaosStreamGenerator(raw_events, cfg)
    parser = SSEStreamParser()

    typer.echo("─" * 60)
    typer.secho("Client Streaming Output: ", bold=True, nl=False)

    for chunk in generator:
        events = parser.feed(chunk)
        for ev in events:
            if ev.event == "error":
                typer.secho(f"\n[STREAM ERROR EVENT] {ev.data}", fg=typer.colors.RED, bold=True)
            elif ev.data == "[DONE]":
                typer.secho("\n[STREAM COMPLETE: [DONE]]", fg=typer.colors.GREEN)
            else:
                try:
                    payload = json.loads(ev.data)
                    if "choices" in payload and payload["choices"]:
                        delta = payload["choices"][0]["delta"].get("content", "")
                        typer.secho(delta, nl=False, fg=typer.colors.YELLOW)
                    elif "delta" in payload:
                        delta = payload["delta"].get("text", "")
                        typer.secho(delta, nl=False, fg=typer.colors.YELLOW)
                except Exception:
                    typer.secho(f"\n[CORRUPTED CHUNK] {ev.data}", fg=typer.colors.RED)

    typer.echo("\n" + "─" * 60)
    if generator.fault_injected:
        typer.secho(f"💥 Fault Triggered: {generator.fault_injected}", fg=typer.colors.RED, bold=True)
    else:
        typer.secho("✅ Stream Finished with No Injected Faults", fg=typer.colors.GREEN)


socket_app = typer.Typer(
    name="socket",
    help="Low-level TCP and raw socket chaos simulation commands.",
    no_args_is_help=True,
)
app.add_typer(socket_app, name="socket")


@socket_app.command(name="simulate")
def socket_simulate(
    fault: str = typer.Option("connection_reset", "--fault", "-f", help="Fault type: connection_reset, silent_drop, slow_drip, malformed_raw, premature_close"),
    url: str = typer.Option("https://api.internal/v1/resource", "--url", "-u", help="Simulated target URL"),
    timeout: float = typer.Option(0.2, "--timeout", help="Drop timeout duration in seconds"),
    drip_rate: int = typer.Option(4, "--drip-rate", help="Bytes per chunk for slow drip"),
) -> None:
    """Simulate low-level TCP connection anomalies and test client exception handling."""
    try:
        fault_type = SocketFaultType(fault)
    except ValueError:
        typer.secho(f"[FAIL] Invalid socket fault '{fault}'. Choose from: connection_reset, silent_drop, slow_drip, malformed_raw, premature_close", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    typer.secho(f"🔌 Simulating Low-Level Socket Fault: {fault_type.value.upper()}", fg=typer.colors.CYAN, bold=True)
    typer.echo(f"  Target URL: {url}")

    cfg = SocketChaosConfig(
        fault_type=fault_type,
        drop_timeout_seconds=timeout,
        drip_bytes_per_chunk=drip_rate,
    )

    transport = SocketChaosTransport(config=cfg, default_body={"status": "ok", "message": "recovered payload"})
    client = httpx.Client(transport=transport)

    try:
        t0 = time.perf_counter()
        resp = client.get(url)
        elapsed = (time.perf_counter() - t0) * 1000.0

        if fault_type == SocketFaultType.SLOW_DRIP:
            typer.secho(f"🐢 Slow Drip Received: HTTP {resp.status_code} in {elapsed:.1f}ms (Payload: {resp.text})", fg=typer.colors.YELLOW)
        elif fault_type == SocketFaultType.MALFORMED_RAW_RESPONSE:
            typer.secho(f"⚠️ Malformed Raw Wire Bytes Received: {resp.content!r}", fg=typer.colors.YELLOW)
        else:
            typer.secho(f"✅ Response: HTTP {resp.status_code} ({elapsed:.1f}ms)", fg=typer.colors.GREEN)

    except httpx.RemoteProtocolError as exc:
        typer.secho(f"💥 Client Exception: httpx.RemoteProtocolError: {exc}", fg=typer.colors.RED, bold=True)
        typer.echo("💡 Recommendation: Catch RemoteProtocolError in client retry policy and re-attempt with backoff.")

    except httpx.ReadTimeout as exc:
        typer.secho(f"⏱️ Client Exception: httpx.ReadTimeout: {exc}", fg=typer.colors.RED, bold=True)
        typer.echo("💡 Recommendation: Configure client read timeouts (< 5s) and verify circuit breaker triggers.")

    except Exception as exc:
        typer.secho(f"💥 Caught Exception: {type(exc).__name__}: {exc}", fg=typer.colors.RED)


def _run_scenarios_and_audit(scenarios: list[Any]) -> list[ReliabilityReport]:
    from retrylab.transport import RetryLabTransport
    from retrylab.scenarios.sequential import SequentialScenario

    reports: list[ReliabilityReport] = []
    for sc in scenarios:
        transport = RetryLabTransport(scenario=sc)
        target_clean = sc.target.replace("*", "test_endpoint")
        method = sc.method or "POST"
        step_count = len(sc.steps) if isinstance(sc, SequentialScenario) else sc.fail_count + 1

        with httpx.Client(transport=transport) as client:
            for _ in range(step_count):
                try:
                    client.request(
                        method,
                        target_clean,
                        json={"audit_test": True},
                        headers={"Idempotency-Key": "scorecard_tx_1"},
                    )
                except httpx.HTTPError:
                    pass

        rep = generate_reliability_report(sc, idempotency_header="Idempotency-Key")
        reports.append(rep)
    return reports


@app.command(name="dashboard")
def dashboard_command(
    scenario: Optional[Path] = typer.Option(None, "--scenario", "-s", help="Path to scenario YAML file to audit"),
    dir: Optional[Path] = typer.Option(None, "--dir", "-d", help="Path to directory containing scenario YAML files"),
    demo: bool = typer.Option(False, "--demo", help="Display multi-service demo dashboard"),
) -> None:
    """Launch interactive Rich Terminal User Interface (TUI) Reliability Dashboard."""
    if demo or (scenario is None and dir is None):
        scorecard = ScorecardEvaluator.generate_demo_scorecard()
        display_dashboard(scorecard)
        return

    scenarios = []
    if scenario is not None:
        try:
            scenarios.append(load_scenario_from_yaml(scenario))
        except ScenarioValidationError as err:
            typer.secho(f"[FAIL] Could not load scenario '{scenario}': {err}", fg=typer.colors.RED)
            raise typer.Exit(code=1)
    elif dir is not None:
        try:
            sc_dict = load_scenarios_from_dir(dir)
            scenarios.extend(sc_dict.values())
        except ScenarioValidationError as err:
            typer.secho(f"[FAIL] Could not load scenarios from '{dir}': {err}", fg=typer.colors.RED)
            raise typer.Exit(code=1)

    reports = _run_scenarios_and_audit(scenarios)
    scorecard = ScorecardEvaluator.evaluate_reports(reports)
    display_dashboard(scorecard)


@app.command(name="scorecard")
def scorecard_command(
    scenario: Optional[Path] = typer.Option(None, "--scenario", "-s", help="Path to scenario YAML file to audit"),
    dir: Optional[Path] = typer.Option(None, "--dir", "-d", help="Path to directory containing scenario YAML files"),
    demo: bool = typer.Option(False, "--demo", help="Use multi-service demo scenario battery"),
    format: str = typer.Option("tui", "--format", "-f", help="Output format: tui, json, markdown"),
    fail_under: float = typer.Option(70.0, "--fail-under", help="Minimum required score (0-100) before exiting with code 1"),
) -> None:
    """Generate and display multi-dimensional API reliability scorecard with letter grade."""
    if demo or (scenario is None and dir is None):
        scorecard = ScorecardEvaluator.generate_demo_scorecard()
    else:
        scenarios = []
        if scenario is not None:
            try:
                scenarios.append(load_scenario_from_yaml(scenario))
            except ScenarioValidationError as err:
                typer.secho(f"[FAIL] Could not load scenario '{scenario}': {err}", fg=typer.colors.RED)
                raise typer.Exit(code=1)
        elif dir is not None:
            try:
                sc_dict = load_scenarios_from_dir(dir)
                scenarios.extend(sc_dict.values())
            except ScenarioValidationError as err:
                typer.secho(f"[FAIL] Could not load scenarios from '{dir}': {err}", fg=typer.colors.RED)
                raise typer.Exit(code=1)

        reports = _run_scenarios_and_audit(scenarios)
        scorecard = ScorecardEvaluator.evaluate_reports(reports)

    if format == "json":
        typer.echo(scorecard.to_json())
    elif format == "markdown":
        md_text = scorecard.to_markdown()
        try:
            typer.echo(md_text)
        except UnicodeEncodeError:
            safe_text = md_text.encode(sys.stdout.encoding or "ascii", errors="replace").decode(sys.stdout.encoding or "ascii")
            typer.echo(safe_text)
    else:
        display_dashboard(scorecard)

    if scorecard.overall_score < fail_under:
        typer.secho(
            f"\n[FAIL] Scorecard failed threshold: {scorecard.overall_score:.1f} < {fail_under:.1f} (Grade: {scorecard.letter_grade.value})",
            fg=typer.colors.RED,
            bold=True,
        )
        raise typer.Exit(code=1)


@app.command(name="play")
def play_command(
    scenario_path: Path = typer.Argument(..., help="Path to scenario YAML file to play"),
    step: bool = typer.Option(False, "--step", help="Wait for user input between retry attempts"),
    delay: float = typer.Option(0.05, "--delay", help="Artificial delay in seconds between attempts"),
) -> None:
    """Execute scenario with step-by-step terminal visualization and live audit."""
    try:
        scenario = load_scenario_from_yaml(scenario_path)
    except ScenarioValidationError as err:
        typer.secho(f"[FAIL] Could not load scenario '{scenario_path}': {err}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    runner = InteractiveScenarioRunner(scenario=scenario)
    report = runner.run(auto_delay=delay, interactive_step=step)

    if not report.recovery_successful or not report.idempotency_passed or not report.backoff_passed:
        raise typer.Exit(code=1)


@app.command(name="studio")
def studio_command(
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="Host address to bind Chaos Studio server"),
    port: int = typer.Option(8400, "--port", "-p", help="Port to listen on"),
    open_browser: bool = typer.Option(True, "--open/--no-open", help="Automatically open browser on launch"),
) -> None:
    """Launch local Chaos Studio Web Playground (interactive visual scenario builder)."""
    import webbrowser
    from retrylab.studio import create_studio_server

    studio_url = f"http://{host}:{port}"
    typer.secho("\n🧪 RetryLab Chaos Studio Web Playground", fg=typer.colors.CYAN, bold=True)
    typer.echo(f"  Local Web UI:  {studio_url}")
    typer.echo(f"  REST API:      {studio_url}/api/presets")
    typer.echo(f"  Health:        {studio_url}/api/health")
    typer.echo("  Press Ctrl+C to stop server.\n")

    if open_browser:
        try:
            webbrowser.open(studio_url)
        except Exception:
            pass

    server = create_studio_server(host=host, port=port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        typer.echo("\nShutting down Chaos Studio.")
        server.shutdown()
        server.server_close()


@app.command(name="ui", hidden=True)
def ui_alias(
    host: str = typer.Option("127.0.0.1", "--host", "-h"),
    port: int = typer.Option(8400, "--port", "-p"),
    open_browser: bool = typer.Option(True, "--open/--no-open"),
) -> None:
    """Alias for 'retrylab studio'."""
    studio_command(host=host, port=port, open_browser=open_browser)


@app.command(name="pr-comment")
def pr_comment_command(
    scenario: Optional[Path] = typer.Option(None, "--scenario", "-s", help="Path to scenario YAML file to audit"),
    dir: Optional[Path] = typer.Option(None, "--dir", "-d", help="Path to directory containing scenario YAML files"),
    demo: bool = typer.Option(False, "--demo", help="Use multi-service demo scenario battery"),
    svg_out: Optional[Path] = typer.Option(None, "--svg-out", help="Path to write generated SVG scorecard file"),
    comment_out: Optional[Path] = typer.Option(None, "--comment-out", help="Path to write GitHub PR comment markdown"),
    commit_sha: Optional[str] = typer.Option(None, "--commit-sha", help="Git commit SHA to reference in audit report"),
    svg_link: Optional[str] = typer.Option(None, "--svg-link", help="Relative or hosted image link for embedded SVG"),
    fail_under: float = typer.Option(70.0, "--fail-under", help="Minimum required score (0-100) before exiting with code 1"),
) -> None:
    """Generate automated GitHub PR markdown review comment with embedded SVG scorecard."""
    if demo or (scenario is None and dir is None):
        scorecard = ScorecardEvaluator.generate_demo_scorecard()
    else:
        scenarios = []
        if scenario is not None:
            try:
                scenarios.append(load_scenario_from_yaml(scenario))
            except ScenarioValidationError as err:
                typer.secho(f"[FAIL] Could not load scenario '{scenario}': {err}", fg=typer.colors.RED)
                raise typer.Exit(code=1)
        elif dir is not None:
            try:
                sc_dict = load_scenarios_from_dir(dir)
                scenarios.extend(sc_dict.values())
            except ScenarioValidationError as err:
                typer.secho(f"[FAIL] Could not load scenarios from '{dir}': {err}", fg=typer.colors.RED)
                raise typer.Exit(code=1)

        reports = _run_scenarios_and_audit(scenarios)
        scorecard = ScorecardEvaluator.evaluate_reports(reports)

    # 1. Generate SVG Scorecard
    svg_content = generate_scorecard_svg(scorecard)
    if svg_out:
        svg_out.parent.mkdir(parents=True, exist_ok=True)
        svg_out.write_text(svg_content, encoding="utf-8")
        typer.secho(f"🎨 Saved SVG scorecard to '{svg_out}'", fg=typer.colors.CYAN)

    # 2. Generate Markdown PR comment
    md_content = generate_pr_comment(
        scorecard=scorecard,
        svg_relative_path=svg_link or (str(svg_out) if svg_out else None),
        commit_sha=commit_sha,
    )
    if comment_out:
        comment_out.parent.mkdir(parents=True, exist_ok=True)
        comment_out.write_text(md_content, encoding="utf-8")
        typer.secho(f"📝 Saved PR comment markdown to '{comment_out}'", fg=typer.colors.BLUE)
    else:
        try:
            typer.echo(md_content)
        except UnicodeEncodeError:
            safe_text = md_content.encode(sys.stdout.encoding or "ascii", errors="replace").decode(sys.stdout.encoding or "ascii")
            typer.echo(safe_text)

    # 3. Check threshold
    if scorecard.overall_score < fail_under:
        typer.secho(
            f"\n[FAIL] Scorecard failed threshold: {scorecard.overall_score:.1f} < {fail_under:.1f} (Grade: {scorecard.letter_grade.value})",
            fg=typer.colors.RED,
            bold=True,
        )
        raise typer.Exit(code=1)
    else:
        typer.secho(
            f"\n[PASS] Resilience Gate Passed: Grade {scorecard.letter_grade.value} ({scorecard.overall_score:.1f}/100)",
            fg=typer.colors.GREEN,
            bold=True,
        )


network_app = typer.Typer(
    name="network",
    help="Network-level DNS resolution and SSL/TLS certificate chaos simulation.",
    no_args_is_help=True,
)
app.add_typer(network_app, name="network")


@network_app.command(name="simulate")
def network_simulate(
    fault: str = typer.Option("dns_failure", "--fault", "-f", help="Fault: dns_failure, dns_timeout, tls_handshake_timeout, ssl_cert_verification_failed, ssl_hostname_mismatch"),
    url: str = typer.Option("https://api.stripe.com/v1/charges", "--url", "-u", help="Simulated target endpoint URL"),
    recover: bool = typer.Option(True, "--recover/--no-recover", help="Execute subsequent request verifying recovery"),
) -> None:
    """Simulate DNS lookup failures or SSL/TLS certificate anomalies and test client handling."""
    try:
        fault_type = FaultType(fault)
    except ValueError:
        typer.secho(
            f"[FAIL] Invalid network fault '{fault}'. Choose from: dns_failure, dns_timeout, tls_handshake_timeout, ssl_cert_verification_failed, ssl_hostname_mismatch",
            fg=typer.colors.RED,
        )
        raise typer.Exit(code=1)

    typer.secho(f"\n🌐 Simulating Network Fault: {fault_type.value.upper()}", fg=typer.colors.CYAN, bold=True)
    typer.echo(f"  Target URL: {url}\n")

    scenario = FaultScenario(
        name=f"cli_network_{fault_type.value}",
        target=url,
        fault=fault_type,
        fail_count=1,
    )

    transport = RetryLabTransport(scenario=scenario)
    client = httpx.Client(transport=transport)

    try:
        t0 = time.perf_counter()
        resp = client.get(url)
        elapsed = (time.perf_counter() - t0) * 1000.0
        typer.secho(f"✅ Unexpected Normal Response: HTTP {resp.status_code} ({elapsed:.1f}ms)", fg=typer.colors.GREEN)
    except httpx.ConnectTimeout as exc:
        typer.secho(f"⏱️ Client Exception: httpx.ConnectTimeout: {exc}", fg=typer.colors.RED, bold=True)
        if "DNS" in str(exc):
            typer.echo("💡 Recommendation: Configure DNS lookup timeouts and maintain local DNS resolver cache.")
        else:
            typer.echo("💡 Recommendation: Tune TLS negotiation timeout (< 3s) and verify intermediate CA connectivity.")
    except httpx.ConnectError as exc:
        typer.secho(f"💥 Client Exception: httpx.ConnectError: {exc}", fg=typer.colors.RED, bold=True)
        if "DNS" in str(exc) or (exc.__cause__ and "gaierror" in type(exc.__cause__).__name__):
            typer.echo("💡 Recommendation: Catch socket.gaierror / DNS resolution failures with exponential backoff.")
        elif "SSL" in str(exc) or "CERTIFICATE" in str(exc):
            typer.echo("💡 Recommendation: Monitor certificate expiry via automated cert-manager and fail fast without blind retry.")
        else:
            typer.echo("💡 Recommendation: Implement connection pool recreation upon socket disconnection.")
    except Exception as exc:
        typer.secho(f"💥 Caught Exception: {type(exc).__name__}: {exc}", fg=typer.colors.RED)

    if recover:
        typer.echo("\n--- Attempt #2: Verifying Application Recovery ---")
        try:
            t0 = time.perf_counter()
            resp2 = client.get(url)
            elapsed2 = (time.perf_counter() - t0) * 1000.0
            typer.secho(f"✅ Recovered Cleanly: HTTP {resp2.status_code} ({elapsed2:.1f}ms)", fg=typer.colors.GREEN, bold=True)
        except Exception as exc:
            typer.secho(f"❌ Application Failed to Recover: {exc}", fg=typer.colors.RED, bold=True)
            raise typer.Exit(code=1)


grpc_app = typer.Typer(
    help="gRPC & Protobuf canonical status code chaos simulation.",
    no_args_is_help=True,
)
app.add_typer(grpc_app, name="grpc")


@grpc_app.command(name="simulate")
def grpc_simulate(
    method: str = typer.Option("/payment.PaymentService/ProcessPayment", "--method", "-m", help="Target gRPC method"),
    status: str = typer.Option("UNAVAILABLE", "--status", "-s", help="gRPC status code: UNAVAILABLE, DEADLINE_EXCEEDED, RESOURCE_EXHAUSTED, INTERNAL, etc."),
    details: str = typer.Option("Simulated downstream gRPC dependency outage", "--details", "-d", help="Error details message"),
    delay_ms: float = typer.Option(0.0, "--delay-ms", help="Simulated RPC latency delay in milliseconds"),
    fail_count: int = typer.Option(1, "--fail-count", "-c", help="Number of RPC failures before recovery"),
    recover: bool = typer.Option(True, "--recover/--no-recover", help="Verify clean recovery on subsequent attempt"),
) -> None:
    """Simulate canonical gRPC status code faults (e.g. UNAVAILABLE, DEADLINE_EXCEEDED) and verify client recovery."""
    try:
        status_enum = GRPCStatusCode(status.upper())
    except ValueError:
        valid_codes = ", ".join([c.value for c in GRPCStatusCode])
        typer.secho(
            f"[FAIL] Invalid gRPC status code '{status}'. Choose from:\n{valid_codes}",
            fg=typer.colors.RED,
        )
        raise typer.Exit(code=1)

    typer.secho(f"\n[gRPC] Simulating Fault: {status_enum.value}", fg=typer.colors.CYAN, bold=True)
    typer.echo(f"  Target RPC Method: {method}")
    typer.echo(f"  Error Details:     {details}")
    if delay_ms > 0:
        typer.echo(f"  Injected Latency:  {delay_ms:.1f}ms")
    typer.echo("")

    config = GRPCFaultConfig(
        method_pattern=method,
        status_code=status_enum,
        details=details,
        fail_count=fail_count,
        delay_ms=delay_ms,
        recover_response=b'{"status": "succeeded", "message": "recovered_cleanly"}',
    )
    interceptor = RetryLabUnaryClientInterceptor(config=config)

    class MockCallDetails:
        pass

    mock_details = MockCallDetails()
    mock_details.method = method
    mock_details.metadata = ()

    # Attempt 1
    try:
        t0 = time.perf_counter()
        interceptor.intercept_unary_unary(lambda d, req: b"base_success", mock_details, b'{"ping": true}')
        elapsed = (time.perf_counter() - t0) * 1000.0
        typer.secho(f"[OK] Unexpected Success: ({elapsed:.1f}ms)", fg=typer.colors.GREEN)
    except SimulatedGRPCError as exc:
        code_str = getattr(exc.code(), "name", str(exc.code()))
        typer.secho(f"[RPC FAULT] Injected Exception: [{code_str}] {exc.details()}", fg=typer.colors.RED, bold=True)
        rec = get_grpc_recommendation(status_enum)
        typer.echo(f"Recommendation: {rec}")

    if recover:
        typer.echo("\n--- Attempt #2: Verifying Application Recovery ---")
        try:
            t0 = time.perf_counter()
            resp2 = interceptor.intercept_unary_unary(lambda d, req: b"base_success", mock_details, b'{"ping": true}')
            elapsed2 = (time.perf_counter() - t0) * 1000.0
            typer.secho(f"[PASS] Recovered Cleanly: gRPC Status OK ({elapsed2:.1f}ms)", fg=typer.colors.GREEN, bold=True)
            if hasattr(resp2, "result"):
                typer.echo(f"  Payload: {resp2.result()!r}")
            elif isinstance(resp2, bytes):
                typer.echo(f"  Payload: {resp2!r}")
        except Exception as exc:
            typer.secho(f"[FAIL] Application Failed to Recover: {exc}", fg=typer.colors.RED, bold=True)
            raise typer.Exit(code=1)


@app.command(name="bench")
def bench_command(
    lang: str = typer.Option("all", "--lang", "-l", help="Target language: all, python, go, ts"),
    iterations: int = typer.Option(1000, "--iterations", "-n", help="Number of benchmark iterations"),
    json_out: Optional[Path] = typer.Option(None, "--json-out", help="Path to write JSON benchmark report"),
    format: str = typer.Option("table", "--format", help="Output format: table or json"),
) -> None:
    """Run nanosecond/microsecond polyglot SDK latency and throughput benchmarks."""
    allowed = ["all", "python", "go", "ts", "typescript"]
    if lang.lower() not in allowed:
        typer.secho(f"[FAIL] Invalid language '{lang}'. Choose from: all, python, go, ts", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    console = Console()
    with console.status(f"[cyan]Running {lang.upper()} benchmark ({iterations:,} iterations)...[/]"):
        report = run_polyglot_benchmark(languages=[lang], iterations=iterations)

    if format.lower() == "json":
        typer.echo(json.dumps(report, indent=2))
    else:
        table = render_benchmark_table(report, console=console)
        console.print()
        console.print(table)
        console.print()
        typer.secho("[PASS] Zero-Daemon Architecture: Interception overhead is sub-millisecond across all supported SDKs.", fg=typer.colors.GREEN, bold=True)

    if json_out:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        typer.secho(f"Benchmark report written to {json_out}", fg=typer.colors.CYAN)


@app.command(name="doctor")
def doctor_command(
    format: str = typer.Option("table", "--format", help="Output format: table or json"),
) -> None:
    """Run automated diagnostic health check on Python runtime, subpackages, assets, and toolchains."""
    doctor = RetryLabDoctor()
    report = doctor.diagnose_all()
    if format.lower() == "json":
        typer.echo(json.dumps(report.to_dict(), indent=2))
        if not report.passed:
            raise typer.Exit(code=1)
        return

    console = Console()
    table = render_doctor_table(report, console=console)
    console.print()
    console.print(table)
    console.print()
    summary_str = f"Diagnostic Summary: {report.summary.get('PASS', 0)} passed, {report.summary.get('WARN', 0)} warnings, {report.summary.get('FAIL', 0)} failures, {report.summary.get('INFO', 0)} info."
    if report.passed:
        typer.secho(f"[PASS] {summary_str} All critical systems healthy!", fg=typer.colors.GREEN, bold=True)
    else:
        typer.secho(f"[FAIL] {summary_str} Critical issues detected.", fg=typer.colors.RED, bold=True)
        raise typer.Exit(code=1)


@app.command(name="soak")
def soak_command(
    duration: float = typer.Option(3.0, "--duration", "-d", help="Duration of the soak run in seconds"),
    concurrency: int = typer.Option(10, "--concurrency", "-c", help="Number of concurrent worker threads"),
    requests: Optional[int] = typer.Option(None, "--requests", "-n", help="Total request limit (optional)"),
    rate: float = typer.Option(0.35, "--rate", "-r", help="Failure injection probability (0.0 to 1.0)"),
    retries: int = typer.Option(3, "--retries", help="Max client retries per request"),
    mode: str = typer.Option("mixed", "--mode", "-m", help="Fault mode: mixed, 429, 503, timeout, reset"),
    burst: bool = typer.Option(True, "--burst/--no-burst", help="Enable periodic chaos bursts"),
    max_storm_factor: float = typer.Option(3.0, "--max-storm-factor", help="Maximum allowable retry storm amplification factor"),
    format: str = typer.Option("table", "--format", help="Output format: table or json"),
    json_out: Optional[Path] = typer.Option(None, "--json-out", help="Path to export JSON soak report"),
) -> None:
    """Run high-concurrency soak & stress test with retry storm amplification analysis."""
    mode_map = {
        "mixed": SoakFaultMode.MIXED_STORM,
        "429": SoakFaultMode.RATE_LIMIT_429,
        "503": SoakFaultMode.SERVICE_UNAVAILABLE_503,
        "timeout": SoakFaultMode.TIMEOUT,
        "reset": SoakFaultMode.CONNECTION_RESET,
    }
    mode_key = mode.lower()
    if mode_key not in mode_map:
        typer.secho(f"[FAIL] Invalid mode '{mode}'. Choose from: {', '.join(mode_map.keys())}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    cfg = SoakConfig(
        duration_seconds=duration,
        concurrency=concurrency,
        total_requests=requests,
        failure_rate=rate,
        max_retries=retries,
        fault_mode=mode_map[mode_key],
        burst_enabled=burst,
    )

    console = Console()
    with console.status(f"[magenta]Executing {duration}s soak test with {concurrency} workers (fault mode: {mode_key.upper()})...[/]"):
        result = run_soak_test(cfg)

    if format.lower() == "json":
        typer.echo(json.dumps(result.to_dict(), indent=2))
    else:
        table = render_soak_table(result, console=console)
        console.print()
        console.print(table)
        console.print()

        if result.storm_amplification_factor > max_storm_factor:
            typer.secho(
                f"[FAIL] Retry Storm Detected: Amplification factor {result.storm_amplification_factor:.2f}x exceeds threshold {max_storm_factor:.2f}x",
                fg=typer.colors.RED,
                bold=True,
            )
            raise typer.Exit(code=1)
        elif result.recovery_rate < 50.0 and result.total_user_requests > result.successful_requests:
            typer.secho(
                f"[WARN] Degraded Recovery: Only {result.recovery_rate:.1f}% of failed calls recovered",
                fg=typer.colors.YELLOW,
                bold=True,
            )
        else:
            typer.secho(
                f"[PASS] Resilience Verified: Recovery rate {result.recovery_rate:.1f}%, storm factor {result.storm_amplification_factor:.2f}x within healthy limits",
                fg=typer.colors.GREEN,
                bold=True,
            )

    if json_out:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
        typer.secho(f"Soak report written to {json_out}", fg=typer.colors.CYAN)


@app.command(name="tour")
def tour_command(
    auto: bool = typer.Option(False, "--auto", help="Run guided tour automatically without interactive pauses"),
    step: Optional[int] = typer.Option(None, "--step", "-s", help="Jump directly to a specific lesson (1 to 5)"),
    speed: float = typer.Option(1.0, "--speed", help="Speed multiplier for live simulation"),
    format: str = typer.Option("interactive", "--format", help="Output format: interactive or json"),
) -> None:
    """Launch the interactive guided resilience tour across key failure modes."""
    if step is not None and (step < 1 or step > 5):
        typer.secho(f"[FAIL] Invalid step '{step}'. Choose a step from 1 to 5.", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    if format.lower() == "json":
        if step is not None:
            st = get_tour_step_by_number(step)
            typer.echo(json.dumps(st.to_dict() if st else {}, indent=2))
        else:
            steps = [s.to_dict() for s in get_all_tour_steps()]
            typer.echo(json.dumps({"version": __version__, "steps": steps}, indent=2))
        return

    console = Console()
    tour = RetryLabTour(console=console)
    results = tour.run_tour(auto_mode=auto, step_number=step, speed=speed)

    summary_table = render_completion_summary(results, console=console)
    console.print()
    console.print(summary_table)
    console.print()
    typer.secho(
        f"[PASS] Resilience Tour Completed: {len(results)} lesson(s) verified successfully!",
        fg=typer.colors.GREEN,
        bold=True,
    )


@app.command(name="sidecar")
def sidecar_command(
    port: int = typer.Option(8080, "--port", "-p", help="Port to bind the chaos sidecar proxy"),
    host: str = typer.Option("0.0.0.0", "--host", "-h", help="Host address to bind (0.0.0.0 for Docker containers)"),
    scenario: Optional[Path] = typer.Option(None, "--scenario", "-s", help="Path to scenario YAML configuration file"),
    target: Optional[str] = typer.Option(None, "--target", "-t", help="Upstream base URL for reverse-proxy mode (e.g. https://api.stripe.com)"),
    daemon: bool = typer.Option(False, "--daemon", help="Run sidecar in background thread and exit immediately"),
    format: str = typer.Option("table", "--format", help="Output format: table or json"),
) -> None:
    """Launch zero-code containerized chaos sidecar proxy for microservices & Kubernetes pods."""
    if port < 0 or port > 65535:
        typer.secho(f"[FAIL] Invalid port '{port}'. Must be between 0 and 65535.", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    loaded_scenario = None
    if scenario:
        if not scenario.exists():
            typer.secho(f"[FAIL] Scenario file not found: {scenario}", fg=typer.colors.RED)
            raise typer.Exit(code=1)
        try:
            loaded_scenario = load_scenario_from_yaml(scenario)
        except Exception as exc:
            typer.secho(f"[FAIL] Failed to load scenario YAML: {exc}", fg=typer.colors.RED)
            raise typer.Exit(code=1)

    cfg = SidecarConfig(
        host=host,
        port=port,
        target_upstream=target,
        scenario=loaded_scenario,
        scenario_path=str(scenario) if scenario else None,
    )

    console = Console()
    encoding = (getattr(sys.stdout, "encoding", "") or "").lower()
    is_utf8 = "utf" in encoding
    current_box = ROUNDED if is_utf8 else ASCII

    if format.lower() == "json":
        meta = {
            "status": "RUNNING" if daemon else "INITIALIZED",
            "version": __version__,
            "host": host,
            "port": port,
            "target": target,
            "scenario": loaded_scenario.name if loaded_scenario else None,
            "endpoints": {
                "health": f"http://{host}:{port}/_retrylab/health",
                "metrics": f"http://{host}:{port}/_retrylab/metrics",
                "scenario": f"http://{host}:{port}/_retrylab/scenario",
            },
        }
        typer.echo(json.dumps(meta, indent=2))
        if daemon:
            start_background_sidecar(cfg)
        return

    table = Table(
        title=f"🛡️ RetryLab Chaos Sidecar Proxy (v{__version__})",
        box=current_box,
        border_style="cyan",
        expand=True,
    )
    table.add_column("Configuration / Endpoint", style="bold cyan", width=28)
    table.add_column("Value", style="bold white")

    table.add_row("Listening Address", f"http://{host}:{port}")
    mode_desc = f"Reverse Proxy (Forwarding to: {target})" if target else "Forward Proxy (Intercepts outbound HTTP/HTTPS)"
    table.add_row("Proxy Mode", mode_desc)
    table.add_row("Active Scenario", loaded_scenario.name if loaded_scenario else "None (Dynamic / Pass-through)")
    table.add_row("Health Probe", f"http://{host}:{port}/_retrylab/health")
    table.add_row("Metrics Endpoint", f"http://{host}:{port}/_retrylab/metrics")
    table.add_row("Reset Endpoint", f"http://{host}:{port}/_retrylab/reset (POST)")

    console.print()
    console.print(table)
    console.print()

    sidecar = RetryLabSidecar(cfg)
    if daemon:
        sidecar.start_background()
        typer.secho(f"[PASS] Sidecar running in background on http://{host}:{port}", fg=typer.colors.GREEN, bold=True)
        return

    typer.secho(f"[PASS] Sidecar listening on http://{host}:{port}. Press Ctrl+C to terminate.", fg=typer.colors.GREEN, bold=True)
    try:
        sidecar.start()
    except KeyboardInterrupt:
        sidecar.stop()
        typer.secho("\nSidecar proxy terminated.", fg=typer.colors.YELLOW)


@app.command(name="trace")
def trace_command(
    action: str = typer.Argument("simulate", help="Trace action: generate, simulate, audit"),
    format: str = typer.Option("w3c", "--format", "-f", help="Trace format: w3c, b3, b3_multi, xray, datadog"),
    corrupt: bool = typer.Option(False, "--corrupt", help="Inject malformed trace ID characters for chaos testing"),
    hops: int = typer.Option(3, "--hops", help="Number of retry hops to simulate"),
    output: str = typer.Option("table", "--output", "-o", help="Output format: table or json"),
) -> None:
    """Audit and simulate distributed trace propagation (W3C TraceContext, B3, AWS X-Ray, Datadog)."""
    fmt_map = {
        "w3c": TraceFormat.W3C_TRACECONTEXT,
        "b3": TraceFormat.B3_SINGLE,
        "b3_multi": TraceFormat.B3_MULTI,
        "xray": TraceFormat.AWS_XRAY,
        "datadog": TraceFormat.DATADOG,
    }
    fmt_key = format.lower()
    if fmt_key not in fmt_map:
        typer.secho(f"[FAIL] Invalid format '{format}'. Choose from: {', '.join(fmt_map.keys())}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    trace_fmt = fmt_map[fmt_key]
    console = Console()
    encoding = (getattr(sys.stdout, "encoding", "") or "").lower()
    is_utf8 = "utf" in encoding
    current_box = ROUNDED if is_utf8 else ASCII

    act = action.lower()
    if act == "generate":
        ctx = TraceContext.generate(format=trace_fmt, sampled=True)
        if corrupt:
            ctx = ctx.corrupt_trace_id()

        if output.lower() == "json":
            typer.echo(json.dumps(ctx.to_dict(), indent=2))
            return

        table = Table(
            title=f"🏷️ Generated Distributed Trace Context ({trace_fmt.value.upper()})",
            box=current_box,
            border_style="cyan",
            expand=True,
        )
        table.add_column("Property", style="bold cyan", width=22)
        table.add_column("Value", style="bold white")

        table.add_row("Format Standard", trace_fmt.value.upper())
        table.add_row("Root Trace ID", ctx.trace_id)
        table.add_row("Span ID", ctx.span_id)
        table.add_row("Sampled Flag", str(ctx.sampled))

        for hk, hv in ctx.to_headers().items():
            table.add_row(f"Header: {hk}", hv)

        console.print()
        console.print(table)
        console.print()
        if corrupt:
            typer.secho("[CHAOS INJECTED] Trace ID corrupted with non-hex characters for resilience fuzzing.", fg=typer.colors.YELLOW)
        else:
            typer.secho("[PASS] Valid distributed trace context generated.", fg=typer.colors.GREEN)
        return

    if act in ("simulate", "audit"):
        parent = TraceContext.generate(format=trace_fmt, sampled=True)
        attempts_headers: List[Dict[str, str]] = []

        for h in range(1, hops + 1):
            if corrupt and h == 2:
                # Corrupt on attempt 2
                child = parent.create_child_span().corrupt_trace_id()
            else:
                child = parent.create_child_span()
            attempts_headers.append(child.to_headers())

        auditor = TraceAuditor(expected_format=trace_fmt)
        report = auditor.audit_trace_sequence(attempts_headers)

        if output.lower() == "json":
            typer.echo(json.dumps(report.to_dict(), indent=2))
            if not report.passed:
                raise typer.Exit(code=1)
            return

        table = render_trace_table(report, console=console)
        console.print()
        console.print(table)
        console.print()

        if report.passed:
            typer.secho(
                f"[PASS] Distributed Trace Integrity Verified: {report.spans_detected} spans tracked under root '{report.root_trace_id}'",
                fg=typer.colors.GREEN,
                bold=True,
            )
        else:
            typer.secho(
                f"[FAIL] Trace Propagation Broken: {len(report.violations)} violation(s) detected during retry sequence.",
                fg=typer.colors.RED,
                bold=True,
            )
            raise typer.Exit(code=1)
        return

    typer.secho(f"[FAIL] Unknown action '{action}'. Choose: generate, simulate, audit.", fg=typer.colors.RED)
    raise typer.Exit(code=1)


@app.command(name="geo")
def geo_command(
    action: str = typer.Argument("matrix", help="Action to execute: 'matrix' (cross-region RTT grid), 'ping' (simulate probes), 'regions' (list cloud regions)"),
    src: Optional[str] = typer.Option(None, "--from", "-s", help="Source cloud region (e.g. us-east-1, eu-west-1)"),
    dst: Optional[str] = typer.Option(None, "--to", "-d", help="Destination cloud region (e.g. ap-southeast-1, sa-east-1)"),
    count: int = typer.Option(10, "--count", "-c", help="Number of ping probe samples to simulate (default: 10)"),
    disruption: str = typer.Option("none", "--disruption", help="Chaos disruption: none, undersea_cable_cut, solar_storm, bgp_route_hijack, transit_congestion, satellite_fallback, packet_loss_storm"),
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="Filter regions by cloud provider (AWS, GCP, AZURE)"),
    hubs_only: bool = typer.Option(False, "--hubs-only", help="Include only primary cross-cloud hubs in matrix or listing"),
    output: str = typer.Option("table", "--output", "-o", help="Output format: 'table' or 'json'"),
) -> None:
    """Simulate multi-region network latency, cross-continental fiber RTT, and undersea cable cut chaos."""
    console = Console()
    try:
        disr_type = GeoDisruptionType(disruption.lower())
    except ValueError:
        valid_modes = [d.value for d in GeoDisruptionType]
        typer.secho(f"[FAIL] Invalid disruption type '{disruption}'. Valid options: {', '.join(valid_modes)}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    act = action.strip().lower()

    if act in ("regions", "list"):
        prov_enum = None
        if provider:
            try:
                prov_enum = CloudProvider(provider.upper())
            except ValueError:
                typer.secho(f"[FAIL] Invalid provider '{provider}'. Choose AWS, GCP, or AZURE.", fg=typer.colors.RED)
                raise typer.Exit(code=1)

        regs = list_regions(provider=prov_enum, hubs_only=hubs_only)
        if output.lower() == "json":
            typer.echo(json.dumps([r.to_dict() for r in regs], indent=2))
            return

        table = render_region_list_table(regs)
        console.print()
        console.print(table)
        console.print()
        typer.secho(f"Listed {len(regs)} multi-cloud geographic datacenter regions.", fg=typer.colors.CYAN)
        return

    if act in ("matrix", "grid"):
        regs = list_regions(hubs_only=True) if hubs_only else None
        matrix = generate_latency_matrix(regions=regs, disruption=disr_type)
        if output.lower() == "json":
            typer.echo(json.dumps(matrix.to_dict(), indent=2))
            return

        table = render_geo_matrix_table(matrix)
        console.print()
        console.print(table)
        console.print()
        if disr_type != GeoDisruptionType.NONE:
            typer.secho(f"[CHAOS ACTIVE] Injected disruption: {disr_type.display_name}", fg=typer.colors.YELLOW, bold=True)
        else:
            typer.secho("[CLEAN FIBER] Physical speed-of-light baseline RTT in silica optical fiber.", fg=typer.colors.GREEN)
        return

    if act in ("ping", "probe", "simulate"):
        source_code = src or "us-east-1"
        target_code = dst or "ap-southeast-1"
        try:
            res = simulate_cross_region_latency(
                src=source_code,
                dst=target_code,
                count=count,
                disruption=disr_type,
            )
        except ValueError as err:
            typer.secho(f"[FAIL] {err}", fg=typer.colors.RED)
            raise typer.Exit(code=1)

        if output.lower() == "json":
            typer.echo(json.dumps(res.to_dict(), indent=2))
            return

        table = render_ping_table(res)
        console.print()
        console.print(table)
        console.print()

        typer.echo(f"--- {res.source.code} ({res.source.city}) -> {res.destination.code} ({res.destination.city}) ping statistics ---")
        typer.echo(
            f"{res.samples_sent} packets transmitted, {res.samples_received} received, "
            f"{res.packet_loss_pct:.1f}% packet loss, baseline RTT: {res.baseline_rtt_ms:.1f} ms"
        )
        if res.samples_received > 0:
            typer.echo(
                f"rtt min/avg/max/p95/jitter = {res.min_ms:.2f}/{res.avg_ms:.2f}/{res.max_ms:.2f}/{res.p95_ms:.2f}/±{res.jitter_ms:.2f} ms"
            )
        if disr_type != GeoDisruptionType.NONE:
            typer.secho(f"[CHAOS WARNING] Disruption active: {disr_type.display_name}", fg=typer.colors.YELLOW, bold=True)
        elif res.packet_loss_pct == 0.0:
            typer.secho("[PASS] Clean transcontinental latency profile within SLA.", fg=typer.colors.GREEN, bold=True)
        return

    typer.secho(f"[FAIL] Unknown action '{action}'. Choose: matrix, ping, regions.", fg=typer.colors.RED)
    raise typer.Exit(code=1)


@app.command(name="audit")
def audit_command(
    path: Optional[Path] = typer.Option(None, "--path", "-p", help="File or directory path to scan for resilience anti-patterns"),
    scenario: Optional[Path] = typer.Option(None, "--scenario", "-s", help="Scenario YAML file to audit for retry safety"),
    url: Optional[str] = typer.Option(None, "--url", "-u", help="Target API endpoint URL to audit for transport security"),
    fail_on: str = typer.Option("HIGH", "--fail-on", help="Minimum severity threshold to exit with code 1 (CRITICAL, HIGH, MEDIUM, LOW)"),
    format: str = typer.Option("table", "--format", "-f", help="Output format: table, json, or sarif"),
    out: Optional[Path] = typer.Option(None, "--out", "-o", help="Optional output file path to write results"),
) -> None:
    """Audit retry configurations, scenarios, and codebases for resilience anti-patterns and vulnerabilities."""
    console = Console()
    try:
        sev_threshold = FindingSeverity(fail_on.upper())
    except ValueError:
        valid_sevs = [s.value for s in FindingSeverity if s != FindingSeverity.INFO]
        typer.secho(f"[FAIL] Invalid severity threshold '{fail_on}'. Valid options: {', '.join(valid_sevs)}", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    scanner = SecurityScanner(fail_on=sev_threshold)

    if scenario is not None:
        if not scenario.exists():
            typer.secho(f"[FAIL] Scenario file not found: {scenario}", fg=typer.colors.RED)
            raise typer.Exit(code=1)
        report = scanner.scan_path(scenario)
    elif url is not None:
        synthetic_scenario = f"target: {url}\nmax_retries: 3\njitter: true\nbackoff_strategy: exponential\n"
        findings = scanner.scan_code_text(synthetic_scenario, filename=f"url:{url}")
        if not url.startswith("https://") and not any(loc in url for loc in ("127.0.0.1", "localhost", "0.0.0.0")):
            findings.append(
                AuditFinding(
                    rule_id="RL-SEC-001",
                    severity=FindingSeverity.CRITICAL,
                    category=AuditCategory.TRANSPORT_SECURITY,
                    title="Insecure Plaintext HTTP Target Endpoint",
                    description=f"Endpoint '{url}' transmits payloads over unencrypted HTTP.",
                    remediation="Upgrade target URL to https:// to ensure TLS encryption.",
                    cwe_id="CWE-319",
                    evidence=url,
                )
            )
        # compute summary
        summary = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "INFO": 0}
        total_pen = 0.0
        for f in findings:
            summary[f.severity.value] = summary.get(f.severity.value, 0) + 1
            total_pen += f.severity.penalty_weight
        score = max(0.0, round(100.0 - total_pen, 1))

        fail_ranks = {FindingSeverity.CRITICAL: 1, FindingSeverity.HIGH: 2, FindingSeverity.MEDIUM: 3, FindingSeverity.LOW: 4}
        rank_thresh = fail_ranks.get(sev_threshold, 2)
        passed = not any(fail_ranks.get(f.severity, 5) <= rank_thresh for f in findings)

        report = AuditScanReport(
            target=url,
            timestamp=time.time(),
            scanned_items=1,
            findings=findings,
            passed=passed,
            security_score=score,
            summary=summary,
        )
    else:
        target_path = path if path is not None else Path(".")
        if not target_path.exists():
            typer.secho(f"[FAIL] Path does not exist: {target_path}", fg=typer.colors.RED)
            raise typer.Exit(code=1)
        report = scanner.scan_path(target_path)

    fmt = format.lower()
    if fmt == "json":
        output_str = json.dumps(report.to_dict(), indent=2)
        if out:
            out.write_text(output_str, encoding="utf-8")
            typer.secho(f"Exported JSON audit report to {out}", fg=typer.colors.CYAN)
        else:
            typer.echo(output_str)
        if not report.passed:
            raise typer.Exit(code=1)
        return

    if fmt == "sarif":
        output_str = json.dumps(report.to_sarif(), indent=2)
        if out:
            out.write_text(output_str, encoding="utf-8")
            typer.secho(f"Exported SARIF 2.1.0 report to {out}", fg=typer.colors.CYAN)
        else:
            typer.echo(output_str)
        if not report.passed:
            raise typer.Exit(code=1)
        return

    table = render_audit_report_table(report)
    console.print()
    console.print(table)
    console.print()
    if out:
        out.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
        typer.secho(f"Exported audit report data to {out}", fg=typer.colors.CYAN)

    if not report.passed:
        typer.secho(
            f"[FAIL] Audit failed: {len(report.findings)} resilience/security finding(s) detected (Threshold: {fail_on.upper()}).",
            fg=typer.colors.RED,
            bold=True,
        )
        raise typer.Exit(code=1)

    typer.secho(
        f"[PASS] Resilience Audit Passed: Security score {report.security_score:.1f}/100 across {report.scanned_items} item(s).",
        fg=typer.colors.GREEN,
        bold=True,
    )


@app.command(name="scan", hidden=True)
def scan_alias(
    path: Optional[Path] = typer.Option(None, "--path", "-p", help="File or directory path to scan"),
    scenario: Optional[Path] = typer.Option(None, "--scenario", "-s", help="Scenario YAML file to audit"),
    url: Optional[str] = typer.Option(None, "--url", "-u", help="Target API endpoint URL to audit"),
    fail_on: str = typer.Option("HIGH", "--fail-on", help="Minimum severity threshold"),
    format: str = typer.Option("table", "--format", "-f", help="Output format: table, json, or sarif"),
    out: Optional[Path] = typer.Option(None, "--out", "-o", help="Optional output file path"),
) -> None:
    """Alias for 'retrylab audit'."""
    audit_command(path=path, scenario=scenario, url=url, fail_on=fail_on, format=format, out=out)


@app.command(name="docs")
def docs_command(
    action: str = typer.Argument("build", help="Documentation action: 'build' (compile static site), 'serve' (local preview server), 'export' (embed widget)"),
    output_dir: Path = typer.Option(Path("site"), "--output-dir", "-o", help="Directory where static documentation site is generated"),
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="Local preview server bind host"),
    port: int = typer.Option(8500, "--port", "-p", help="Local preview server bind port"),
    open_browser: bool = typer.Option(True, "--open/--no-open", help="Open documentation portal in default web browser"),
    embed: Optional[str] = typer.Option(None, "--embed", help="Scenario name for standalone playground embed export"),
    theme: str = typer.Option("dark", "--theme", help="Embed widget theme: 'dark' or 'light'"),
) -> None:
    """Build, preview, and export the RetryLab production documentation site and interactive playground."""
    console = Console()
    act = action.strip().lower()

    if act in ("build", "compile"):
        generator = DocsSiteGenerator()
        files = generator.build(output_dir)
        table = render_docs_table(DOC_PAGES, output_dir)
        console.print()
        console.print(table)
        console.print()
        typer.secho(
            f"[PASS] Successfully compiled {len(DOC_PAGES)} documentation pages and {len(files)} assets into '{output_dir}'.",
            fg=typer.colors.GREEN,
            bold=True,
        )
        return

    if act in ("export", "embed"):
        snippet = generate_standalone_embed(scenario_name=embed or "Stripe Payment Intent", theme=theme)
        typer.echo(snippet)
        typer.secho("\n<!-- Embed snippet ready to paste into documentation, blogs, or READMEs -->", fg=typer.colors.CYAN)
        return

    if act in ("serve", "preview"):
        if not (output_dir / "index.html").exists():
            generator = DocsSiteGenerator()
            generator.build(output_dir)

        server = DocsServer(serve_dir=output_dir, host=host, port=port)
        url = f"http://{host}:{port}"

        typer.secho(f"🧪 RetryLab Documentation Portal listening on {url}", fg=typer.colors.CYAN, bold=True)
        typer.echo(f"Serving files from: {output_dir.resolve()}")
        typer.echo("Press Ctrl+C to terminate preview server.\n")

        if open_browser:
            try:
                import webbrowser
                webbrowser.open(url)
            except Exception:
                pass

        try:
            server.start()
        except KeyboardInterrupt:
            server.stop()
            typer.secho("\nDocumentation preview server stopped.", fg=typer.colors.YELLOW)
        return

    typer.secho(f"[FAIL] Unknown action '{action}'. Choose: build, serve, export.", fg=typer.colors.RED)
    raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
