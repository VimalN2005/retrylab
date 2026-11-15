# 📜 RetryLab Changelog

All notable changes to the RetryLab project are documented in this file.
The project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) and [Conventional Commits](https://www.conventionalcommits.org/).

---

## [1.0.0] - 2026-11-30 — General Availability (GA) Production Release 🏆

**RetryLab v1.0.0** marks the culmination of the 30-day intensive November engineering sprint, establishing a complete, production-grade, local-first API reliability testing and chaos engineering toolkit across **Python, Go, and TypeScript**.

### 🌟 Milestone Achievements
- **30-Day Engineering Sprint Completed:** 90+ Conventional Commits delivering a zero-daemon in-process chaos architecture.
- **Polyglot Ecosystem:** High-performance native interceptors for Python (HTTPX/Requests), Go (`http.RoundTripper`), and TypeScript/Node.js (`fetch`/`axios`).
- **Comprehensive Automated Test Matrix:** **337+ automated tests** running in CI across Ubuntu, macOS, and Windows on Python 3.10–3.14, Go 1.22+, and Node.js 22+.
- **Zero-Daemon Overhead:** Nanosecond-to-microsecond interception overhead with 0 MB memory footprint and zero external proxy sockets.

---

### 📦 Sprint Chronicles by Phase

#### Phase 1: Foundation & Core Matrix (Days 1–7)
- **Day 1:** Sync & Async HTTPX transport interceptors (`RetryLabTransport`, `AsyncRetryLabTransport`).
- **Day 2:** Dynamic latency injection with Gaussian, Pareto, and Uniform jitter distributions.
- **Day 3:** Cryptographic Idempotency Auditor (`IdempotencyAuditor`) with SHA-256 payload hashing.
- **Day 4:** Declarative YAML scenario loader with strict Pydantic v2 schema validation.
- **Day 5:** `pytest-retrylab` zero-config test plugin and Pytest fixtures (`retrylab_fault`).
- **Day 6:** Sensitive data security redactor for authorization headers, API keys, and CVVs.
- **Day 7:** Real-time schema drift detector (`SchemaDriftDetector`) with backward compatibility assertions.

#### Phase 2: Advanced Chaos & Webhooks (Days 8–14)
- **Day 8:** Zero-daemon HTTP/HTTPS forward & reverse proxy (`retrylab proxy`).
- **Day 9:** In-memory deterministic audit & resilience compliance report generator.
- **Day 10:** Multi-step deterministic failure sequences and stateful fault progression.
- **Day 11:** Historical session fixture recorder and offline replay engine.
- **Day 12:** CI pipeline reliability gate (`retrylab gate`) with pass/fail score thresholds.
- **Day 13:** Inbound webhook chaos engine with HMAC-SHA256 signature verification (Stripe, GitHub).
- **Day 14:** Webhook forwarding proxy, listener server, and replay dispatcher.

#### Phase 3: Developer Experience & Multi-Language SDKs (Days 15–21)
- **Day 15:** Server-Sent Events (SSE) & LLM stream interruption generator (OpenAI/Anthropic).
- **Day 16:** Low-level TCP socket fault simulator (abrupt resets, partial writes, TLS timeouts).
- **Day 17:** Native Go SDK (`github.com/VimalN2005/retrylab/sdk/go`) with nanosecond `RoundTripper`.
- **Day 18:** Native TypeScript / Node.js SDK (`@retrylab/retrylab`) with Fetch & Axios interceptors.
- **Day 19:** Interactive Terminal TUI Dashboard (`retrylab dashboard`) and Automated Scorecards (`retrylab scorecard`).
- **Day 20:** gRPC status code chaos & unary client interceptor (`retrylab grpc simulate`).
- **Day 21:** Major Milestone Release `v0.3.0-alpha.1` + `retrylab system` architecture inspector.

#### Phase 4: Launch, Ecosystem & Production Hardening (Days 22–30)
- **Day 22:** PEP 561 typed package distribution (`retrylab/py.typed`), `MANIFEST.in`, and automated diagnostic doctor (`retrylab doctor`).
- **Day 23:** High-concurrency end-to-end soak & stress testing engine (`retrylab soak`) with Retry Storm Amplification Factor validation ($A < 1.30\times$).
- **Day 24:** Interactive Guided Resilience Tour (`retrylab tour`) featuring 5 interactive onboarding lessons.
- **Day 25:** Containerized zero-code Docker Chaos Sidecar (`retrylab sidecar`) with forward/reverse proxy and Prometheus metrics.
- **Day 26:** Distributed trace header propagation engine (`retrylab trace`) supporting W3C TraceContext, B3, AWS X-Ray, and Datadog.
- **Day 27:** Multi-cloud region latency matrix & geo-jitter chaos modeler (`retrylab geo`) with undersea fiber cable cuts.
- **Day 28:** Zero-day resilience and security hardening scanner (`retrylab audit`) with OASIS SARIF v2.1.0 GitHub Security tab export.
- **Day 29:** Production documentation portal generator and interactive playground embed widget (`retrylab docs`).
- **Day 30:** Grand Finale Production Release `v1.0.0` GA, multi-platform CI/CD release automation, and 90-commit milestone achievement.

---

## [0.3.0-alpha.1] - 2026-11-21
- Added gRPC status code simulation and Protobuf interceptor.
- Added Terminal TUI Scorecard and Chaos Studio Web Playground.
- Added Microsecond Polyglot Benchmarks.

## [0.2.0-alpha.1] - 2026-11-14
- Released native Go and TypeScript SDKs.
- Added Inbound Webhook chaos and HMAC-SHA256 signature auditing.
- Added SSE streaming chunk drop and stall simulation.

## [0.1.0-alpha.1] - 2026-11-07
- Initial release with core HTTPX transports, Requests adapter, and Idempotency Auditor.
