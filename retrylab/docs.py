"""
RetryLab Production Documentation Site & Interactive Playground Embed Engine (retrylab.docs).

Generates self-contained, responsive, multi-page static documentation portals
with polyglot code switchers (Python, Go, TypeScript), interactive in-browser
chaos simulation playground widgets, search index, and local HTTP preview server.
"""

from __future__ import annotations

import html
import json
import os
from dataclasses import asdict, dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    from rich.box import ROUNDED
    from rich.table import Table
except ImportError:  # pragma: no cover
    Table = Any  # type: ignore
    ROUNDED = None  # type: ignore


@dataclass
class DocPage:
    """Documentation page metadata and content representation."""
    slug: str
    title: str
    category: str
    description: str
    content_html: str
    order: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "slug": self.slug,
            "title": self.title,
            "category": self.category,
            "description": self.description,
            "order": self.order,
        }


# ==============================================================================
# CSS & JavaScript Assets for Production Documentation Portal
# ==============================================================================

DOCS_CSS = """
:root {
  --bg: #090d16;
  --bg-card: rgba(18, 26, 43, 0.75);
  --bg-card-hover: rgba(28, 40, 65, 0.85);
  --border: rgba(255, 255, 255, 0.1);
  --text: #f0f4fc;
  --text-muted: #8b9bb4;
  --primary: #38bdf8;
  --primary-glow: rgba(56, 189, 248, 0.25);
  --accent: #a855f7;
  --success: #10b981;
  --warning: #f59e0b;
  --danger: #ef4444;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}

* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  background-color: var(--bg);
  color: var(--text);
  line-height: 1.6;
  min-height: 100vh;
}

header {
  position: sticky;
  top: 0;
  z-index: 50;
  backdrop-filter: blur(12px);
  background: rgba(9, 13, 22, 0.85);
  border-bottom: 1px solid var(--border);
  padding: 0.85rem 2rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.logo {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  font-size: 1.3rem;
  font-weight: 700;
  color: var(--text);
  text-decoration: none;
}
.logo-badge {
  font-size: 0.72rem;
  padding: 0.15rem 0.5rem;
  border-radius: 9999px;
  background: rgba(56, 189, 248, 0.15);
  color: var(--primary);
  border: 1px solid var(--primary-glow);
}

.nav-links {
  display: flex;
  gap: 1.5rem;
  align-items: center;
}
.nav-links a {
  color: var(--text-muted);
  text-decoration: none;
  font-weight: 500;
  font-size: 0.95rem;
  transition: color 0.15s;
}
.nav-links a:hover, .nav-links a.active {
  color: var(--primary);
}

.layout {
  display: flex;
  max-width: 1440px;
  margin: 0 auto;
}

aside.sidebar {
  width: 280px;
  height: calc(100vh - 65px);
  position: sticky;
  top: 65px;
  overflow-y: auto;
  border-right: 1px solid var(--border);
  padding: 1.5rem 1rem;
}

.sidebar-category {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--text-muted);
  margin: 1.25rem 0 0.5rem 0.5rem;
  font-weight: 700;
}
.sidebar-link {
  display: block;
  padding: 0.45rem 0.75rem;
  color: var(--text-muted);
  text-decoration: none;
  border-radius: 6px;
  font-size: 0.9rem;
  transition: all 0.15s;
}
.sidebar-link:hover {
  background: var(--bg-card);
  color: var(--text);
}
.sidebar-link.active {
  background: rgba(56, 189, 248, 0.12);
  color: var(--primary);
  font-weight: 600;
}

main.content {
  flex: 1;
  padding: 2.5rem 3.5rem;
  max-width: 960px;
}

h1 { font-size: 2.4rem; margin-bottom: 0.8rem; font-weight: 800; }
h2 { font-size: 1.7rem; margin: 2rem 0 1rem 0; border-bottom: 1px solid var(--border); padding-bottom: 0.4rem; }
h3 { font-size: 1.25rem; margin: 1.5rem 0 0.75rem 0; }
p { margin-bottom: 1.2rem; color: #cbd5e1; font-size: 1.05rem; }

pre {
  background: #0d131f;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 1.2rem;
  overflow-x: auto;
  margin: 1.2rem 0;
  font-family: var(--font-mono);
  font-size: 0.92rem;
}
code {
  font-family: var(--font-mono);
  background: rgba(255, 255, 255, 0.08);
  padding: 0.15rem 0.4rem;
  border-radius: 4px;
  font-size: 0.9em;
}

.callout {
  border-left: 4px solid var(--primary);
  background: rgba(56, 189, 248, 0.08);
  padding: 1rem 1.25rem;
  border-radius: 0 8px 8px 0;
  margin: 1.5rem 0;
}
.callout.warning {
  border-left-color: var(--warning);
  background: rgba(245, 158, 11, 0.08);
}

.tabs {
  margin: 1.5rem 0;
  border: 1px solid var(--border);
  border-radius: 8px;
  overflow: hidden;
  background: #0d131f;
}
.tab-headers {
  display: flex;
  background: rgba(255, 255, 255, 0.04);
  border-bottom: 1px solid var(--border);
}
.tab-btn {
  padding: 0.6rem 1.2rem;
  background: none;
  border: none;
  color: var(--text-muted);
  cursor: pointer;
  font-weight: 600;
  font-size: 0.88rem;
  border-right: 1px solid var(--border);
}
.tab-btn.active {
  background: #0d131f;
  color: var(--primary);
}
.tab-content {
  display: none;
  padding: 1rem;
}
.tab-content.active {
  display: block;
}

/* Playground Widget */
.playground-box {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 1.5rem;
  margin: 2rem 0;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.35);
}
.playground-controls {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 1rem;
  margin-bottom: 1.25rem;
}
.form-group label {
  display: block;
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text-muted);
  margin-bottom: 0.35rem;
  text-transform: uppercase;
}
.form-group select, .form-group input {
  width: 100%;
  padding: 0.55rem 0.75rem;
  background: #0d131f;
  border: 1px solid var(--border);
  border-radius: 6px;
  color: var(--text);
  font-family: inherit;
}
.sim-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  background: linear-gradient(135deg, #0284c7, #38bdf8);
  color: #fff;
  font-weight: 700;
  border: none;
  border-radius: 6px;
  padding: 0.75rem 1.5rem;
  cursor: pointer;
  font-size: 0.95rem;
  transition: opacity 0.2s;
}
.sim-btn:hover { opacity: 0.9; }

.timeline {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin-top: 1.25rem;
}
.timeline-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.65rem 1rem;
  background: #0d131f;
  border: 1px solid var(--border);
  border-radius: 6px;
  font-family: var(--font-mono);
  font-size: 0.88rem;
}
"""

DOCS_JS = """
function initTabs() {
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const container = btn.closest('.tabs');
      container.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      container.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
      btn.classList.add('active');
      const target = container.querySelector('#' + btn.dataset.tab);
      if (target) target.classList.add('active');
    });
  });
}

function runChaosSimulation() {
  const fault = document.getElementById('sim-fault').value;
  const attempts = parseInt(document.getElementById('sim-retries').value) || 3;
  const timeline = document.getElementById('sim-timeline');
  timeline.innerHTML = '';

  let curr = 1;
  const timer = setInterval(() => {
    if (curr >= attempts) {
      clearInterval(timer);
      appendTimelineItem(curr, 200, "OK - Recovered successfully with Idempotency Key", "success");
      return;
    }

    if (fault === "429") {
      appendTimelineItem(curr, 429, "Too Many Requests - Rate Limit Exceeded (Retry-After: 0.4s)", "warning");
    } else if (fault === "503") {
      appendTimelineItem(curr, 503, "Service Unavailable - Gateway Overload", "danger");
    } else if (fault === "timeout") {
      appendTimelineItem(curr, "TIMEOUT", "Simulated Read Timeout (2000ms deadline exceeded)", "danger");
    }
    curr++;
  }, 450);
}

function appendTimelineItem(attempt, status, msg, badge) {
  const timeline = document.getElementById('sim-timeline');
  const div = document.createElement('div');
  div.className = 'timeline-item';
  const colorMap = { success: '#10b981', warning: '#f59e0b', danger: '#ef4444' };
  div.innerHTML = `
    <span><strong>Attempt #${attempt}:</strong> ${msg}</span>
    <span style="background: ${colorMap[badge] || '#38bdf8'}; color: #fff; padding: 2px 8px; border-radius: 4px; font-weight: 700;">${status}</span>
  `;
  timeline.appendChild(div);
}

document.addEventListener('DOMContentLoaded', () => {
  initTabs();
  const btn = document.getElementById('run-sim-btn');
  if (btn) btn.addEventListener('click', runChaosSimulation);
});
"""


# ==============================================================================
# Preloaded Documentation Pages Content
# ==============================================================================

DOC_PAGES: List[DocPage] = [
    DocPage(
        slug="index",
        title="Overview & Architecture",
        category="Getting Started",
        description="Introduction to RetryLab: zero-daemon API reliability testing and chaos simulation.",
        order=1,
        content_html="""
<h1>🧪 RetryLab Documentation</h1>
<p>
  <strong>RetryLab</strong> is a local-first, zero-daemon polyglot API reliability testing and chaos engineering toolkit
  engineered for <strong>Python, Go, and TypeScript</strong>. It simulates upstream third-party failures in-process
  with microsecond determinism, zero external proxy containers, and cryptographic verification.
</p>

<div class="callout">
  <strong>Guaranteed In-Process Isolation:</strong> Unlike Toxiproxy, WireMock, or Mountebank, RetryLab executes
  completely in-memory without background daemon processes, preventing network flakiness and socket conflicts.
</div>

<h2>Core Capabilities</h2>
<ul>
  <li>⚡ <strong>Polyglot Microsecond Interceptors:</strong> Native transports for Python (HTTPX/Requests), Go (<code>http.RoundTripper</code>), and TypeScript (Fetch/Axios).</li>
  <li>🛡️ <strong>Cryptographic Idempotency Auditor:</strong> SHA-256 payload integrity assertions to prevent duplicate charges or side-effects.</li>
  <li>⏱️ <strong>Backoff & Jitter Timing Verifier:</strong> Mathematical validation of Decorrelated, Full Jitter, and Exponential Backoff.</li>
  <li>🌐 <strong>Distributed Trace Propagation (W3C/B3/X-Ray):</strong> Root trace continuity audits across retried hops.</li>
  <li>🌍 <strong>Multi-Region Latency & Geo-Jitter:</strong> Speed-of-light in glass fiber physics models and undersea cable cuts.</li>
  <li>🔒 <strong>Zero-Day Security & Resilience Scanner:</strong> Automatic SARIF v2.1.0 generation for GitHub Security gates.</li>
</ul>

<h2>Interactive Resilience Playground</h2>
<div class="playground-box">
  <div class="playground-controls">
    <div class="form-group">
      <label>Target API Scenario</label>
      <select id="sim-scenario">
        <option>Stripe Payment Intent (POST)</option>
        <option>OpenAI Chat Completions (SSE)</option>
        <option>GitHub Webhook Dispatch</option>
      </select>
    </div>
    <div class="form-group">
      <label>Injected Chaos Fault</label>
      <select id="sim-fault">
        <option value="429">HTTP 429 Rate Limit</option>
        <option value="503">HTTP 503 Unavailable</option>
        <option value="timeout">Read Timeout (2000ms)</option>
      </select>
    </div>
    <div class="form-group">
      <label>Max Retries Ceiling</label>
      <input type="number" id="sim-retries" value="3" min="1" max="5">
    </div>
  </div>
  <button id="run-sim-btn" class="sim-btn">⚡ Simulate In-Process Retry</button>
  <div id="sim-timeline" class="timeline"></div>
</div>
""",
    ),
    DocPage(
        slug="quickstart",
        title="Quickstart Guide",
        category="Getting Started",
        description="Get up and running with RetryLab across Python, Go, and TypeScript in under 3 minutes.",
        order=2,
        content_html="""
<h1>🚀 Quickstart Guide</h1>
<p>Get started with RetryLab in your language of choice:</p>

<div class="tabs">
  <div class="tab-headers">
    <button class="tab-btn active" data-tab="tab-py">Python</button>
    <button class="tab-btn" data-tab="tab-go">Go</button>
    <button class="tab-btn" data-tab="tab-ts">TypeScript</button>
    <button class="tab-btn" data-tab="tab-cli">CLI</button>
  </div>
  <div id="tab-py" class="tab-content active">
<pre><code class="language-python"># pip install retrylab
import httpx
from retrylab import RetryLabTransport, simulate_fault, FaultType

# Test automatic recovery under HTTP 503 fault injection
transport = RetryLabTransport()
with simulate_fault(FaultType.SERVICE_UNAVAILABLE_503, count=2):
    client = httpx.Client(transport=transport)
    response = client.get("https://api.stripe.com/v1/charges")
    assert response.status_code == 200
</code></pre>
  </div>
  <div id="tab-go" class="tab-content">
<pre><code class="language-go">// go get github.com/VimalN2005/retrylab/sdk/go
package main

import (
    "net/http"
    "github.com/VimalN2005/retrylab/sdk/go/retrylab"
)

func main() {
    transport := retrylab.NewTransport(http.DefaultTransport)
    client := &http.Client{Transport: transport}
    resp, _ := client.Get("https://api.stripe.com/v1/charges")
    defer resp.Body.Close()
}
</code></pre>
  </div>
  <div id="tab-ts" class="tab-content">
<pre><code class="language-typescript">// npm install @retrylab/retrylab
import { createRetryLabFetch, FaultType } from "@retrylab/retrylab";

const resilientFetch = createRetryLabFetch({
  fault: FaultType.RATE_LIMIT_429,
  maxAttempts: 3,
});

const res = await resilientFetch("https://api.stripe.com/v1/charges");
console.log(res.status); // 200 after recovery
</code></pre>
  </div>
  <div id="tab-cli" class="tab-content">
<pre><code class="language-bash"># Run system health diagnostics
retrylab doctor

# Audit codebase for retry storm CVEs and TLS misconfigurations
retrylab audit --path src/

# Launch interactive guided resilience tour
retrylab tour --auto
</code></pre>
  </div>
</div>
""",
    ),
    DocPage(
        slug="tracing",
        title="Distributed Tracing",
        category="Advanced Chaos",
        description="W3C TraceContext, B3, and OpenTelemetry trace propagation integrity audits.",
        order=3,
        content_html="""
<h1>🏷️ Distributed Tracing & OpenTelemetry Chaos</h1>
<p>
  Distributed systems often corrupt or duplicate trace spans across retry attempts. RetryLab audits
  and asserts three non-negotiable invariants:
</p>
<ol>
  <li><strong>Root Trace Preservation:</strong> Root <code>trace_id</code> is never mutated across retries.</li>
  <li><strong>Span Nesting:</strong> Every retry attempt spawns a unique child <code>span_id</code>.</li>
  <li><strong>Hexadecimal Conformance:</strong> 32-char trace IDs and 16-char span IDs.</li>
</ol>
<pre><code class="language-bash"># Generate compliant W3C TraceContext headers
retrylab trace generate --format w3c

# Simulate a 3-hop retry sequence and verify span nesting
retrylab trace simulate --hops 3

# Inject trace corruption chaos to verify OpenTelemetry error resilience
retrylab trace simulate --corrupt
</code></pre>
""",
    ),
    DocPage(
        slug="geo",
        title="Multi-Region Latency",
        category="Advanced Chaos",
        description="Speed-of-light in fiber physics models and undersea cable severance chaos.",
        order=4,
        content_html="""
<h1>🌍 Multi-Region Latency & Geo-Jitter Chaos</h1>
<p>
  Model cross-cloud latency between AWS, GCP, and Azure regions with speed-of-light physical fiber
  calculations ($c_{\text{fiber}} \approx 200,000\text{ km/s}$) and undersea cable cut rerouting:
</p>
<pre><code class="language-bash"># Render cross-continental RTT latency matrix
retrylab geo matrix

# Inject undersea cable severance chaos (+95ms detour)
retrylab geo matrix --disruption undersea_cable_cut

# Execute simulated high-precision probe pings between regions
retrylab geo ping --from us-east-1 --to ap-southeast-1 --count 10
</code></pre>
""",
    ),
    DocPage(
        slug="audit",
        title="Security & Resilience Scanner",
        category="Security & Hardening",
        description="Zero-day resilience flaw detection with SARIF v2.1.0 GitHub Security tab export.",
        order=5,
        content_html="""
<h1>🛡️ Security Hardening & Zero-Day Scanner</h1>
<p>
  Automatically detect unbounded retry storms (CWE-400), non-idempotent mutation hazards (CWE-841),
  hardcoded credentials (CWE-798), and disabled TLS verification (CWE-295):
</p>
<pre><code class="language-bash"># Audit a specific scenario YAML file
retrylab audit --scenario scenarios/payment_retry.yaml

# Recursively scan repository codebase for security anti-patterns
retrylab audit --path src/ --fail-on HIGH

# Export OASIS SARIF v2.1.0 for GitHub Code Scanning
retrylab audit --path . --format sarif --out sarif-report.json
</code></pre>
""",
    ),
]


# ==============================================================================
# HTML Template Builder & Documentation Generator
# ==============================================================================

class DocsSiteGenerator:
    """
    Compiles documentation markdown/HTML pages into a complete static website.
    """

    def __init__(self, pages: Optional[List[DocPage]] = None) -> None:
        self.pages = sorted(pages or DOC_PAGES, key=lambda p: p.order)

    def _render_sidebar(self, current_slug: str) -> str:
        categories: Dict[str, List[DocPage]] = {}
        for p in self.pages:
            categories.setdefault(p.category, []).append(p)

        html_buf: List[str] = ['<aside class="sidebar">']
        for cat_name, cat_pages in categories.items():
            html_buf.append(f'<div class="sidebar-category">{html.escape(cat_name)}</div>')
            for cp in cat_pages:
                active_class = " active" if cp.slug == current_slug else ""
                target_url = "index.html" if cp.slug == "index" else f"{cp.slug}.html"
                html_buf.append(
                    f'<a class="sidebar-link{active_class}" href="{target_url}">{html.escape(cp.title)}</a>'
                )
        html_buf.append('</aside>')
        return "\n".join(html_buf)

    def render_page(self, page: DocPage) -> str:
        """
        Render a full standalone HTML document for a specific documentation page.
        """
        sidebar_html = self._render_sidebar(page.slug)

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(page.title)} - RetryLab Documentation</title>
  <meta name="description" content="{html.escape(page.description)}">
  <link rel="stylesheet" href="assets/style.css">
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🧪</text></svg>">
</head>
<body>
  <header>
    <a href="index.html" class="logo">
      <span>🧪 RetryLab Docs</span>
      <span class="logo-badge">v1.0.0</span>
    </a>
    <div class="nav-links">
      <a href="index.html" class="active">Documentation</a>
      <a href="https://github.com/VimalN2005/retrylab" target="_blank" rel="noopener">GitHub</a>
      <a href="https://github.com/VimalN2005/retrylab/releases" target="_blank" rel="noopener">Releases</a>
    </div>
  </header>

  <div class="layout">
    {sidebar_html}
    <main class="content">
      {page.content_html}
    </main>
  </div>

  <script src="assets/app.js"></script>
</body>
</html>
"""

    def build(self, output_dir: Union[str, Path]) -> List[Path]:
        """
        Compile all pages and assets into the target output directory.
        """
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        assets_dir = out / "assets"
        assets_dir.mkdir(parents=True, exist_ok=True)

        generated_files: List[Path] = []

        # 1. Write CSS & JS assets
        css_path = assets_dir / "style.css"
        css_path.write_text(DOCS_CSS.strip(), encoding="utf-8")
        generated_files.append(css_path)

        js_path = assets_dir / "app.js"
        js_path.write_text(DOCS_JS.strip(), encoding="utf-8")
        generated_files.append(js_path)

        # 2. Write HTML pages
        for page in self.pages:
            filename = "index.html" if page.slug == "index" else f"{page.slug}.html"
            page_path = out / filename
            rendered_content = self.render_page(page)
            page_path.write_text(rendered_content, encoding="utf-8")
            generated_files.append(page_path)

        # 3. Write manifest.json for search/indexer
        manifest_path = out / "manifest.json"
        manifest_data = {
            "name": "RetryLab Documentation",
            "version": "1.0.0",
            "pages": [p.to_dict() for p in self.pages],
        }
        manifest_path.write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")
        generated_files.append(manifest_path)

        return generated_files


def generate_standalone_embed(
    scenario_name: str = "Stripe Payment Intent",
    theme: str = "dark",
) -> str:
    """
    Generate an isolated, embeddable HTML iframe/widget snippet for blogs,
    portals, or interactive playgrounds.
    """
    return f"""<div class="retrylab-embed" style="max-width: 680px; margin: 1.5rem auto; border: 1px solid rgba(255,255,255,0.15); border-radius: 12px; background: #090d16; color: #f0f4fc; font-family: -apple-system, sans-serif; padding: 1.5rem; box-shadow: 0 8px 32px rgba(0,0,0,0.4);">
  <div style="display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid rgba(255,255,255,0.1); padding-bottom: 0.75rem; margin-bottom: 1rem;">
    <span style="font-weight: 700; font-size: 1.1rem; display: flex; align-items: center; gap: 0.5rem;">🧪 RetryLab Chaos Playground</span>
    <span style="font-size: 0.75rem; background: rgba(56,189,248,0.2); color: #38bdf8; padding: 2px 8px; border-radius: 9999px;">{html.escape(scenario_name)}</span>
  </div>
  <p style="font-size: 0.92rem; color: #94a3b8; margin-bottom: 1rem;">In-process fault simulation and idempotency verification widget.</p>
  <div style="display: flex; gap: 0.75rem;">
    <button onclick="alert('RetryLab In-Process Simulation Activated')" style="background: #0284c7; color: #fff; font-weight: 700; border: none; padding: 0.6rem 1.2rem; border-radius: 6px; cursor: pointer;">⚡ Trigger Fault Recovery</button>
  </div>
</div>"""


# ==============================================================================
# Local Documentation Preview Server
# ==============================================================================

class DocsHTTPHandler(BaseHTTPRequestHandler):
    """Zero-dependency HTTP request handler for local documentation preview."""

    serve_dir: Path = Path(".")

    def do_GET(self) -> None:
        clean_path = self.path.split("?")[0].lstrip("/")
        if not clean_path or clean_path == "/":
            clean_path = "index.html"

        target_file = (self.serve_dir / clean_path).resolve()

        # Prevent directory traversal
        if not str(target_file).startswith(str(self.serve_dir.resolve())):
            self.send_error(403, "Access Denied")
            return

        if not target_file.exists() or not target_file.is_file():
            self.send_error(404, "Page Not Found")
            return

        mime_types = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".json": "application/json; charset=utf-8",
        }
        content_type = mime_types.get(target_file.suffix.lower(), "application/octet-stream")

        try:
            content_bytes = target_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content_bytes)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(content_bytes)
        except Exception:
            self.send_error(500, "Internal Server Error")

    def log_message(self, format: str, *args: Any) -> None:
        pass  # Quiet logging in production


class DocsServer:
    """Local documentation server controller."""

    def __init__(self, serve_dir: Path, host: str = "127.0.0.1", port: int = 8500) -> None:
        self.serve_dir = Path(serve_dir)
        self.host = host
        self.port = port
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def start(self, background: bool = False) -> None:
        handler_cls = type("ConfiguredDocsHandler", (DocsHTTPHandler,), {"serve_dir": self.serve_dir})
        self._server = ThreadingHTTPServer((self.host, self.port), handler_cls)
        # Update port if 0 was passed
        self.port = self._server.server_address[1]

        if background:
            self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._thread.start()
        else:
            self._server.serve_forever()

    def stop(self) -> None:
        if self._server:
            if self._thread and self._thread.is_alive():
                self._server.shutdown()
            self._server.server_close()
            self._server = None


def render_docs_table(pages: List[DocPage], output_dir: Path) -> Table:
    """
    Render a Rich Table summarizing compiled documentation pages.
    """
    table = Table(
        title=f"📚 RetryLab Documentation Portal Compiled ({output_dir})",
        box=ROUNDED,
        header_style="bold cyan",
    )
    table.add_column("Page Slug", style="bold cyan", width=14, no_wrap=True)
    table.add_column("Category", width=20)
    table.add_column("Title", style="white", width=30)
    table.add_column("Output File", style="dim green", width=22)

    for p in pages:
        fname = "index.html" if p.slug == "index" else f"{p.slug}.html"
        table.add_row(p.slug, p.category, p.title, fname)

    return table
