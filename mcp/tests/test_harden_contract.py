#!/usr/bin/env python3
"""HARDEN-001 exercises both public and Pro applications in memory."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from fastmcp import Client

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server
from scripts.gen_per_dataset_receipt import EVIDENCE_FIELDS

NOW = "2026-12-31T00:00:00Z"


def test_ambiguous_artifacts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "_local_artifact_roots", lambda: (tmp_path,))
    (tmp_path / "datapulse.json").write_bytes(b'{"datasets":[{"id":"a","id":"b"}]}')
    with pytest.raises(ValueError, match="duplicate"):
        server._load_local_json("datapulse.json")
    for key in ("id", "dataset_id"):
        with pytest.raises(ValueError, match="duplicate"):
            server._dataset_index({"datasets": [{key: "x"}, {key: "x"}]}, key)
    with pytest.raises(ValueError, match="duplicate"):
        server._health_by_id({"datasets": [{"dataset_id": "x", "status": status} for status in ("fresh", "stale")]})


@pytest.mark.anyio
@pytest.mark.parametrize("invalid", [None, "2026-12-30T21:45:00+00:99", "2026-12-30T22:45:00Z:30",
                                     "2026-12-30T22:45:00", "2026-02-30T22:45:00Z"])
async def test_clock_refusal_even_without_reasons(invalid: str | None, monkeypatch: pytest.MonkeyPatch) -> None:
    async def load() -> tuple[dict, dict]:
        return {"datasets": [{"id": "a"}]}, {"checked_at": invalid, "datasets": [{"dataset_id": "a"}]}

    monkeypatch.setattr(server, "_load_catalogue", load)
    async with Client(server.mcp) as client:
        result = (await client.call_tool("verify_evidence", {"dataset_id": "a"})).data
    assert result["outcome"] == "refusal" and result["code"] == "snapshot_stale"
    assert server._parse_observation_time(invalid) is None


@pytest.mark.anyio
async def test_pro_counts_references_and_export(monkeypatch: pytest.MonkeyPatch) -> None:
    entries = [{"id": key, "licence": "CC BY 4.0"} for key in ("a", "b", "c", "d")]
    rows = [dict(dict.fromkeys(EVIDENCE_FIELDS), dataset_id=item["id"], last_checked=NOW, status="fresh")
            for item in entries]
    rows[1].update(last_checked=None, status="unknown-freshness")
    rows[2].update(status="unknown-freshness")
    rows[3].update(last_checked="2026-12-31T00:00:01Z")

    async def load() -> tuple[dict, dict]:
        return {"datasets": entries}, {"checked_at": NOW, "datasets": rows}

    async def no_fetch(*args: object) -> bytes:
        pytest.fail("bulk and export must not fetch receipts")

    monkeypatch.setattr(server, "_load_catalogue", load)
    monkeypatch.setattr(server, "_fetch_bytes", no_fetch)
    args = {"dataset_ids": ["a", "b", "a", "c", "d", "missing"]}
    async with Client(server.pro_mcp) as client:
        bulk = (await client.call_tool("bulk_verify_datasets", args)).data
        report = (await client.call_tool("export_evidence_report", args)).data
        assert report == (await client.call_tool("export_evidence_report", args)).data
    for payload in (bulk, report):
        assert payload["requested_count"] == 6
        assert payload["unique_requested_count"] == 5
        assert payload["published_row_count"] == 3
        assert payload["published_observation_count"] == payload["verified_count"] == 2
        assert payload["freshness_classified_count"] == payload["unprobed_count"] == 1
        assert payload["unknown_freshness_count"] == 2 and payload["error_count"] == 2
        assert payload["verified_count_scope"] == "published_observations_with_projectable_evidence"
        assert payload["receipt_scope"] == "expected_references_only"
        assert payload["receipts_retrieved_count"] == payload["evidence_structurally_validated_count"] == 0
        assert payload["cryptographically_authenticated_count"] == 0
    assert report["datasets"] == bulk["results"]
    assert report["datasets"][1]["receipt_digest"] is None
    assert "not a new signature" in report["note"]
    digest = report.pop("report_sha256")
    assert digest == "sha256:" + hashlib.sha256(json.dumps(
        report, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
