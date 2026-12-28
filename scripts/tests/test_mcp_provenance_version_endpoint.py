"""Hermetic checks for the served MCP version provenance marker."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Iterator

import pytest

from scripts import verify_mcp_deployment as verifier


ROOT = Path(__file__).resolve().parents[2]
EXPECTED = "70f6b918e4f9e43406c9e1aa3dfaaf56c1cae956"
OTHER = EXPECTED[:7] + "0" * 33


@pytest.fixture
def server() -> Iterator[tuple[str, type[BaseHTTPRequestHandler]]]:
    class Handler(BaseHTTPRequestHandler):
        version = f"v4.0.0b3+{EXPECTED[:7]}"
        full_marker = None
        status = 200
        payload = json.dumps({"schema": "datapulse/mcp-version/v1", "source": {"commit": EXPECTED}}).encode()
        requests = []

        def do_POST(self) -> None:  # noqa: N802
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.requests.append(request["method"])
            if request["method"] == "initialize":
                info = {"name": "DataPulse", "version": self.version}
                if self.full_marker is not None:
                    info["source_commit_sha"] = self.full_marker
                result = {"serverInfo": info}
            else:
                result = {"tools": json.loads((ROOT / "mcp.json").read_text())["tools"]}
            self._respond(200, json.dumps({"result": result}).encode())

        def do_GET(self) -> None:  # noqa: N802
            self.requests.append((self.path, self.headers.get("User-Agent")))
            self._respond(self.status, self.payload)

        def _respond(self, status: int, body: bytes) -> None:
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "/redirected")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_port}/nested/mcp?query=1", Handler
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def run_verifier(monkeypatch: pytest.MonkeyPatch, endpoint: str) -> int:
    monkeypatch.setattr(verifier, "newest_mcp_sha", lambda *args: EXPECTED)
    monkeypatch.setattr("sys.argv", ["verify_mcp_deployment", "--endpoint", endpoint])
    return verifier.main()


def payload(commit: str, schema: str = "datapulse/mcp-version/v1") -> bytes:
    return json.dumps({"schema": schema, "source": {"commit": commit}}).encode()


def test_full_revision_matches(server, monkeypatch, capsys):
    endpoint, handler = server
    assert run_verifier(monkeypatch, endpoint) == 0
    output = capsys.readouterr().out
    assert EXPECTED in output and "full SHA comparison" in output
    assert handler.requests == ["initialize", "tools/list", ("/version", "DataPulse-MCP-Deployment-Verify/1.0")]


def test_same_prefix_different_full_revision_mismatches(server, monkeypatch, capsys):
    endpoint, handler = server
    handler.payload = payload(OTHER)
    assert run_verifier(monkeypatch, endpoint) == 1
    assert "MISMATCH:" in capsys.readouterr().out


@pytest.mark.parametrize("status,body", [
    (404, b"not found"),
    (500, b"error"),
    (302, b"redirect"),
    (200, b"{invalid"),
    (200, payload(EXPECTED, "wrong")),
    (200, payload("a" * 39)),
    (200, payload("A" * 40)),
    (200, b'[]'),
    (200, b'{"schema":"datapulse/mcp-version/v1","source":null}'),
])
def test_invalid_version_falls_back(server, monkeypatch, capsys, status, body):
    endpoint, handler = server
    handler.status, handler.payload = status, body
    assert run_verifier(monkeypatch, endpoint) == 0
    assert "seven-character version prefix comparison" in capsys.readouterr().out
    assert [item[0] for item in handler.requests if isinstance(item, tuple)] == ["/version"]


@pytest.mark.parametrize("suffix", ["abcdef0", "abc", "ABCDEF0"])
def test_handshake_suffix_disagreement_mismatches(server, monkeypatch, capsys, suffix):
    endpoint, handler = server
    handler.version = f"v4.0.0b3+{suffix}"
    assert run_verifier(monkeypatch, endpoint) == 1
    assert "MISMATCH:" in capsys.readouterr().out


def test_handshake_full_marker_disagreement_mismatches(server, monkeypatch, capsys):
    endpoint, handler = server
    handler.full_marker = OTHER
    assert run_verifier(monkeypatch, endpoint) == 1
    assert "MISMATCH:" in capsys.readouterr().out


def test_version_timeout_falls_back(server, monkeypatch, capsys):
    endpoint, _ = server

    class TimeoutOpener:
        def open(self, request, timeout):
            assert timeout <= 10
            raise TimeoutError("version unavailable")

    monkeypatch.setattr(verifier, "build_opener", lambda *args: TimeoutOpener())
    assert run_verifier(monkeypatch, endpoint) == 0
    assert "seven-character version prefix comparison" in capsys.readouterr().out
