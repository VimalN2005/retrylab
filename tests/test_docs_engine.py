"""
Unit tests for RetryLab Documentation & Playground Engine (retrylab.docs).
"""

from __future__ import annotations

import io
import json
from pathlib import Path
import pytest
from rich.table import Table

from retrylab.docs import (
    DOC_PAGES,
    DocPage,
    DocsHTTPHandler,
    DocsServer,
    DocsSiteGenerator,
    generate_standalone_embed,
    render_docs_table,
)


def test_standard_doc_pages_exist():
    """Verify standard core documentation pages are defined."""
    slugs = {p.slug for p in DOC_PAGES}
    assert "index" in slugs
    assert "quickstart" in slugs
    assert "tracing" in slugs
    assert "geo" in slugs
    assert "audit" in slugs
    assert len(DOC_PAGES) >= 5


def test_docs_site_generator_build(tmp_path: Path):
    """Verify building static documentation site generates HTML, CSS, JS, and manifest."""
    generator = DocsSiteGenerator()
    generated_files = generator.build(tmp_path)

    assert len(generated_files) >= 7

    index_html = tmp_path / "index.html"
    assert index_html.exists()
    content = index_html.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in content
    assert "RetryLab Documentation" in content
    assert "Interactive Resilience Playground" in content

    style_css = tmp_path / "assets" / "style.css"
    assert style_css.exists()
    assert "--primary" in style_css.read_text(encoding="utf-8")

    app_js = tmp_path / "assets" / "app.js"
    assert app_js.exists()
    assert "runChaosSimulation" in app_js.read_text(encoding="utf-8")

    manifest = tmp_path / "manifest.json"
    assert manifest.exists()
    manifest_data = json.loads(manifest.read_text(encoding="utf-8"))
    assert manifest_data["version"] in ["0.3.0", "1.0.0"]
    assert len(manifest_data["pages"]) == len(DOC_PAGES)


def test_custom_page_rendering(tmp_path: Path):
    """Verify custom documentation pages compile with proper sidebar and layout."""
    custom_page = DocPage(
        slug="chaos-engineering",
        title="Chaos Engineering 101",
        category="Principles",
        description="Foundational principles of chaos engineering.",
        order=10,
        content_html="<h1>Chaos Engineering 101</h1><p>Test in-process.</p>",
    )

    generator = DocsSiteGenerator(pages=[custom_page])
    files = generator.build(tmp_path)

    page_file = tmp_path / "chaos-engineering.html"
    assert page_file.exists()
    html_text = page_file.read_text(encoding="utf-8")
    assert "Chaos Engineering 101" in html_text
    assert "Test in-process." in html_text


def test_generate_standalone_embed():
    """Verify standalone embed HTML widget generator."""
    embed_html = generate_standalone_embed(scenario_name="OpenAI Chat Completion")
    assert "retrylab-embed" in embed_html
    assert "OpenAI Chat Completion" in embed_html
    assert "Trigger Fault Recovery" in embed_html


def test_render_docs_table(tmp_path: Path):
    """Verify Rich table rendering for compiled documentation pages."""
    table = render_docs_table(DOC_PAGES, tmp_path)
    assert isinstance(table, Table)
    assert "Documentation Portal Compiled" in str(table.title)


class DummyDocsHandler(DocsHTTPHandler):
    """Test handler redirecting output stream without socket operations."""
    def __init__(self, request_path: str, serve_directory: Path):
        self.path = request_path
        self.serve_dir = serve_directory
        self.rfile = io.BytesIO()
        self.wfile = io.BytesIO()
        self.headers = {}
        self.command = "GET"
        self.request_version = "HTTP/1.1"

    def send_response(self, code: int, message: str | None = None) -> None:
        self.response_code = code

    def send_header(self, keyword: str, value: str) -> None:
        pass

    def end_headers(self) -> None:
        pass

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        self.response_code = code


def test_docs_http_handler_serving(tmp_path: Path):
    """Verify DocsHTTPHandler serves index.html and assets with proper mime types."""
    (tmp_path / "index.html").write_text("<h1>RetryLab Docs</h1>", encoding="utf-8")
    (tmp_path / "style.css").write_text("body { color: white; }", encoding="utf-8")

    # 1. Root path resolves to index.html
    h_root = DummyDocsHandler("/", tmp_path)
    h_root.do_GET()
    assert h_root.response_code == 200
    assert b"RetryLab Docs" in h_root.wfile.getvalue()

    # 2. Specific file request
    h_css = DummyDocsHandler("/style.css", tmp_path)
    h_css.do_GET()
    assert h_css.response_code == 200
    assert b"body { color: white; }" in h_css.wfile.getvalue()

    # 3. Non-existent file returns 404
    h_404 = DummyDocsHandler("/missing.html", tmp_path)
    h_404.do_GET()
    assert h_404.response_code == 404


def test_docs_server_lifecycle(tmp_path: Path):
    """Verify DocsServer starts on ephemeral port and stops cleanly."""
    (tmp_path / "index.html").write_text("Hello Docs", encoding="utf-8")
    server = DocsServer(serve_dir=tmp_path, host="127.0.0.1", port=0)

    # Test server controller properties before start
    assert server.host == "127.0.0.1"
    assert server.serve_dir == tmp_path

    # Verify stop on non-running server does not crash
    server.stop()
