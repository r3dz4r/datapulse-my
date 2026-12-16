"""Dataset counts stay current for long-lived MCP processes."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest

MCP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MCP_DIR))

import server  # noqa: E402


def test_current_dataset_count_tracks_manifest_rewrite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    package_dir = tmp_path / "mcp"
    package_dir.mkdir()
    manifest_path = tmp_path / "datapulse.json"
    monkeypatch.setattr(server, "__file__", str(package_dir / "server.py"))
    monkeypatch.setattr(server, "_dataset_count_cache_value", None)

    manifest_path.write_text(json.dumps({"datasets": [{"id": "a"}, {"id": "b"}]}))
    os.utime(manifest_path, ns=(1_000_000_000, 1_000_000_000))
    assert server.current_dataset_count() == 2

    manifest_path.write_text(json.dumps({"datasets": [{"id": "a"}, {"id": "b"}, {"id": "c"}]}))
    os.utime(manifest_path, ns=(2_000_000_000, 2_000_000_000))
    assert server.current_dataset_count() == 3


@pytest.mark.anyio
async def test_freshness_response_uses_count_resolver_each_call(monkeypatch: pytest.MonkeyPatch) -> None:
    health = {
        "checked_at": "2024-01-01T01:00:00Z",
        "datasets": [{"last_checked": "2024-01-01T00:00:00Z"}],
    }
    monkeypatch.setattr(server, "_load_health", lambda: asyncio.sleep(0, result=health))
    count = 7

    def changing_count() -> int:
        return count

    monkeypatch.setattr(server, "current_dataset_count", changing_count)
    first = await server.get_freshness_summary()
    count = 8
    second = await server.get_freshness_summary()

    assert first["catalogue_dataset_count"] == 7
    assert second["catalogue_dataset_count"] == 8
    assert first["observation_age"]["datasets_measured"] == 1
    assert first["observation_age"]["median_hours"] == 1


@pytest.mark.anyio
async def test_freshness_response_fails_if_count_is_hardcoded(monkeypatch: pytest.MonkeyPatch) -> None:
    health = {
        "checked_at": "2024-01-01T01:00:00Z",
        "datasets": [{"last_checked": "2024-01-01T00:00:00Z"}],
    }
    monkeypatch.setattr(server, "_load_health", lambda: asyncio.sleep(0, result=health))
    monkeypatch.setattr(server, "current_dataset_count", lambda: 7)
    first = await server.get_freshness_summary()
    monkeypatch.setattr(server, "current_dataset_count", lambda: 8)
    second = await server.get_freshness_summary()

    assert first["catalogue_dataset_count"] != second["catalogue_dataset_count"]
    assert first["observation_age"]["datasets_measured"] == 1
    assert first["observation_age"]["median_hours"] == 1
