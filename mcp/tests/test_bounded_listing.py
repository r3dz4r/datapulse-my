"""Hermetic coverage for bounded freshness discovery."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server  # noqa: E402

pytestmark = pytest.mark.anyio


@pytest.fixture
def snapshot(monkeypatch: pytest.MonkeyPatch) -> tuple[dict, dict]:
    checked = datetime.now(timezone.utc).isoformat()
    manifest = {"datasets": [{"id": name} for name in ("first", "second", "other", "missing")]}
    health = {"checked_at": checked, "datasets": [
        {"dataset_id": "first", "status": "stale", "last_checked": checked},
        {"dataset_id": "second", "status": "aging", "last_checked": checked},
        {"dataset_id": "other", "status": "unknown_freshness", "last_checked": checked},
    ]}

    async def load_catalogue() -> tuple[dict, dict]:
        return manifest, health

    async def load_health() -> dict:
        return health

    monkeypatch.setattr(server, "_load_catalogue", load_catalogue)
    monkeypatch.setattr(server, "_load_health", load_health)
    monkeypatch.setattr(server, "_append_usage_record", lambda record: None)
    return manifest, health


def assert_receipt(page: dict) -> None:
    assert sum(page["status_counts"].values()) == page["dataset_total"]
    assert page["returned"] + sum(page["not_returned"].values()) == page["dataset_total"]


async def test_receipt_and_paging(snapshot: tuple[dict, dict]) -> None:
    async with Client(server.mcp) as client:
        first = (await client.call_tool("find_stale", {"limit": 1})).data
        second = (await client.call_tool("find_stale", {"limit": 1, "cursor": first["next_cursor"]})).data
        offset = (await client.call_tool("find_stale", {"limit": 1, "offset": 1})).data
        beyond = (await client.call_tool("find_stale", {"offset": 999})).data
        clamped = (await client.call_tool("find_stale", {"limit": 999})).data
    assert first["results"][0]["id"] == "first"
    assert first["not_returned"]["unknown_freshness"] == 1
    assert first["status_counts"]["unknown"] == 1
    assert first["snapshot_checked_at"] == snapshot[1]["checked_at"]
    assert first["total"] == 3 and first["has_more"] and first["next_cursor"]
    assert second["results"][0]["id"] == "second"
    assert second["results"] == offset["results"] and second["offset"] == 1
    assert beyond["results"] == [] and not beyond["has_more"] and beyond["next_cursor"] is None
    assert clamped["limit"] == 200
    for page in (first, second, offset, beyond, clamped):
        assert_receipt(page)


async def test_cursor_binding_and_invalid_arguments(snapshot: tuple[dict, dict]) -> None:
    _, health = snapshot
    async with Client(server.mcp) as client:
        first = (await client.call_tool("find_stale", {"limit": 1})).data
        cursor = first["next_cursor"]
        for arguments in ({"cursor": cursor, "max_age_hours": 25}, {"cursor": cursor, "offset": 1}, {"cursor": "invalid"}):
            with pytest.raises(ToolError) as error:
                await client.call_tool("find_stale", arguments)
            assert json.loads(str(error.value))["error"]["code"] == "invalid_argument"
        for arguments in ({"limit": 0}, {"offset": -1}):
            with pytest.raises(ToolError) as error:
                await client.call_tool("find_stale", arguments)
            assert json.loads(str(error.value))["error"]["code"] == "invalid_argument"
        health["checked_at"] = "2020-01-01T00:00:00Z"
        with pytest.raises(ToolError) as error:
            await client.call_tool("find_stale", {"cursor": cursor})
        assert json.loads(str(error.value))["error"]["code"] == "invalid_argument"


async def test_summary_includes_all_snapshot_statuses(snapshot: tuple[dict, dict]) -> None:
    async with Client(server.mcp) as client:
        result = (await client.call_tool("get_freshness_summary", {})).data
    assert result["counts"]["unknown_freshness"] == 1
    assert sum(result["counts"].values()) == result["dataset_total"]
