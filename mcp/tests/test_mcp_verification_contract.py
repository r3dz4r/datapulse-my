"""Coverage for the verification answers agents act on.

Each test pins a fix for a finding from the 11 Dec 2026 MCP audit: the summary's
counts must add up, find_stale can return the statuses that cannot support a
currentness claim, verify_dataset states its verdict and currentness at the top
level, find_unreliable accepts every published grade, and one bad id no longer
fails a get_provenance batch.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError


MCP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MCP_DIR))

import server  # noqa: E402


pytestmark = pytest.mark.anyio

ALL_STATUSES = list(server.HEALTH_STATUSES)


def _catalogue_with_every_status(checked_at: str) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest = {
        "datasets": [
            {"id": status, "name": status, "licence": "CC BY 4.0", "source": "Test"}
            for status in ALL_STATUSES
        ]
    }
    health = {
        "checked_at": checked_at,
        "datasets": [
            {
                # The full published evidence row, so receipt digests can be built.
                "dataset_id": status, "last_checked": checked_at, "status": status,
                "message": f"{status} signal", "request_url": f"https://example.test/{status}",
                "access_method": "direct", "http_status": 200, "content_length": 1,
                "last_modified": None, "content_freshness_date": "2026-12-01",
                "first_record_timestamp": "2026-12-01", "record_count": 1,
                "record_count_within_tolerance": True, "freshness_signal": "content-date-parse",
                "freshness_signal_source": "content_date_parse",
                "staleness_days": index, "access_dependency": "direct",
            }
            for index, status in enumerate(ALL_STATUSES)
        ],
    }
    return manifest, health


async def test_freshness_summary_counts_every_status_and_adds_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, health = _catalogue_with_every_status("2026-12-11T00:00:00Z")
    health["datasets"].append({"dataset_id": "odd", "status": "not-a-status"})
    health["datasets"].append({"dataset_id": "missing"})

    async def load_health() -> dict[str, Any]:
        return health

    monkeypatch.setattr(server, "_load_health", load_health)
    async with Client(server.mcp) as client:
        result = await client.call_tool("get_freshness_summary", {})

    by_status = result.data["counts_by_status"]
    assert sum(by_status.values()) == result.data["dataset_total"] == len(ALL_STATUSES) + 2
    assert by_status["unrecognised"] == 2
    assert all(by_status[status] == 1 for status in ALL_STATUSES)
    # The original four-bucket field is unchanged for existing callers.
    assert result.data["counts"] == {"fresh": 1, "aging": 1, "stale": 1, "reference": 1}
    # fresh and aging can support a claim, reference is not applicable; the other
    # seven statuses plus the two unrecognised rows cannot.
    assert result.data["cannot_support_currentness_claim"] == 9


async def test_find_stale_include_unverifiable_adds_non_current_statuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest, health = _catalogue_with_every_status(datetime.now(timezone.utc).isoformat())

    async def fake_load_catalogue() -> tuple[dict[str, Any], dict[str, Any]]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", fake_load_catalogue)
    async with Client(server.mcp) as client:
        default = await client.call_tool("find_stale", {"max_age_hours": 24})
        widened = await client.call_tool(
            "find_stale", {"max_age_hours": 24, "include_unverifiable": True}
        )

    assert {item["status"] for item in default.data} == {"aging", "stale", "degraded"}
    assert {item["status"] for item in widened.data} == {
        "aging",
        "stale",
        "degraded",
        "discontinued",
        "browser-dependent",
        "unreachable",
        "unknown",
        "unknown-freshness",
    }
    # fresh and reference never appear, whatever the flag.
    assert not {"fresh", "reference"} & {item["status"] for item in widened.data}


@pytest.mark.parametrize(
    ("status", "supports"),
    [
        ("fresh", True),
        ("aging", True),
        ("reference", None),
        ("stale", False),
        ("unreachable", False),
        ("unknown-freshness", False),
        ("discontinued", False),
    ],
)
def test_currentness_assessment_follows_the_published_rule(status: str, supports: bool | None) -> None:
    assessment = server._currentness_assessment(
        {"status": status, "last_checked": "2026-12-11T00:00:00Z"}
    )
    assert assessment["status"] == status
    assert assessment["supports_currentness_claim"] is supports
    assert assessment["reason"]
    assert assessment["last_checked"] == "2026-12-11T00:00:00Z"


def test_verification_verdict_states_pass_and_safe_failure_reasons() -> None:
    assert server._verification_verdict(True, "Verified OK")["status"] == "verified"

    own = server._verification_verdict(
        False, "receipt verification failed closed: HTTPStatusError\nmore detail"
    )
    assert own == {"status": "failed", "reason": "receipt verification failed closed: HTTPStatusError"}

    # Raw cosign output can carry temporary paths, so it never becomes the default reason.
    raw = server._verification_verdict(False, "Error: open /tmp/datapulse-receipt-abc/receipt.json: denied")
    assert raw["status"] == "failed"
    assert "/tmp" not in raw["reason"]
    assert "include_proof_steps" in raw["reason"]


async def test_verify_dataset_reports_verdict_and_currentness_without_proof_steps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest, health = _catalogue_with_every_status("2026-12-11T00:00:00Z")

    async def load_catalogue() -> tuple[dict[str, Any], dict[str, Any]]:
        return manifest, health

    async def load_attestation_index() -> dict[str, Any]:
        return {"attestations": {}}

    async def fetch_bytes(path: str) -> bytes:
        raise server.httpx.HTTPStatusError(
            "missing", request=server.httpx.Request("GET", "https://example.test"),
            response=server.httpx.Response(404),
        )

    monkeypatch.setattr(server, "_load_catalogue", load_catalogue)
    monkeypatch.setattr(server, "_load_attestation_index", load_attestation_index)
    monkeypatch.setattr(server, "_fetch_bytes", fetch_bytes)

    async with Client(server.mcp) as client:
        result = await client.call_tool("verify_dataset", {"dataset_id": "unreachable"})

    assert result.data["signed"] is False
    assert result.data["verifier_output"] is None
    assert result.data["verification"]["status"] == "failed"
    assert result.data["verification"]["reason"].startswith("receipt verification failed closed")
    assert result.data["currentness"]["supports_currentness_claim"] is False
    assert result.data["currentness"]["status"] == "unreachable"


async def test_find_unreliable_accepts_grade_a_and_names_valid_grades(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    manifest = {"datasets": [{"id": grade.lower(), "name": grade} for grade in server.RELIABILITY_GRADES]}
    trends = {
        "datasets": [
            {"dataset_id": grade.lower(), "reliability_grade": grade, "publish_on_time_pct": 50}
            for grade in server.RELIABILITY_GRADES
        ]
    }

    async def load_manifest() -> dict[str, Any]:
        return manifest

    async def load_trends() -> dict[str, Any]:
        return trends

    monkeypatch.setattr(server, "_load_manifest", load_manifest)
    monkeypatch.setattr(server, "_load_trends", load_trends)

    async with Client(server.mcp) as client:
        everything = await client.call_tool("find_unreliable", {"at_or_below_grade": "A"})
        with pytest.raises(ToolError) as caught:
            await client.call_tool("find_unreliable", {"at_or_below_grade": "Z"})

    assert [item["reliability_grade"] for item in everything.data] == ["F", "D", "C", "B", "A"]
    error = json.loads(str(caught.value))["error"]
    assert error["argument"] == "at_or_below_grade"
    assert error["hint"] == "Use one of: A, B, C, D, F."


async def test_get_provenance_keeps_good_ids_when_one_is_unknown(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    manifest, health = _catalogue_with_every_status("2026-12-11T00:00:00Z")

    async def load_catalogue() -> tuple[dict[str, Any], dict[str, Any]]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", load_catalogue)
    async with Client(server.mcp) as client:
        result = await client.call_tool(
            "get_provenance", {"dataset_ids": ["fresh", "no-such-dataset", "stale"]}
        )
        with pytest.raises(ToolError) as caught:
            await client.call_tool("get_provenance", {"dataset_ids": ["no-such-dataset"]})

    assert [item["id"] for item in result.data] == ["fresh", "no-such-dataset", "stale"]
    assert result.data[1]["error"]["code"] == "unknown_dataset"
    assert "error" not in result.data[0] and result.data[0]["licence"] == "CC BY 4.0"
    assert json.loads(str(caught.value))["error"]["code"] == "unknown_dataset"
