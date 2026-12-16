"""Integration coverage for the catalogue freshness glance tool."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest
from fastmcp import Client


MCP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MCP_DIR))

import server  # noqa: E402


pytestmark = pytest.mark.anyio


async def test_freshness_summary_returns_four_counts_and_checked_at(monkeypatch: pytest.MonkeyPatch) -> None:
    health = {
        "checked_at": "2026-08-30T08:06:09Z",
        "datasets": [
            {"dataset_id": "fresh", "status": "fresh", "last_checked": "2026-08-30T08:06:09Z"},
            {"dataset_id": "aging", "status": "aging", "last_checked": "2026-08-29T08:06:09Z"},
            {"dataset_id": "stale", "status": "stale", "last_checked": "2026-08-22T08:06:09Z"},
            {"dataset_id": "reference", "status": "reference"},
        ],
    }

    async def load_health() -> dict:
        return health

    monkeypatch.setattr(server, "_load_health", load_health)
    async with Client(server.mcp) as client:
        result = await client.call_tool("get_freshness_summary", {})

    assert result.data["counts"] == {"fresh": 1, "aging": 1, "stale": 1, "reference": 1}
    assert sum(result.data["counts"].values()) == result.data["dataset_total"]
    assert datetime.fromisoformat(result.data["checked_at"].replace("Z", "+00:00"))
    assert result.data["observation_age"] == {"datasets_measured": 3, "datasets_missing_last_checked": 1, "median_hours": 24.0, "p75_hours": 192.0, "max_hours": 192.0, "within_24h_datasets": 2, "older_than_7d_datasets": 1}


async def test_observation_age_clock_precedence_and_uncomputable(monkeypatch: pytest.MonkeyPatch) -> None:
    health = {"checked_at": "2026-01-02T00:00:00Z", "_trust_summary": {"checked_at": "2026-01-10T00:00:00Z"}, "datasets": [{"last_checked": "2026-01-10T00:00:00Z"}, {"last_checked": "2026-01-09T00:00:00Z"}, {"last_checked": "2026-01-03T00:00:00Z"}, {"last_checked": "2026-01-02T00:00:00Z"}, {}, {"last_checked": "invalid"}]}

    async def load_health() -> dict:
        return health

    monkeypatch.setattr(server, "_load_health", load_health)
    result = await server.get_freshness_summary()
    assert result["observation_age"] == {"datasets_measured": 4, "datasets_missing_last_checked": 2, "median_hours": 96.0, "p75_hours": 168.0, "max_hours": 192.0, "within_24h_datasets": 2, "older_than_7d_datasets": 1}
    del health["_trust_summary"]["checked_at"]
    assert (await server.get_freshness_summary())["observation_age"]["max_hours"] == 0
    health["datasets"] = [{}, {"last_checked": "invalid"}]
    with pytest.raises(ValueError):
        await server.get_freshness_summary()
    health["_trust_summary"]["checked_at"] = None
    with pytest.raises(ValueError):
        await server.get_freshness_summary()
