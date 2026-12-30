"""Contract tests for evidence refusals and tool errors."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server  # noqa: E402

pytestmark = pytest.mark.anyio
CHECKED = "2026-08-15T00:00:00Z"


@pytest.fixture
def catalogue(monkeypatch):
    manifest = {"datasets": [{"id": "sample", "name": "Sample", "source": "Agency"}]}
    health = {"checked_at": CHECKED, "datasets": [{"dataset_id": "sample", "status": "fresh", "status_reason": "published reason"}]}
    async def load(): return manifest, health
    async def empty(): return {"datasets": []}
    async def recon(): return {"groups": []}
    async def attestations(): return ({"attestations": {"sample": "ref"}}, {}, {"datasets": []})
    async def fetch(ref): return {"payload": {"observed_at": CHECKED}}
    monkeypatch.setattr(server, "_load_catalogue", load)
    monkeypatch.setattr(server, "_load_trends", empty)
    monkeypatch.setattr(server, "_load_drift", empty)
    monkeypatch.setattr(server, "_load_reconciliation", recon)
    monkeypatch.setattr(server, "_load_attestations", attestations)
    monkeypatch.setattr(server, "_fetch_json", fetch)
    return health


@pytest.mark.parametrize("tool", ["verify_evidence", "trust_verdict"])
@pytest.mark.parametrize("status,dependency,checked,code", [
    ("browser-dependent", "browser", CHECKED, "browser_dependent"),
    ("unknown-freshness", "direct", CHECKED, "unknown_freshness"),
    ("unknown-freshness", "browser", CHECKED, "browser_dependent"),
    ("unknown-freshness", "browser", None, "snapshot_stale"),
    ("fresh", "direct", "invalid", "snapshot_stale"),
])
async def test_refusal_precedence_and_published_evidence(catalogue, tool, status, dependency, checked, code):
    catalogue["datasets"][0].update(status=status, access_dependency=dependency)
    if checked is None:
        del catalogue["checked_at"]
    else:
        catalogue["checked_at"] = checked
    async with Client(server.mcp) as client:
        result = (await client.call_tool(tool, {"dataset_id": "sample"})).data
    assert set(result) == {"outcome", "code", "dataset_id", "reason_codes", "snapshot_checked_at", "message"}
    assert result["outcome"] == "refusal" and result["code"] == code
    assert result["dataset_id"] == "sample"
    assert result["reason_codes"] == [status, "published reason"]
    assert result["snapshot_checked_at"] == checked
    assert isinstance(result["message"], str) and result["message"].endswith(".")


async def test_normal_results_remain_answers(catalogue):
    async with Client(server.mcp) as client:
        verification = (await client.call_tool("verify_evidence", {"dataset_id": "sample"})).data
        verdict = (await client.call_tool("trust_verdict", {"dataset_id": "sample"})).data
    assert verification["verdict"] == "not_verifiable" and "outcome" not in verification
    assert verdict["dataset_id"] == "sample" and "facts" in verdict and "outcome" not in verdict


@pytest.mark.parametrize("tool,args,allowed", [
    ("find_anomalies", {"mode": "wrong"}, ["cadence_fallback", "not_evaluated", "rolling_14d"]),
    ("find_anomalies", {"min_reliability": "wrong"}, ["A", "B", "C", "D", "F"]),
    ("find_unreliable", {"at_or_below_grade": "wrong"}, ["B", "C", "D", "F"]),
])
async def test_bounded_choice_error(tool, args, allowed):
    async with Client(server.mcp) as client:
        with pytest.raises(ToolError) as exc:
            await client.call_tool(tool, args)
    error = json.loads(str(exc.value))["error"]
    assert error["code"] == "invalid_argument"
    assert error["retryable"] is False and error["retry_after_seconds"] is None
    assert error["details"] == {"allowed": allowed}


async def test_unavailable_error(monkeypatch):
    async def unavailable(): raise OSError("unavailable")
    monkeypatch.setattr(server, "_load_catalogue", unavailable)
    async with Client(server.mcp) as client:
        with pytest.raises(ToolError) as exc:
            await client.call_tool("verify_evidence", {"dataset_id": "sample"})
    error = json.loads(str(exc.value))["error"]
    assert error["code"] == "unavailable" and error["retryable"] is True
    assert error["retry_after_seconds"] == 30 and error["details"] is None


async def test_unbounded_invalid_argument_has_no_details():
    async with Client(server.mcp) as client:
        with pytest.raises(ToolError) as exc:
            await client.call_tool("usage_summary", {"since": "bad", "until": "bad"})
    error = json.loads(str(exc.value))["error"]
    assert error["code"] == "invalid_argument" and error["details"] is None
    assert error["retryable"] is False and error["retry_after_seconds"] is None


async def test_refusal_precedes_other_verdict_loads(catalogue, monkeypatch):
    catalogue["datasets"][0]["status"] = "unknown-freshness"
    async def forbidden():
        raise AssertionError("refusal must precede other loads")
    monkeypatch.setattr(server, "_load_trends", forbidden)
    monkeypatch.setattr(server, "_load_drift", forbidden)
    monkeypatch.setattr(server, "_load_reconciliation", forbidden)
    monkeypatch.setattr(server, "_load_attestations", forbidden)
    async with Client(server.mcp) as client:
        result = (await client.call_tool("trust_verdict", {"dataset_id": "sample"})).data
    assert result["code"] == "unknown_freshness"
