#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "trust-gate"
NAME = "datapulse-trust-gate"
BOUNDARY = "a pass does not prove the upstream figure is true"


def assert_skill_contract(text: str) -> None:
    assert BOUNDARY in text
    assert all(verdict in text for verdict in ("USE", "WARN", "REFERENCE-USE", "STOP"))
    assert text.index("verify_dataset") < text.index("trust_verdict")
    assert all(term in text for term in ("verify_external.py", "serverInfo.version", "source_commit_sha"))


def test_shared_skill_contract() -> None:
    text = (BUNDLE / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\nname: datapulse-trust-gate\ndescription: ")
    assert_skill_contract(text)


def test_missing_boundary_is_rejected() -> None:
    text = (BUNDLE / "SKILL.md").read_text(encoding="utf-8")
    assert BOUNDARY in text
    with pytest.raises(AssertionError):
        assert_skill_contract(text.replace(BOUNDARY, ""))


def test_manifests_and_remote_servers() -> None:
    endpoint = json.loads((ROOT / "config/public-surfaces.json").read_text())["origins"]["mcp"] + "/mcp"
    manifests = [json.loads((BUNDLE / path).read_text()) for path in (
        "claude/.claude-plugin/plugin.json", "codex/.codex-plugin/plugin.json", "gemini/gemini-extension.json"
    )]
    for manifest in manifests:
        assert manifest["name"] == NAME
        assert manifest["version"] == "1.0.0"
        assert manifest["description"]
        assert manifest["repository"] == "https://github.com/r3dz4r/datapulse-my"
        assert manifest["license"] == "MIT"
    assert manifests[0]["skills"] == manifests[1]["skills"] == "../SKILL.md"
    assert manifests[0]["mcpServers"] == manifests[1]["mcpServers"] == "./.mcp.json"
    configs = [json.loads((BUNDLE / path).read_text()) for path in ("claude/.mcp.json", "codex/.mcp.json")]
    configs.append(manifests[2])
    for config, url_key in zip(configs, ("url", "url", "httpUrl")):
        servers = config.get("mcpServers", config.get("mcp_servers"))
        assert set(servers) == {NAME}
        for server in servers.values():
            assert server[url_key] == endpoint
            assert "command" not in server and "args" not in server
    assert manifests[2]["contextFileName"] == "GEMINI.md"
    assert "../SKILL.md" in (BUNDLE / "gemini/GEMINI.md").read_text()
    assert (BUNDLE / "README.md").read_text().strip()
