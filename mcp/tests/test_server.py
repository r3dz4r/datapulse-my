"""Live-data integration tests for the DataPulse MY FastMCP server."""

from __future__ import annotations

import json
import base64
import hashlib
import os
import re
import sys
import asyncio
import httpx
import subprocess
import textwrap
from datetime import datetime, timezone
from importlib.metadata import version as package_version
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


MCP_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = MCP_DIR.parent
sys.path.insert(0, str(MCP_DIR))

import server  # noqa: E402

LOAD_TRENDS = server._load_trends
LOAD_DRIFT = server._load_drift
LOAD_RECONCILIATION = server._load_reconciliation


pytestmark = pytest.mark.anyio


TOOL_PARAMETERS = {
    "search_datasets": {"query", "licence", "source", "limit"},
    "get_dataset": {"dataset_id"},
    "get_data_passport": {"dataset_id"},
    "find_stale": {"max_age_hours", "limit", "offset", "cursor"},
    "find_anomalies": {"limit", "mode", "min_reliability"},
    "find_deteriorating": {"limit", "min_anomaly_rate"},
    "find_recovering": {"limit"},
    "find_unreliable": {"limit", "at_or_below_grade"},
    "find_schema_drift": {"limit", "min_change_count"},
    "check_reconciliation": {"dataset_name"},
    "get_provenance": {"dataset_ids"},
    "get_evidence": {"dataset_id"},
    "verify_evidence": {"dataset_id"},
    "verify_dataset": {"dataset_id", "include_proof_steps"},
    "get_freshness_summary": set(),
    "trust_verdict": {"dataset_id"},
    "verify_attestation": {"reference", "replay_chain"},
    "find_by_licence": {"licence"},
    "usage_summary": {"since", "until"},
}

EXPECTED_TOOL_ANNOTATIONS = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": True,
}

EXPECTED_TOOL_TITLES = {
    "search_datasets": "Find Malaysian Public Data",
    "get_dataset": "Inspect Dataset Health and Details",
    "get_data_passport": "Read Dataset Evidence Passport",
    "find_stale": "Identify Freshness and Schema Risks",
    "find_anomalies": "Identify Dataset Update Anomalies",
    "find_deteriorating": "Identify Deteriorating Dataset Trends",
    "find_recovering": "Identify Recovering Dataset Trends",
    "find_unreliable": "Identify Unreliable Dataset Publishing",
    "find_schema_drift": "Identify Schema and Content Drift",
    "check_reconciliation": "Check Cross-Source Reconciliation",
    "get_provenance": "Cite Dataset Provenance",
    "get_evidence": "Audit Published Evidence Receipt",
    "verify_evidence": "Live-check Published Transport Evidence",
    "verify_dataset": "Verify Dataset Before Relying",
    "get_freshness_summary": "Summarize Catalogue Freshness",
    "trust_verdict": "Aggregate a Published Trust Verdict",
    "verify_attestation": "Verify Signed Attestation Chain",
    "find_by_licence": "Scope Reusable Data by Licence",
    "usage_summary": "Summarize Aggregate Tool Usage",
}

PRIORITIZED_TOOL_METADATA = {
    "search_datasets": (
        "discovery only",
        "not trust verification",
        "by topic, source, or licence",
        "search_datasets → verify_dataset → get_provenance",
    ),
    "verify_dataset": (
        "preferred single-call pre-trust check",
        "published evidence and fail-closed signed receipt verification",
        "not a live source check",
        "search_datasets → verify_dataset → get_provenance",
    ),
    "get_evidence": (
        "complete published evidence receipt",
        "not a live source fetch",
        "before or alongside verification",
        "search_datasets → get_evidence → verify_evidence → verify_attestation",
    ),
    "verify_evidence": (
        "rate-limited live-vs-published comparison",
        "not_verifiable",
        "not semantic truth",
        "Results are ephemeral and do not update published health artifacts",
        "search_datasets → get_evidence → verify_evidence → verify_attestation",
    ),
    "get_provenance": (
        "citation-ready provenance",
        "licence/attribution context",
        "not a freshness guarantee",
        "search_datasets → verify_dataset → get_provenance",
    ),
    "verify_attestation": (
        "L1 signature",
        "not upstream semantic truth",
        "search_datasets → get_evidence → verify_evidence → verify_attestation",
    ),
}


def test_pinned_fastmcp_and_mcp_protocol_versions() -> None:
    assert package_version("fastmcp") == server.FASTMCP_VERSION == "4.0.0b3"
    mcp_version = package_version("mcp")
    assert int(mcp_version.split(".", 1)[0]) >= 2

    from mcp_types.version import (
        HANDSHAKE_PROTOCOL_VERSIONS,
        LATEST_PROTOCOL_VERSION,
        MODERN_PROTOCOL_VERSIONS,
    )

    assert LATEST_PROTOCOL_VERSION == "2026-07-28"
    assert MODERN_PROTOCOL_VERSIONS == ("2026-07-28",)
    assert "2025-11-25" in HANDSHAKE_PROTOCOL_VERSIONS


def test_generated_mcp_catalogue_uses_current_protocol_and_wire_annotations() -> None:
    discovery = json.loads((REPO_DIR / "mcp.json").read_text(encoding="utf-8"))

    assert discovery["mcp_version"] == "2026-07-28"
    assert {tool["name"] for tool in discovery["tools"]} == set(TOOL_PARAMETERS)
    assert all(
        tool.get("annotations") == EXPECTED_TOOL_ANNOTATIONS
        for tool in discovery["tools"]
    )


def test_machine_facing_identity_is_canonical_across_discovery_surfaces() -> None:
    """Pin the product identity used by registries and runtime metadata."""
    mcp_document = json.loads((REPO_DIR / "mcp.json").read_text(encoding="utf-8"))
    agent_document = json.loads((REPO_DIR / "agent.json").read_text(encoding="utf-8"))
    server_document = json.loads((REPO_DIR / "server.json").read_text(encoding="utf-8"))

    assert server.mcp.name == "DataPulse"
    assert server.TOOL_META["publisher"] == "DataPulse"
    assert mcp_document["server"]["name"] == "DataPulse"
    assert agent_document["name"] == "DataPulse"
    assert server_document["title"] == "DataPulse"
    for document in (mcp_document, agent_document, server_document):
        assert "DataPulse MY" not in json.dumps(document)


async def test_prioritized_tool_metadata_routes_agents_without_overclaiming() -> None:
    """Pin discovery triggers, evidence limits, and generated MCP parity."""
    tools = {tool.name: tool for tool in await server.mcp.list_tools()}
    generated = {
        tool["name"]: tool
        for tool in json.loads((REPO_DIR / "mcp.json").read_text(encoding="utf-8"))["tools"]
    }

    for tool_name, required_phrases in PRIORITIZED_TOOL_METADATA.items():
        metadata = tools[tool_name]
        assert metadata.title == EXPECTED_TOOL_TITLES[tool_name]
        assert all(phrase in metadata.description for phrase in required_phrases)
        assert not re.search(r"\b\d+ Malaysian public datasets", metadata.description)
        assert generated[tool_name]["description"] == metadata.description
        assert generated[tool_name]["inputSchema"] == metadata.parameters

    assert "search_datasets → verify_dataset → get_evidence or get_provenance" in server.mcp.instructions
    assert "unknown-freshness requires abstention or an explicitly qualified answer" in server.mcp.instructions
    assert "not semantic truth of every upstream value" in server.mcp.instructions
    assert "offline signed-attestation verification is distinct from live transport verification" in server.mcp.instructions

    assert tools["search_datasets"].parameters["properties"]["query"]["examples"] == [
        "Malaysian public data inflation"
    ]
    assert tools["get_provenance"].parameters["properties"]["dataset_ids"]["examples"] == [
        ["fuelprice", "pricecatcher"]
    ]
    for tool_name in ("get_evidence", "verify_evidence", "verify_dataset"):
        assert tools[tool_name].parameters["properties"]["dataset_id"]["examples"] == [
            "fuelprice"
        ]
    assert tools["verify_attestation"].parameters["properties"]["reference"]["examples"] == [
        "fuelprice",
        "attestations/2026-08-15/fuelprice.json",
    ]


async def test_modern_and_legacy_clients_preserve_discovery_surface_and_cache_hints() -> None:
    async with Client(server.mcp) as modern:
        tools = await modern.list_tools_mcp()
        resources = await modern.list_resources_mcp()
        templates = await modern.list_resource_templates_mcp()
        index = await modern.read_resource_mcp("datapulse://index")

        assert modern.protocol_version == "2026-07-28"
        assert modern.server_info.name == "DataPulse"
        assert "official Malaysian" in modern.instructions
        assert not re.search(r"\b\d+ official Malaysian", modern.instructions)
        assert "search_datasets → verify_dataset → get_evidence or get_provenance." in modern.instructions
        assert "can be not_verifiable;" in modern.instructions
        assert "unknown-freshness requires abstention" in modern.instructions
        assert "not semantic truth of every upstream value." in modern.instructions
        capabilities = modern.server_capabilities.model_dump(by_alias=True, exclude_none=True)
        assert {"tools", "resources", "prompts"} <= set(capabilities)
        for result in (tools, resources, templates, index):
            assert result.ttl_ms == 300_000
            assert result.cache_scope == "public"

        assert len(tools.tools) == 19
        assert len(resources.resources) == 8
        assert len(templates.resource_templates) == 2

    async with Client(server.mcp, mode="legacy") as legacy:
        assert legacy.protocol_version == "2025-11-25"
        assert len(await legacy.list_tools()) == 19
        assert len(await legacy.list_resources()) == 8
        assert len(await legacy.list_resource_templates()) == 2


def install_attestation_fixture(monkeypatch: pytest.MonkeyPatch, *, tamper: str | None = None, anchored: bool = True) -> None:
    private = Ed25519PrivateKey.generate()
    public64 = base64.b64encode(private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()
    previous = "0" * 64
    payload = {"schema":"datapulse/v1/probe-attestation","date":"2026-08-15","observed_at":"2026-08-15T00:00:00Z","dataset_id":"sample","source_url":"https://example.test/data","observed_request_url":"https://example.test/data","access_dependency":"direct","probe_count_14d":1,"probe_count_24h":1,"last_status":"fresh","last_staleness_days":0,"content_fingerprint":None,"browser_receipt":{"available":False,"reason":None},"previous_chain_head":previous,"key_id":"ed25519-test","signer_pubkey_base64":public64}
    canonical = server._canonical_json
    link = hashlib.sha256(bytes.fromhex(previous) + canonical(payload)).hexdigest()
    envelope = {"schema":"datapulse/v1/probe-attestation-envelope","payload":payload,"signature_base64":base64.b64encode(private.sign(canonical(payload))).decode(),"chain_link":link,"verification_level":"L1-capable"}
    if tamper == "signature_base64": envelope["signature_base64"] = "A" * 88
    if tamper == "chain_link": envelope["chain_link"] = "0" * 64
    links = [{"dataset_id":"sample","chain_link":link}]
    head_payload = {"schema":"datapulse/v1/daily-chain-head","date":"2026-08-15","previous_chain_head":previous,"dataset_count":1,"dataset_links_sha256":hashlib.sha256(canonical(links)).hexdigest(),"key_id":"ed25519-test"}
    head_value = hashlib.sha256(bytes.fromhex(previous) + canonical(head_payload)).hexdigest()
    head = {"schema":"datapulse/v1/daily-chain-head-envelope","payload":head_payload,"signature_base64":base64.b64encode(private.sign(canonical(head_payload))).decode(),"chain_head":head_value,"dataset_links":links,"anchor":{"tag":None,"commit":None,"anchored":False}}
    index = {"schema":"datapulse/v1/attestation-index","date":"2026-08-15","chain_head_ref":"attestations/2026-08-15/chain_head.json","attestations":{"sample":"attestations/2026-08-15/sample.json"}}
    scores = {"schema":"datapulse/v1/trust-scores","methodology_version":3,"datasets":[{"dataset_id":"sample","methodology_version":3,"score":90.0,"components":{"freshness":90},"component_availability":{"freshness":{"available":True,"reason":"classified"}},"observed_at":payload["observed_at"]}]}
    registry = {"schema":"datapulse/v2/probe-key-registry","keys":[{"key_id":"ed25519-test","algorithm":"Ed25519","public_key_base64":public64,"not_before":"2026-01-01T00:00:00Z","not_after":"2099-01-01T00:00:00Z","status":"active"}]}
    chain_index = {"schema":"datapulse/v1/chain-index","heads":{head_value:"attestations/2026-08-15/chain_head.json"},"anchors":({head_value:{"tag":"v0.8.0","commit":"a"*40}} if anchored else {})}
    async def load_attestations(): return index, head, scores
    async def fetch(path: str): return {"attestations/2026-08-15/sample.json":envelope,"attestations/2026-08-15/chain_head.json":head,".well-known/datapulse-probe-keys.json":registry,"attestations/chain-index.json":chain_index}[path]
    monkeypatch.setattr(server, "_load_attestations", load_attestations)
    monkeypatch.setattr(server, "_fetch_json", fetch)


async def test_verify_attestation_l1_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    install_attestation_fixture(monkeypatch)
    result = await server.verify_attestation("sample", False)
    assert result["levels"]["L1"]["satisfied"] is True
    assert result["levels"]["L2"]["covered"] is False and result["levels"]["L3"]["covered"] is False


async def test_verify_attestation_call_tool_returns_verification_levels(monkeypatch: pytest.MonkeyPatch) -> None:
    install_attestation_fixture(monkeypatch)

    async with Client(server.mcp) as client:
        result = await client.call_tool(
            "verify_attestation", {"reference": "sample", "replay_chain": False}
        )

    assert result.data["dataset_id"] == "sample"
    assert result.data["levels"]["L1"]["satisfied"] is True
    assert result.data["levels"]["L3"]["covered"] is False


@pytest.mark.parametrize("field", ["signature_base64", "chain_link"])
async def test_verify_attestation_l1_rejects_tamper(monkeypatch: pytest.MonkeyPatch, field: str) -> None:
    install_attestation_fixture(monkeypatch, tamper=field)
    assert (await server.verify_attestation("sample", False))["levels"]["L1"]["satisfied"] is False


async def test_verify_attestation_l2_replays_to_anchor(monkeypatch: pytest.MonkeyPatch) -> None:
    install_attestation_fixture(monkeypatch)
    async def valid_git_anchor(anchor: dict, expected_head: str) -> bool: return True
    monkeypatch.setattr(server, "_verify_git_anchor", valid_git_anchor)
    result = await server.verify_attestation("sample", True)
    assert result["levels"]["L2"]["covered"] is True and result["levels"]["L2"]["satisfied"] is True


async def test_trust_verdict_is_join_only(monkeypatch: pytest.MonkeyPatch) -> None:
    install_attestation_fixture(monkeypatch)
    async def catalogue(): return ({"datasets":[{"id":"sample","name":"Sample","source":"Agency"}]}, {"checked_at":"2026-08-15T00:00:00Z","datasets":[{"dataset_id":"sample","status":"fresh","last_checked":"2026-08-15T00:00:00Z"}]})
    async def trends(): return {"datasets":[{"dataset_id":"sample","trend":"stable"}]}
    async def drift(): return {"datasets":[{"dataset_id":"sample","verdict":"stable"}]}
    async def recon(): return {"groups":[]}
    monkeypatch.setattr(server, "_load_catalogue", catalogue); monkeypatch.setattr(server, "_load_trends", trends); monkeypatch.setattr(server, "_load_drift", drift); monkeypatch.setattr(server, "_load_reconciliation", recon)
    result = await server.trust_verdict("sample")
    assert result["score"]["methodology_version"] == 3
    assert result["score"]["component_availability"] == {"freshness":{"available":True,"reason":"classified"}}
    assert result["verified_live_at"] is None


async def test_trust_verdict_call_tool_joins_published_records(monkeypatch: pytest.MonkeyPatch) -> None:
    install_attestation_fixture(monkeypatch)

    async def catalogue():
        return (
            {"datasets": [{"id": "sample", "name": "Sample", "source": "Agency"}]},
            {"checked_at": "2026-08-15T00:00:00Z", "datasets": [{"dataset_id": "sample", "status": "fresh", "last_checked": "2026-08-15T00:00:00Z"}]},
        )

    async def trends():
        return {"datasets": [{"dataset_id": "sample", "trend": "stable"}]}

    async def drift():
        return {"datasets": [{"dataset_id": "sample", "verdict": "stable"}]}

    async def recon():
        return {"groups": []}

    monkeypatch.setattr(server, "_load_catalogue", catalogue)
    monkeypatch.setattr(server, "_load_trends", trends)
    monkeypatch.setattr(server, "_load_drift", drift)
    monkeypatch.setattr(server, "_load_reconciliation", recon)

    async with Client(server.mcp) as client:
        result = await client.call_tool("trust_verdict", {"dataset_id": "sample"})

    assert result.data["dataset_id"] == "sample"
    assert result.data["score"]["methodology_version"] == 3
    assert result.data["evidence"]["trend"] == {"dataset_id": "sample", "trend": "stable"}


async def test_find_schema_drift_filters_limits_and_ranks(monkeypatch: pytest.MonkeyPatch) -> None:
    manifest = {"datasets": [{"id": "structural", "name": "Structural"}, {"id": "record", "name": "Record"}, {"id": "stable", "name": "Stable"}]}
    base = {"shape_changed_recently": False, "shape_change_count": 0, "last_shape_change_at": None, "column_count_changed": False, "column_change_count": 0, "record_trend": "stable", "record_change_pct": 0.0, "record_count": 100, "column_count": 2, "expected_record_count": 100, "record_count_within_tolerance": True, "reason": "fixture"}
    drift = {"schema": "datapulse/v1/dataset-drift", "datasets": [{**base, "dataset_id": "record", "verdict": "record_count_drift", "record_count_within_tolerance": False}, {**base, "dataset_id": "structural", "verdict": "drift_detected", "shape_changed_recently": True, "shape_change_count": 2}, {**base, "dataset_id": "stable", "verdict": "stable"}]}
    async def fake_load_manifest() -> dict: return manifest
    async def fake_load_drift() -> dict: return drift
    monkeypatch.setattr(server, "_load_manifest", fake_load_manifest)
    monkeypatch.setattr(server, "_load_drift", fake_load_drift)
    async with Client(server.mcp) as client:
        all_drift = await client.call_tool("find_schema_drift", {"limit": 50})
        structural = await client.call_tool("find_schema_drift", {"limit": 1, "min_change_count": 1})
    assert [row["id"] for row in all_drift.data] == ["structural", "record"]
    assert [row["id"] for row in structural.data] == ["structural"]
    assert set(all_drift.data[0]) == {"id", "title", "verdict", "shape_changed_recently", "shape_change_count", "last_shape_change_at", "column_count_changed", "column_change_count", "record_trend", "record_change_pct", "record_count", "column_count", "expected_record_count", "record_count_within_tolerance", "reason"}


async def test_schema_drift_tool_matches_live_artifact(live_drift: dict) -> None:
    expected = sum(row["verdict"] in {"drift_detected", "record_count_drift"} for row in live_drift["datasets"])
    async with Client(server.mcp) as client:
        result = await client.call_tool("find_schema_drift", {"limit": 200})
    assert len(result.data) == min(expected, 200)


async def test_drift_resource_returns_complete_published_artifact(live_drift: dict) -> None:
    async with Client(server.mcp) as client:
        result = await client.read_resource("datapulse://drift")
    assert json.loads(result[0].text) == live_drift


async def test_load_drift_rejects_unsupported_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_fetch_json(path: str) -> dict:
        assert path == "health/drift.json"
        return {"schema": "wrong", "datasets": []}
    monkeypatch.setattr(server, "_fetch_json", fake_fetch_json)
    with pytest.raises(ValueError, match="unsupported schema"):
        await LOAD_DRIFT()


async def test_load_drift_reports_missing_publication(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_fetch_json(path: str) -> dict:
        request = httpx.Request("GET", f"https://example.test/{path}")
        response = httpx.Response(404, request=request)
        raise httpx.HTTPStatusError("missing", request=request, response=response)
    monkeypatch.setattr(server, "_fetch_json", fake_fetch_json)
    with pytest.raises(RuntimeError, match="Pages deployment completes"):
        await LOAD_DRIFT()


async def test_check_reconciliation_resolves_id_and_exact_name(monkeypatch: pytest.MonkeyPatch) -> None:
    manifest = {"datasets": [{"id": "alpha", "name": "Alpha Dataset"}, {"id": "beta", "name": "Beta Dataset"}]}
    group = {"group_key": "seed:pair", "verdict": "discrepancy", "members": [{"id": "alpha"}, {"id": "beta"}]}
    reconciliation = {"schema": "datapulse/v1/dataset-reconciliation", "groups": [group]}
    async def fake_load_manifest() -> dict: return manifest
    async def fake_load_reconciliation() -> dict: return reconciliation
    monkeypatch.setattr(server, "_load_manifest", fake_load_manifest)
    monkeypatch.setattr(server, "_load_reconciliation", fake_load_reconciliation)
    async with Client(server.mcp) as client:
        by_id = await client.call_tool("check_reconciliation", {"dataset_name": "alpha"})
        by_name = await client.call_tool("check_reconciliation", {"dataset_name": "Alpha Dataset"})
    assert by_id.data == {"matched_dataset_id": "alpha", "group": group}
    assert by_name.data == by_id.data


async def test_check_reconciliation_returns_single_source(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_load_manifest() -> dict: return {"datasets": [{"id": "only", "name": "Only Dataset"}]}
    async def fake_load_reconciliation() -> dict: return {"schema": "datapulse/v1/dataset-reconciliation", "groups": []}
    monkeypatch.setattr(server, "_load_manifest", fake_load_manifest)
    monkeypatch.setattr(server, "_load_reconciliation", fake_load_reconciliation)
    async with Client(server.mcp) as client:
        result = await client.call_tool("check_reconciliation", {"dataset_name": "only"})
    assert result.data["matched_dataset_id"] == "only"
    assert result.data["verdict"] == "single_source"
    assert result.data["group"] is None


async def test_reconciliation_tool_matches_live_exact_url_group(live_reconciliation: dict) -> None:
    expected = next(group for group in live_reconciliation["groups"] if {member["id"] for member in group["members"]} == {"interestrates", "dgm_interest_rates"})
    async with Client(server.mcp) as client:
        result = await client.call_tool("check_reconciliation", {"dataset_name": "interestrates"})
    assert result.data["matched_dataset_id"] == "interestrates"
    assert result.data["group"] == expected
    assert expected["grouping_method"] == "exact_url"


async def test_reconciliation_resource_returns_complete_published_artifact(live_reconciliation: dict) -> None:
    async with Client(server.mcp) as client:
        result = await client.read_resource("datapulse://reconciliation")
    assert json.loads(result[0].text) == live_reconciliation


async def test_load_reconciliation_rejects_unsupported_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_fetch_json(path: str) -> dict:
        assert path == "health/reconciliation.json"
        return {"schema": "wrong", "groups": []}
    monkeypatch.setattr(server, "_fetch_json", fake_fetch_json)
    with pytest.raises(ValueError, match="unsupported schema"):
        await LOAD_RECONCILIATION()


async def test_load_reconciliation_reports_missing_publication(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_fetch_json(path: str) -> dict:
        request = httpx.Request("GET", f"https://example.test/{path}")
        response = httpx.Response(404, request=request)
        raise httpx.HTTPStatusError("missing", request=request, response=response)
    monkeypatch.setattr(server, "_fetch_json", fake_fetch_json)
    with pytest.raises(RuntimeError, match="Pages deployment completes"):
        await LOAD_RECONCILIATION()


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="module")
def live_data() -> tuple[dict, dict]:
    return (
        json.loads((REPO_DIR / "datapulse.json").read_text(encoding="utf-8")),
        json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8")),
    )


@pytest.fixture(scope="module")
def live_trends() -> dict:
    return json.loads((REPO_DIR / "health/trends.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def live_drift() -> dict:
    return json.loads((REPO_DIR / "health/drift.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def live_reconciliation() -> dict:
    return json.loads((REPO_DIR / "health/reconciliation.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def local_catalogue(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    server._VERIFY_CACHE.clear()
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path / "usage"))
    manifest = json.loads((REPO_DIR / "datapulse.json").read_text(encoding="utf-8"))
    health = json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8"))
    trends = json.loads((REPO_DIR / "health/trends.json").read_text(encoding="utf-8"))
    drift = json.loads((REPO_DIR / "health/drift.json").read_text(encoding="utf-8"))
    reconciliation = json.loads((REPO_DIR / "health/reconciliation.json").read_text(encoding="utf-8"))

    async def fake_load_catalogue() -> tuple[dict, dict]:
        return manifest, health

    async def fake_load_manifest() -> dict:
        return manifest

    async def fake_load_health() -> dict:
        return health

    async def fake_load_trends() -> dict:
        return trends

    async def fake_load_drift() -> dict:
        return drift

    async def fake_load_reconciliation() -> dict:
        return reconciliation

    monkeypatch.setattr(server, "_load_catalogue", fake_load_catalogue)
    monkeypatch.setattr(server, "_load_manifest", fake_load_manifest)
    monkeypatch.setattr(server, "_load_health", fake_load_health)
    monkeypatch.setattr(server, "_load_trends", fake_load_trends)
    monkeypatch.setattr(server, "_load_drift", fake_load_drift)
    monkeypatch.setattr(server, "_load_reconciliation", fake_load_reconciliation)


async def test_tool_schemas_are_agent_ready(live_data: tuple[dict, dict]) -> None:
    manifest, _ = live_data
    tools = {tool.name: tool for tool in await server.mcp.list_tools()}

    assert set(tools) == set(TOOL_PARAMETERS)
    for tool_name, parameter_names in TOOL_PARAMETERS.items():
        schema = tools[tool_name].parameters
        assert "required" in schema
        assert set(schema["properties"]) == parameter_names
        assert (
            tools[tool_name].annotations.model_dump(by_alias=True, exclude_none=True)
            == EXPECTED_TOOL_ANNOTATIONS
        )
        for parameter in schema["properties"].values():
            assert parameter["description"]
            assert "e.g." in parameter["description"]

    assert tools["find_stale"].parameters["required"] == []
    assert tools["find_anomalies"].parameters["required"] == []
    assert tools["find_deteriorating"].parameters["required"] == []
    assert tools["find_recovering"].parameters["required"] == []
    assert tools["find_unreliable"].parameters["required"] == []
    assert tools["find_schema_drift"].parameters["required"] == []
    assert tools["find_schema_drift"].parameters["properties"]["limit"]["examples"] == [10, 50]
    assert tools["find_schema_drift"].parameters["properties"]["min_change_count"]["examples"] == [0, 1]
    assert tools["check_reconciliation"].parameters["required"] == ["dataset_name"]
    assert tools["check_reconciliation"].parameters["properties"]["dataset_name"]["examples"] == ["interestrates", "Monthly Interest Rates"]
    assert tools["find_deteriorating"].parameters["properties"]["limit"]["examples"] == [10, 50]
    assert tools["find_deteriorating"].parameters["properties"]["min_anomaly_rate"]["examples"] == [25.0, 50.0]
    assert tools["find_recovering"].parameters["properties"]["limit"]["examples"] == [10, 50]
    assert tools["get_provenance"].parameters["properties"]["dataset_ids"][
        "examples"
    ] == [["fuelprice", "pricecatcher"]]
    assert tools["get_evidence"].parameters["required"] == ["dataset_id"]
    assert tools["verify_evidence"].parameters["required"] == ["dataset_id"]
    assert tools["verify_dataset"].parameters["required"] == ["dataset_id"]
    assert tools["get_freshness_summary"].parameters["required"] == []
    assert tools["get_evidence"].parameters["properties"]["dataset_id"]["examples"] == ["fuelprice"]
    assert tools["verify_evidence"].parameters["properties"]["dataset_id"]["examples"] == ["fuelprice"]
    assert tools["verify_dataset"].parameters["properties"]["dataset_id"]["examples"] == ["fuelprice"]
    assert tools["search_datasets"].parameters["properties"]["query"]["examples"] == [
        "Malaysian public data inflation"
    ]
    assert tools["search_datasets"].parameters["properties"]["licence"]["examples"] == [
        "CC BY 4.0",
        "Open Government Licence (Malaysia)",
    ]
    assert tools["search_datasets"].parameters["properties"]["source"]["examples"] == [
        "OpenDOSM",
        "data.gov.my",
        "MET Malaysia",
    ]
    assert tools["get_dataset"].parameters["properties"]["dataset_id"]["examples"] == [
        "dosm_cpi_state"
    ]
    assert tools["find_stale"].parameters["properties"]["max_age_hours"]["examples"] == [
        24,
        72,
    ]
    assert tools["find_anomalies"].parameters["properties"]["limit"]["examples"] == [
        10,
        50,
    ]
    assert tools["find_anomalies"].parameters["properties"]["mode"]["examples"] == [
        "rolling_14d",
        "cadence_fallback",
    ]
    assert tools["find_anomalies"].parameters["properties"]["min_reliability"][
        "examples"
    ] == ["A", "C"]
    assert tools["find_unreliable"].parameters["properties"]["limit"][
        "examples"
    ] == [10, 50]
    assert tools["find_unreliable"].parameters["properties"]["at_or_below_grade"][
        "examples"
    ] == ["C", "F"]
    assert tools["find_by_licence"].parameters["properties"]["licence"]["examples"] == [
        "Creative Commons Attribution 4.0",
        "CC BY 4.0",
        "OGL",
    ]
    assert not re.search(r"\b\d+ Malaysian public datasets", tools["search_datasets"].description)


async def test_tools_list_exposes_display_and_publisher_metadata() -> None:
    async with Client(server.mcp) as client:
        listed_tools = await client.list_tools()

    tools = {tool.name: tool for tool in listed_tools}
    assert set(tools) == set(EXPECTED_TOOL_TITLES)

    for tool_name, expected_title in EXPECTED_TOOL_TITLES.items():
        payload = tools[tool_name].model_dump(by_alias=True, exclude_none=True)
        assert payload["title"] == expected_title
        assert payload["icons"] == [
            {
                "src": "https://www.data-pulse.my/badges/status-fresh.svg",
                "mimeType": "image/svg+xml",
                "sizes": ["110x20"],
            }
        ]
        assert payload["_meta"] == {
                "publisher": "DataPulse",
            "publisher_url": "https://www.data-pulse.my/",
            "version": server.SOURCE_VERSION_STRING,
            "repository_url": "https://github.com/r3dz4r/datapulse-my",
            "fastmcp": {"tags": []},
        }
        assert "dataset_count" not in payload["_meta"]


def test_website_origin_defaults_match_public_surface_contract() -> None:
    website = json.loads(
        (REPO_DIR / "config/public-surfaces.json").read_text(encoding="utf-8")
    )["origins"]["website"]

    assert server.DATA_BASE == website
    assert server.TOOL_ICONS[0].src == f"{website}/badges/status-fresh.svg"
    assert server.TOOL_META["publisher_url"] == f"{website}/"


def test_dataset_count_is_derived_from_manifest(tmp_path: Path) -> None:
    manifest_path = tmp_path / "datapulse.json"
    manifest_path.write_text(
        json.dumps({"datasets": [{"id": "one"}, {"id": "two"}]}),
        encoding="utf-8",
    )

    assert server._manifest_dataset_count(manifest_path) == 2


def test_dataset_count_follows_published_manifest_redirect(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    class RedirectedManifestResponse:
        def raise_for_status(self) -> None:
            return None

        content = b'{"datasets":[{"id":"redirected"}]}'

    def fake_get(url: str, *, timeout: float, follow_redirects: bool):
        assert url == f"{server.DATA_BASE}/datapulse.json"
        assert timeout == server.UPSTREAM_TIMEOUT
        assert follow_redirects is True
        return RedirectedManifestResponse()

    monkeypatch.setattr(server.httpx, "get", fake_get)

    assert server._manifest_dataset_count(tmp_path / "missing.json") == 1


@pytest.mark.anyio
async def test_fetch_json_follows_redirects(monkeypatch: pytest.MonkeyPatch) -> None:
    # Force the network path so this exercises redirect handling, not the
    # colocated-artefact fast path.
    monkeypatch.setenv("DATAPULSE_DISABLE_LOCAL_ARTIFACTS", "1")

    class RedirectedResponse:
        def raise_for_status(self) -> None:
            return None

        async def __aenter__(self) -> "RedirectedResponse":
            return self

        async def __aexit__(self, *exc) -> None:
            return None

        async def aiter_bytes(self):
            yield b'{"ok": true}'

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs) -> None:
            self.timeout = kwargs.get("timeout")

        async def __aenter__(self) -> "FakeAsyncClient":
            return self

        async def __aexit__(self, *exc) -> None:
            return None

        def stream(self, method: str, url: str, **kwargs) -> RedirectedResponse:
            assert method == "GET"
            assert url == f"{server.DATA_BASE}/datapulse.json"
            assert kwargs.get("follow_redirects") is True
            return RedirectedResponse()

    monkeypatch.setattr(server.httpx, "AsyncClient", FakeAsyncClient)

    result = await server._fetch_json("datapulse.json")
    assert result == {"ok": True}


async def test_search_datasets_returns_ranked_live_results() -> None:
    async with Client(server.mcp) as client:
        result = await client.call_tool(
            "search_datasets",
            {"query": "labour state", "licence": "CC BY 4.0", "source": "OpenDOSM"},
        )

    assert result.data["results"]
    assert len(result.data["results"]) <= 10
    assert set(result.data["results"][0]) == {
        "id",
        "title",
        "source",
        "licence",
        "status",
        "score",
        "matched_on",
    }
    scores = [item["score"] for item in result.data["results"]]
    assert scores == sorted(scores, reverse=True)
    assert all("OpenDOSM" in item["source"] for item in result.data["results"])
    assert all(item["licence"] == "Creative Commons Attribution 4.0" for item in result.data["results"])


async def test_tool_call_logs_aggregate_safe_terminal_evidence(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("INFO", logger=server.logger.name)

    async with Client(server.mcp) as client:
        await client.call_tool("search_datasets", {"query": "fuel"})

    records = [record.getMessage() for record in caplog.records if record.name == server.logger.name]
    tool_logs = [record for record in records if record.startswith("mcp-tool:")]
    assert len(tool_logs) == 1
    journal = json.loads(tool_logs[0].partition(":")[2].lstrip())
    assert journal["event"] == "mcp_tool_terminal"
    assert journal["tool"] == "search_datasets"
    assert journal["outcome"] == "success"
    assert isinstance(journal["latency_ms"], int)
    assert not {"query", "ip", "legacy_id", "request_id", "session_id", "client"} & set(journal)
    assert server._sanitise_tool_arg({"api_key": "should-not-appear"}) == {
        "api_key": "[REDACTED]"
    }


async def test_unknown_tool_call_records_validation_error_not_internal(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A call naming a tool the server does not expose is a caller error.

    Driven through a real in-memory FastMCP client so the middleware observes
    the exception FastMCP actually raises (``NotFoundError``), rather than a
    hand-raised stand-in. The usage ledger must classify it as
    ``validation_error``; classifying it as ``internal_error`` reports a
    caller mistake as a server fault.
    """
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))

    async with Client(server.mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool("no_such_tool_for_notfound_classification", {})

    records = [
        json.loads(line)
        for path in tmp_path.glob("*.jsonl")
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    error_records = [record for record in records if record.get("outcome") == "error"]
    assert len(error_records) == 1
    record = error_records[0]
    assert record["tool"] == "no_such_tool_for_notfound_classification"
    assert record["error"]["classification"] == "validation_error"
    assert record["error"]["classification"] != "internal_error"


class _ASGIResponse:
    def __init__(self, status: int = 200, body: bytes = b"ok") -> None:
        self.status = status
        self.body = body

    async def __call__(self, scope: dict, receive: object, send: object) -> None:
        await send({
            "type": "http.response.start",
            "status": self.status,
            "headers": [(b"content-type", b"text/plain")],
        })
        await send({"type": "http.response.body", "body": self.body})


async def _run_asgi_request(
    app: object,
    *,
    path: str = "/mcp",
    status: int = 200,
    body: bytes = b"ok",
    client: tuple[str, int] | None = None,
) -> list[dict]:
    sent: list[dict] = []

    async def receive() -> dict:
        return {"type": "http.request", "body": b"private body"}

    async def send(message: dict) -> None:
        sent.append(message)

    response_app = _ASGIResponse(status=status, body=body) if app == "response" else app
    await response_app(
        {"type": "http", "method": "POST", "path": path, "headers": [], "client": client},
        receive,
        send,
    )
    return sent


async def test_http_correlation_adds_opaque_response_header_and_safe_journal(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("INFO", logger=server.logger.name)
    sent = await _run_asgi_request(
        server.HTTPRequestCorrelationMiddleware(_ASGIResponse(status=204, body=b"private body")),
        client=("8.8.8.8", 45678),
    )

    headers = dict(sent[0]["headers"])
    request_id = headers[b"x-datapulse-request-id"].decode()
    assert re.fullmatch(r"[0-9a-f]{32}", request_id)
    assert sent[0]["status"] == 204
    assert sent[1]["body"] == b"private body"
    http_logs = [
        record.getMessage()
        for record in caplog.records
        if record.name == server.logger.name and record.getMessage().startswith("mcp-http:")
    ]
    assert len(http_logs) == 1
    journal = json.loads(http_logs[0].partition(":")[2].lstrip())
    assert set(journal) == {
        "event", "ts", "http_request_id", "client_host", "client_class", "method", "path", "status"
    }
    assert journal == {
        "event": "mcp_http",
        "ts": journal["ts"],
        "http_request_id": request_id,
        "client_host": "8.8.8.8",
        "client_class": "routable",
        "method": "POST",
        "path": "/mcp",
        "status": 204,
    }
    serialized = json.dumps(journal)
    for forbidden in ("127.0.0.1", "x-secret", "private body", "arguments", "identity", "cookie"):
        assert forbidden not in serialized


@pytest.mark.parametrize(
    ("client", "expected_host", "expected_class"),
    [
        (("127.0.0.1", 12345), "127.0.0.1", "loopback"),
        (("10.0.0.1", 12345), "10.0.0.1", "private/link-local"),
        (("not-an-address", 12345), None, "absent"),
        (None, None, "absent"),
    ],
)
async def test_http_correlation_journal_carries_client_origin_and_class(
    client: tuple[str, int] | None,
    expected_host: str | None,
    expected_class: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("INFO", logger=server.logger.name)
    await _run_asgi_request(
        server.HTTPRequestCorrelationMiddleware(_ASGIResponse()),
        client=client,
    )

    journal = json.loads(next(
        record.getMessage().partition(":")[2].lstrip()
        for record in caplog.records
        if record.name == server.logger.name and record.getMessage().startswith("mcp-http:")
    ))
    assert journal["client_host"] == expected_host
    assert journal["client_class"] == expected_class


async def test_http_correlation_links_tool_records_and_is_absent_outside_http(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    caplog.set_level("INFO", logger=server.logger.name)
    request_id = "a" * 32
    token = server.HTTP_REQUEST_ID.set(request_id)
    try:
        context = SimpleNamespace(
            message=SimpleNamespace(name="search_datasets", arguments={"query": "fuel"}),
            timestamp=datetime.now(timezone.utc),
        )
        await server.ToolUsageLoggingMiddleware().on_call_tool(context, lambda _: _result({"count": 1}))
    finally:
        server.HTTP_REQUEST_ID.reset(token)

    record = json.loads(next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8"))
    journal = json.loads(next(
        log.getMessage().partition(":")[2].lstrip()
        for log in caplog.records
        if log.name == server.logger.name and log.getMessage().startswith("mcp-tool:")
    ))
    assert record["http_request_id"] == request_id
    assert not {"client_host", "client_class", "client_ip"}.intersection(record)
    assert journal["http_request_id"] == request_id

    isolated_path = tmp_path / "isolated"
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(isolated_path))
    await server.ToolUsageLoggingMiddleware().on_call_tool(context, lambda _: _result({"count": 1}))
    isolated_record = json.loads(next(isolated_path.glob("*.jsonl")).read_text(encoding="utf-8"))
    assert "http_request_id" not in isolated_record
    isolated_journal = json.loads(next(
        log.getMessage().partition(":")[2].lstrip()
        for log in reversed(caplog.records)
        if log.name == server.logger.name and log.getMessage().startswith("mcp-tool:")
    ))
    assert "http_request_id" not in isolated_journal


async def test_http_telemetry_errors_preserve_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def broken_app(scope: dict, receive: object, send: object) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"still served"})

    def fail_log(*args: object, **kwargs: object) -> None:
        raise RuntimeError("telemetry sink unavailable")

    monkeypatch.setattr(server.logger, "info", fail_log)
    sent = await _run_asgi_request(server.HTTPRequestCorrelationMiddleware(broken_app))
    assert sent[0]["status"] == 200
    assert sent[1]["body"] == b"still served"
    assert any(name == b"x-datapulse-request-id" for name, _ in sent[0]["headers"])


async def test_http_correlation_resets_context_after_app_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def failing_app(scope: dict, receive: object, send: object) -> None:
        raise RuntimeError("request failed")

    caplog.set_level("INFO", logger=server.logger.name)
    with pytest.raises(RuntimeError, match="request failed"):
        await _run_asgi_request(server.HTTPRequestCorrelationMiddleware(failing_app))

    assert server.HTTP_REQUEST_ID.get() is None
    http_logs = [
        record.getMessage()
        for record in caplog.records
        if record.name == server.logger.name and record.getMessage().startswith("mcp-http:")
    ]
    assert len(http_logs) == 1
    assert json.loads(http_logs[0].partition(":")[2].lstrip())["status"] == 500


def test_installed_runtime_http_app_starts_with_starlette_middleware_wrapper() -> None:
    """Use the production venv, or CI's runner, to guard the startup contract."""
    production_python = Path("/home/redza/.local/share/datapulse-mcp/venv/bin/python")
    if production_python.is_file() and os.access(production_python, os.X_OK):
        runtime_python = production_python
        runtime_description = "production virtualenv"
    else:
        runtime_python = Path(sys.executable)
        runtime_description = "current test runner fallback"
    script = textwrap.dedent(
        """
        import asyncio
        import re
        import sys
        from pathlib import Path

        import httpx

        sys.path.insert(0, str(Path.cwd() / "mcp"))
        import server

        async def check() -> None:
            app = server.mcp.http_app(middleware=server.HTTP_MIDDLEWARE)
            async with app.router.lifespan_context(app):
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                    response = await client.get("/mcp")
            assert response.status_code < 500
            assert response.status_code not in {401, 403}
            assert "www-authenticate" not in response.headers
            assert re.fullmatch(r"[0-9a-f]{32}", response.headers["x-datapulse-request-id"])

        asyncio.run(check())
        """
    )
    result = subprocess.run(
        [str(runtime_python), "-c", script],
        cwd=REPO_DIR,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, f"{runtime_description} failed: {result.stderr}"


async def test_usage_jsonl_sink_is_aggregate_only_and_summary_ignores_legacy_identity(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    caplog.set_level("INFO", logger=server.logger.name)
    context = SimpleNamespace(message=SimpleNamespace(name="trust_verdict", arguments={
        "dataset_id": "fuelprice", "query": "private search phrase", "api_key": "secret",
        "legacy_id": "legacy-a", "client_ip": "127.0.0.1", "request_id": "request-1",
        "session_id": "session-1", "client": "client-1",
    }), timestamp=datetime.now(timezone.utc))
    result = await server.ToolUsageLoggingMiddleware().on_call_tool(context, lambda _: _result({"score": {"score": 92.0, "methodology_version": 2}}))
    assert result["score"]["score"] == 92.0
    record = json.loads(next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8"))
    # Default-deny allowlist: the success shape without HTTP correlation is
    # exactly the keys ToolUsageLoggingMiddleware.on_call_tool writes — any
    # unanticipated field (e.g. a caller-identity key like `client_name`)
    # fails here until it is added to the record and to this set deliberately.
    assert set(record) == {
        "ts",
        "schema_era",
        "tool",
        "args",
        "call_id",
        "process_instance_id",
        "result_summary",
        "outcome",
        "latency_ms",
    }
    assert record["args"] == {"dataset_id": "fuelprice", "query_present": True}
    assert record["schema_era"] == server.USAGE_LEDGER_SCHEMA_ERA
    assert record["outcome"] == "success"
    assert isinstance(record["latency_ms"], int)
    journal = json.loads(next(
        log.getMessage().partition(":")[2].lstrip()
        for log in caplog.records
        if log.name == server.logger.name and log.getMessage().startswith("mcp-tool:")
    ))
    assert record["call_id"] == journal["call_id"]
    assert record["process_instance_id"] == journal["process_instance_id"]
    assert record["process_instance_id"] == server.PROCESS_INSTANCE_ID
    serialized = json.dumps(record)
    for private_value in ("private search phrase", "secret", "legacy-a", "127.0.0.1", "request-1", "session-1", "client-1"):
        assert private_value not in serialized
    day = datetime.now(timezone.utc).date().isoformat()
    (tmp_path / "2026-08-01.jsonl").write_text(json.dumps({"legacy_id": "legacy-a", "tool": "search_datasets", "args": {}, "result_summary": {}}) + "\n", encoding="utf-8")
    (tmp_path / "2026-08-02.jsonl").write_text("\n".join(json.dumps(row) for row in [
        {"legacy_id": "legacy-a", "tool": "get_dataset", "args": {"dataset_id": "fuelprice"}, "result_summary": {}},
        {"legacy_id": "legacy-a", "tool": "trust_verdict", "args": {"dataset_id": "eperolehan-diklankan"}, "result_summary": {"score": 76}},
        {"legacy_id": "other", "tool": "trust_verdict", "args": {"dataset_id": "ignored"}, "result_summary": {"score": 100}},
    ]) + "\n", encoding="utf-8")
    (tmp_path / "2026-08-03.jsonl").write_text(json.dumps({"legacy_id": "other", "tool": "get_dataset", "args": {}, "result_summary": {}}) + "\n", encoding="utf-8")
    summary = await server.usage_summary("2026-08-01", "2026-08-03")
    assert summary == {"total_calls": 5, "by_outcome": {"unknown": 5}, "by_tool": {"search_datasets": 1, "get_dataset": 2, "trust_verdict": 2}, "by_dataset": {"fuelprice": 1, "eperolehan-diklankan": 1, "(unrecognised)": 3}, "trust_verdict_calls": 2, "trust_distribution": {"75-89": 1, "90-100": 1}}
    with pytest.raises(ValueError): await server.usage_summary("2026-08-03", "2026-08-02")
    with pytest.raises(ValueError): await server.usage_summary("invalid", day)


async def test_usage_summary_call_tool_aggregates_all_ledger_records(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    (tmp_path / "2026-08-01.jsonl").write_text(
        json.dumps({"legacy_id": "legacy-a", "tool": "get_dataset", "args": {"dataset_id": "fuelprice"}, "result_summary": {}}) + "\n",
        encoding="utf-8",
    )
    (tmp_path / "2026-08-02.jsonl").write_text(
        "\n".join(
            json.dumps(row)
            for row in [
                {"legacy_id": "legacy-a", "tool": "trust_verdict", "args": {"dataset_id": "eperolehan-diklankan"}, "result_summary": {"score": 92}},
                {"legacy_id": "other", "tool": "trust_verdict", "args": {"dataset_id": "ignored"}, "result_summary": {"score": 100}},
            ]
        ) + "\n",
        encoding="utf-8",
    )

    async with Client(server.mcp) as client:
        result = await client.call_tool(
            "usage_summary",
            {"since": "2026-08-01", "until": "2026-08-02"},
        )

    assert result.data == {
        "total_calls": 3,
        "by_outcome": {"unknown": 3},
        "by_tool": {"get_dataset": 1, "trust_verdict": 2},
        "by_dataset": {"fuelprice": 1, "eperolehan-diklankan": 1, "(unrecognised)": 1},
        "trust_verdict_calls": 2,
        "trust_distribution": {"90-100": 2},
    }


async def test_usage_summary_reports_zero_trust_verdict_calls_when_none_are_present(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    (tmp_path / "2026-08-01.jsonl").write_text(
        json.dumps({"tool": "get_dataset", "args": {"dataset_id": "fuelprice"}, "result_summary": {}}) + "\n",
        encoding="utf-8",
    )

    summary = await server.usage_summary("2026-08-01", "2026-08-01")

    assert summary["trust_verdict_calls"] == 0
    assert summary["trust_distribution"] == {}


async def test_usage_summary_counts_unscored_trust_verdict_records(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    (tmp_path / "2026-08-01.jsonl").write_text(
        "\n".join(
            json.dumps(row)
            for row in [
                {"tool": "trust_verdict", "args": {"dataset_id": "fuelprice"}, "result_summary": {}},
                {"tool": "trust_verdict", "args": {"dataset_id": "fuelprice"}, "result_summary": {"score": "unscored"}},
            ]
        ) + "\n",
        encoding="utf-8",
    )

    summary = await server.usage_summary("2026-08-01", "2026-08-01")

    assert summary["trust_verdict_calls"] == 2
    assert summary["trust_distribution"] == {}


async def test_unknown_dataset_id_is_not_republished(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    unknown_dataset_id = "not_a_real_dataset_xyz"
    (tmp_path / "2026-08-01.jsonl").write_text(
        json.dumps({"tool": "get_dataset", "args": {"dataset_id": unknown_dataset_id}, "result_summary": {}}) + "\n",
        encoding="utf-8",
    )

    async with Client(server.mcp) as client:
        result = await client.call_tool("usage_summary", {"since": "2026-08-01", "until": "2026-08-01"})

    assert unknown_dataset_id not in json.dumps(result.data)
    assert result.data["by_dataset"]["(unrecognised)"] > 0


async def test_known_dataset_id_still_counts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    (tmp_path / "2026-08-01.jsonl").write_text(
        json.dumps({"tool": "get_dataset", "args": {"dataset_id": "fuelprice"}, "result_summary": {}}) + "\n",
        encoding="utf-8",
    )

    async with Client(server.mcp) as client:
        result = await client.call_tool("usage_summary", {"since": "2026-08-01", "until": "2026-08-01"})

    assert result.data["by_dataset"] == {"fuelprice": 1}
    assert "(unrecognised)" not in result.data["by_dataset"]


async def test_counts_still_reconcile(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    (tmp_path / "2026-08-01.jsonl").write_text(
        "\n".join(
            json.dumps(record)
            for record in [
                {"tool": "get_dataset", "args": {"dataset_id": "fuelprice"}, "result_summary": {}},
                {"tool": "get_dataset", "args": {"dataset_id": "not_a_real_dataset_xyz"}, "result_summary": {}},
                {"tool": "search_datasets", "args": {}, "result_summary": {}},
            ]
        ) + "\n",
        encoding="utf-8",
    )

    async with Client(server.mcp) as client:
        result = await client.call_tool("usage_summary", {"since": "2026-08-01", "until": "2026-08-01"})

    assert sum(result.data["by_dataset"].values()) == result.data["total_calls"]


async def test_usage_middleware_records_one_terminal_error_and_reraises(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    caplog.set_level("INFO", logger=server.logger.name)
    context = SimpleNamespace(message=SimpleNamespace(name="search_datasets", arguments={"query": "private phrase", "limit": 4}), timestamp=datetime.now(timezone.utc))

    async def fail(_: object) -> None:
        raise ValueError("private phrase must not be logged")

    with pytest.raises(ValueError, match="private phrase"):
        await server.ToolUsageLoggingMiddleware().on_call_tool(context, fail)

    records = [json.loads(line) for line in next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8").splitlines()]
    assert len(records) == 1
    assert records[0] == {
        "ts": records[0]["ts"], "schema_era": server.USAGE_LEDGER_SCHEMA_ERA,
        "tool": "search_datasets", "args": {"query_present": True, "limit": 4},
        "result_summary": {}, "latency_ms": records[0]["latency_ms"], "outcome": "error",
        "error": {"classification": "validation_error", "message": "tool call failed"},
        "call_id": records[0]["call_id"],
        "process_instance_id": records[0]["process_instance_id"],
    }
    journal = json.loads(next(
        log.getMessage().partition(":")[2].lstrip()
        for log in caplog.records
        if log.name == server.logger.name and log.getMessage().startswith("mcp-tool:")
    ))
    assert records[0]["call_id"] == journal["call_id"]
    assert records[0]["process_instance_id"] == journal["process_instance_id"]
    assert records[0]["process_instance_id"] == server.PROCESS_INSTANCE_ID


async def test_usage_middleware_keeps_unknown_arguments_and_credentials_out_of_terminal_record(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    context = SimpleNamespace(message=SimpleNamespace(name="search_datasets", arguments={
        "query": "never persist this phrase", "api_key": "secret", "request_id": "request-1",
        "client": "caller", "limit": 2, "source": "OpenDOSM",
    }), timestamp=datetime.now(timezone.utc))

    await server.ToolUsageLoggingMiddleware().on_call_tool(context, lambda _: _result({"count": 1}))

    serialized = next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8")
    record = json.loads(serialized)
    assert record["args"] == {"source": "OpenDOSM", "limit": 2, "query_present": True}
    for forbidden in ("never persist this phrase", "secret", "request-1", "caller", "api_key", "request_id"):
        assert forbidden not in serialized


async def _result(value: dict) -> dict:
    return value


async def test_usage_ledger_populates_result_summary_from_real_trust_verdict_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    install_attestation_fixture(monkeypatch)

    async def catalogue():
        return (
            {"datasets": [{"id": "sample", "name": "Sample", "source": "Agency"}]},
            {"checked_at": "2026-08-15T00:00:00Z", "datasets": [{"dataset_id": "sample", "status": "fresh", "last_checked": "2026-08-15T00:00:00Z"}]},
        )

    async def trends():
        return {"datasets": [{"dataset_id": "sample", "trend": "stable"}]}

    async def drift():
        return {"datasets": [{"dataset_id": "sample", "verdict": "stable"}]}

    async def recon():
        return {"groups": []}

    monkeypatch.setattr(server, "_load_catalogue", catalogue)
    monkeypatch.setattr(server, "_load_trends", trends)
    monkeypatch.setattr(server, "_load_drift", drift)
    monkeypatch.setattr(server, "_load_reconciliation", recon)

    async with Client(server.mcp) as client:
        result = await client.call_tool("trust_verdict", {"dataset_id": "sample"})

    assert result.data["score"]["score"] == 90.0
    records = [json.loads(line) for line in next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8").splitlines()]
    trust_records = [record for record in records if record["tool"] == "trust_verdict"]
    assert len(trust_records) == 1
    trust_record = trust_records[0]
    assert trust_record["outcome"] == "success"
    assert trust_record["result_summary"] != {}
    assert isinstance(trust_record["result_summary"].get("score"), (int, float))
    assert isinstance(trust_record["result_summary"].get("methodology_version"), int)
    assert "facts" not in trust_record["result_summary"]

    day = trust_record["ts"][:10]
    summary = await server.usage_summary(day, day)
    assert summary["total_calls"] == 1
    assert summary["by_tool"] == {"trust_verdict": 1}
    assert summary["trust_distribution"] != {}
    assert summary["trust_distribution"] == {"90-100": 1}


async def test_usage_middleware_unwraps_tool_result_envelope(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    context = SimpleNamespace(message=SimpleNamespace(name="get_dataset", arguments={"dataset_id": "fuelprice"}), timestamp=datetime.now(timezone.utc))
    await server.ToolUsageLoggingMiddleware().on_call_tool(
        context,
        lambda _: _result(SimpleNamespace(structured_content=None, content=[SimpleNamespace(text=json.dumps({"count": 7, "status": "fresh"}))])),
    )
    await server.ToolUsageLoggingMiddleware().on_call_tool(
        context,
        lambda _: _result(SimpleNamespace(structured_content=None, content=[SimpleNamespace(text="not json")])),
    )
    records = [json.loads(line) for line in next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8").splitlines()]
    assert [record["outcome"] for record in records] == ["success", "success"]
    assert [record["result_summary"] for record in records] == [{"count": 7, "status": "fresh"}, {}]


async def test_usage_middleware_separates_upstream_read_failures_from_internal(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    context = SimpleNamespace(message=SimpleNamespace(name="trust_verdict", arguments={"dataset_id": "sample"}), timestamp=datetime.now(timezone.utc))

    async def fail_upstream(_: object) -> None:
        raise httpx.ConnectError("secret upstream diagnostic")

    with pytest.raises(httpx.ConnectError):
        await server.ToolUsageLoggingMiddleware().on_call_tool(context, fail_upstream)

    (record,) = [json.loads(line) for line in next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8").splitlines()]
    assert record["outcome"] == "error"
    assert record["error"] == {"classification": "upstream_read_error", "message": "tool call failed"}
    assert "secret upstream diagnostic" not in json.dumps(record)


async def test_usage_ledger_classifies_missing_required_argument_from_real_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A real in-memory call with a required argument omitted must not be internal.

    FastMCP validates tool arguments before the handler runs and raises its own
    validation exception, which is neither a ValueError nor an upstream read
    failure. This drives that path through the real server middleware rather
    than handing ``_error_record`` a hand-raised exception, because a raw
    ValueError is already discriminated and would prove nothing.
    """
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))

    async with Client(server.mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool("get_dataset", {})

    records = [
        json.loads(line)
        for line in next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8").splitlines()
    ]
    assert len(records) == 1
    assert records[0]["tool"] == "get_dataset"
    assert records[0]["outcome"] == "error"
    classification = records[0]["error"]["classification"]
    assert classification != "internal_error"
    assert classification == "validation_error"
    assert records[0]["error"]["message"] == "tool call failed"


async def test_usage_ledger_classifies_wrapped_httpx_error_from_real_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A handler-raised httpx error must survive FastMCP's ToolError wrapper.

    FastMCP masks any non-FastMCP exception a handler raises into ``ToolError``,
    keeping the original in ``__cause__``. Classifying the wrapper alone records
    a real upstream outage as an internal fault. This drives the real in-memory
    client through the server's own middleware and usage ledger; calling
    ``_error_record`` with a bare httpx error is not enough, because an
    unwrapped error already classified correctly and would prove nothing.
    """
    monkeypatch.setenv("DATAPULSE_USAGE_DIR", str(tmp_path))
    tool = await server.mcp.get_tool("get_dataset")

    def fail_upstream(dataset_id: str) -> dict:
        raise httpx.ConnectError("secret upstream diagnostic")

    monkeypatch.setattr(tool, "fn", fail_upstream)

    async with Client(server.mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool("get_dataset", {"dataset_id": "fuelprice"})

    records = [
        json.loads(line)
        for line in next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8").splitlines()
    ]
    assert len(records) == 1
    assert records[0]["tool"] == "get_dataset"
    assert records[0]["outcome"] == "error"
    assert records[0]["error"]["classification"] == "upstream_read_error"
    assert records[0]["error"]["classification"] != "internal_error"
    assert records[0]["error"]["message"] == "tool call failed"
    assert "secret upstream diagnostic" not in json.dumps(records[0])


def test_usage_error_record_unwraps_tool_error_cause_chain() -> None:
    """The ToolError wrapper must classify by ``__cause__``, bounded and safely.

    Covers the single hop FastMCP adds, a nested wrapper, an absent cause (the
    internal_error fallback), and a cyclic chain that must terminate.
    """

    def chained(outer: BaseException, cause: BaseException | None) -> BaseException:
        outer.__cause__ = cause
        return outer

    assert server._error_record(
        chained(ToolError("masked"), httpx.ConnectError("upstream"))
    )["classification"] == "upstream_read_error"
    assert server._error_record(
        chained(ToolError("masked"), asyncio.TimeoutError("upstream"))
    )["classification"] == "upstream_read_error"
    assert server._error_record(
        chained(ToolError("masked"), ValueError("caller"))
    )["classification"] == "validation_error"
    assert server._error_record(
        chained(ToolError("masked"), KeyError("internal"))
    )["classification"] == "internal_error"
    assert server._error_record(
        chained(
            ToolError("outer"),
            chained(ToolError("inner"), httpx.ReadTimeout("upstream")),
        )
    )["classification"] == "upstream_read_error"
    assert server._error_record(ToolError("no cause"))["classification"] == "internal_error"

    first = ToolError("first")
    second = ToolError("second")
    first.__cause__ = second
    second.__cause__ = first
    assert server._error_record(first)["classification"] == "internal_error"


@pytest.mark.parametrize(
    ("error", "classification"),
    [
        (ValueError("caller-supplied detail"), "validation_error"),
        (httpx.ConnectError("upstream diagnostic"), "upstream_read_error"),
        (httpx.ReadTimeout("upstream diagnostic"), "upstream_read_error"),
        (ConnectionError("upstream diagnostic"), "upstream_read_error"),
        (TimeoutError("upstream diagnostic"), "upstream_read_error"),
        (FileNotFoundError("upstream diagnostic"), "upstream_read_error"),
        (KeyError("internal diagnostic"), "internal_error"),
        (RuntimeError("internal diagnostic"), "internal_error"),
    ],
)
def test_usage_error_record_uses_closed_vocabulary_with_constant_message(
    error: BaseException, classification: str
) -> None:
    record = server._error_record(error)
    assert record == {"classification": classification, "message": "tool call failed"}
    assert server.USAGE_ERROR_CLASSIFICATIONS == frozenset(
        {"validation_error", "upstream_read_error", "internal_error"}
    )


async def test_search_datasets_exact_title_scores_above_partial() -> None:
    async with Client(server.mcp) as client:
        exact = await client.call_tool(
            "search_datasets", {"query": "Malaysian Fuel Prices"}
        )
        partial = await client.call_tool("search_datasets", {"query": "Fuel Prices"})

    exact_match = next(item for item in exact.data["results"] if item["id"] == "fuelprice")
    partial_match = next(item for item in partial.data["results"] if item["id"] == "fuelprice")
    assert exact_match["score"] > partial_match["score"]
    assert exact.data["results"][0]["id"] == "fuelprice"


async def test_get_dataset_merges_manifest_and_health(live_data: tuple[dict, dict]) -> None:
    manifest, health = live_data
    dataset_id = manifest["datasets"][0]["id"]

    async with Client(server.mcp) as client:
        result = await client.call_tool("get_dataset", {"dataset_id": dataset_id})

    assert result.data["id"] == dataset_id
    assert result.data["name"]
    assert result.data["status"]
    assert result.data["last_verified"] == health["checked_at"]


@pytest.mark.parametrize("indexed", [True, False])
async def test_dataset_reads_use_current_attestation_index(
    monkeypatch: pytest.MonkeyPatch, live_data: tuple[dict, dict], indexed: bool
) -> None:
    original_manifest, health = live_data
    manifest = {**original_manifest, "datasets": [dict(row) for row in original_manifest["datasets"]]}
    entry = next(row for row in manifest["datasets"] if row["id"] == "fuelprice")
    superseded = "attestations/2026-09-07/fuelprice.json"
    entry["attestation_ref"] = superseded
    index = json.loads((REPO_DIR / "attestations/latest/index.json").read_text(encoding="utf-8"))
    expected = index["attestations"]["fuelprice"] if indexed else None
    assert expected != superseded
    if not indexed:
        del index["attestations"]["fuelprice"]

    async def load_index() -> dict:
        return index

    async def load_catalogue() -> tuple[dict, dict]:
        return manifest, health

    async def fail_fetch(path: str) -> bytes:
        raise httpx.HTTPError(path)

    monkeypatch.setattr(server, "_load_attestation_index", load_index)
    monkeypatch.setattr(server, "_load_catalogue", load_catalogue)
    monkeypatch.setattr(server, "_fetch_bytes", fail_fetch)
    async with Client(server.mcp) as client:
        dataset = await client.call_tool("get_dataset", {"dataset_id": "fuelprice"})
        verification = await client.call_tool("verify_dataset", {"dataset_id": "fuelprice"})

    assert dataset.data["attestation_ref"] == expected
    assert verification.data["dataset"]["attestation_ref"] == expected
    assert entry["attestation_ref"] == superseded


async def test_get_dataset_surfaces_namespace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest = json.loads((REPO_DIR / "datapulse.json").read_text(encoding="utf-8"))
    health = json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8"))
    dataset_id = manifest["datasets"][0]["id"]
    expected_namespace = manifest["datasets"][0]["namespace"]
    manifest["datasets"][0].pop("namespace")

    async def fake_load_catalogue() -> tuple[dict, dict]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", fake_load_catalogue)

    async with Client(server.mcp) as client:
        result = await client.call_tool("get_dataset", {"dataset_id": dataset_id})

    assert result.data["namespace"] == expected_namespace


async def test_get_dataset_surfaces_trust_taxonomy_details(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest = {
        "datasets": [
            {"id": "sample", "name": "Sample", "expected_record_count": 100}
        ]
    }
    health = {
        "schema": "datapulse/v0.2/dataset-health",
        "checked_at": "2026-08-03T00:00:00Z",
        "datasets": [
            {
                "dataset_id": "sample",
                "status": "aging",
                "staleness_days": 12,
                "access_dependency": "direct",
                "expected_record_count": 100,
                "content_freshness_date": "2026-07-22",
                "freshness_signal_source": "content_date_parse",
            }
        ],
    }

    async def fake_load_catalogue() -> tuple[dict, dict]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", fake_load_catalogue)

    async with Client(server.mcp) as client:
        result = await client.call_tool("get_dataset", {"dataset_id": "sample"})

    assert result.data["status"] == "aging"
    assert result.data["staleness_days"] == 12
    assert result.data["access_dependency"] == "direct"
    assert result.data["expected_record_count"] == 100
    assert result.data["content_freshness_date"] == "2026-07-22"
    assert result.data["freshness_signal_source"] == "content_date_parse"


async def test_find_stale_matches_live_health(live_data: tuple[dict, dict]) -> None:
    manifest, health = live_data
    checked_at = datetime.fromisoformat(health["checked_at"].replace("Z", "+00:00"))
    snapshot_age = (datetime.now(timezone.utc) - checked_at).total_seconds()
    health_by_id = {item["dataset_id"]: item for item in health["datasets"]}
    expected_ids = {
        item["id"]
        for item in manifest["datasets"]
        if item["id"] not in health_by_id
        or (
            health_by_id[item["id"]].get("status") != "reference"
            and (
                health_by_id[item["id"]].get("status") in {"aging", "stale", "degraded"}
                or snapshot_age > 24 * 3600
            )
        )
    }

    async with Client(server.mcp) as client:
        result = await client.call_tool("find_stale", {"max_age_hours": 24})

    assert result.data["total"] == len(expected_ids)
    assert {item["id"] for item in result.data["results"]} <= expected_ids
    assert all(
        set(item)
        == {
            "id",
            "status",
            "message",
            "age_seconds",
            "staleness_days",
            "access_dependency",
            "expected_record_count",
        }
        for item in result.data["results"]
    )


async def test_find_stale_returns_only_freshness_or_schema_risks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    statuses = [
        "fresh",
        "aging",
        "stale",
        "degraded",
        "browser-dependent",
        "unreachable",
        "unknown",
        "unknown-freshness",
        "reference",
    ]
    manifest = {
        "datasets": [
            {"id": status, "name": status, "expected_record_count": 10}
            for status in statuses
        ]
    }
    health = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "datasets": [
            {
                "dataset_id": status,
                "status": status,
                "message": f"{status} signal",
                "staleness_days": index,
                "access_dependency": "browser" if status == "browser-dependent" else "direct",
                "expected_record_count": 10,
            }
            for index, status in enumerate(statuses)
        ],
    }

    async def fake_load_catalogue() -> tuple[dict, dict]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", fake_load_catalogue)

    async with Client(server.mcp) as client:
        result = await client.call_tool("find_stale", {"max_age_hours": 24})

    assert [item["status"] for item in result.data["results"]] == ["aging", "stale", "degraded"]
    assert all(
        {"staleness_days", "access_dependency", "expected_record_count"} <= set(item)
        for item in result.data["results"]
    )


async def test_find_stale_excludes_reference_when_snapshot_is_old(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest = {"datasets": [{"id": "lookup", "name": "Lookup"}]}
    health = {
        "checked_at": "2020-01-01T00:00:00+00:00",
        "datasets": [
            {
                "dataset_id": "lookup",
                "status": "reference",
                "message": "Reference data verified",
            }
        ],
    }

    async def fake_load_catalogue() -> tuple[dict, dict]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", fake_load_catalogue)

    async with Client(server.mcp) as client:
        result = await client.call_tool("find_stale", {"max_age_hours": 24})

    assert result.data["results"] == []


async def test_find_anomalies_matches_live_health(
    live_data: tuple[dict, dict], live_trends: dict
) -> None:
    manifest, health = live_data
    manifest_ids = {item["id"] for item in manifest["datasets"]}
    trends_by_id = {item["dataset_id"]: item for item in live_trends["datasets"]}
    expected_count = sum(
        item["dataset_id"] in manifest_ids and item.get("anomaly_detected") is True
        for item in health["datasets"]
    )

    async with Client(server.mcp) as client:
        result = await client.call_tool("find_anomalies", {"limit": 50})

    assert len(result.data) == min(expected_count, 50)
    assert all(
        set(item)
        == {
            "id",
            "title",
            "status",
            "staleness_days",
            "mode",
            "latest_days",
            "threshold_days",
            "severity_ratio",
            "anomaly_detection",
            "publish_on_time_pct",
            "reliability_grade",
            "reliability_sample_days",
        }
        for item in result.data
    )
    assert all(item["id"] in manifest_ids for item in result.data)
    assert all(
        item["anomaly_detection"]
        == next(
            record["anomaly_detection"]
            for record in health["datasets"]
            if record["dataset_id"] == item["id"]
        )
        for item in result.data
    )
    assert [item["severity_ratio"] for item in result.data] == sorted(
        (item["severity_ratio"] for item in result.data), reverse=True
    )
    assert all(
        item["reliability_grade"] == trends_by_id[item["id"]]["reliability_grade"]
        and item["publish_on_time_pct"] == trends_by_id[item["id"]]["publish_on_time_pct"]
        and item["reliability_sample_days"] == trends_by_id[item["id"]]["reliability_sample_days"]
        for item in result.data
    )


async def test_find_anomalies_filters_limits_and_ranks_by_threshold_ratio(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest = {
        "datasets": [
            {"id": "long-delay", "name": "Long Delay"},
            {"id": "high-ratio", "name": "High Ratio"},
            {"id": "rolling", "name": "Rolling"},
            {"id": "normal", "name": "Normal"},
        ]
    }
    health = {
        "datasets": [
            {
                "dataset_id": "long-delay",
                "status": "stale",
                "staleness_days": 100,
                "anomaly_detected": True,
                "anomaly_detection": {
                    "mode": "cadence_fallback",
                    "latest_days": 100.0,
                    "threshold_days": 50,
                },
            },
            {
                "dataset_id": "high-ratio",
                "status": "stale",
                "staleness_days": 12,
                "anomaly_detected": True,
                "anomaly_detection": {
                    "mode": "cadence_fallback",
                    "latest_days": 12.0,
                    "threshold_days": 2,
                },
            },
            {
                "dataset_id": "rolling",
                "status": "aging",
                "staleness_days": 8,
                "anomaly_detected": True,
                "anomaly_detection": {
                    "mode": "rolling_14d",
                    "latest_days": 8.0,
                    "threshold_days": 4.0,
                },
            },
            {
                "dataset_id": "normal",
                "status": "fresh",
                "staleness_days": 1,
                "anomaly_detected": False,
                "anomaly_detection": {
                    "mode": "cadence_fallback",
                    "latest_days": 1.0,
                    "threshold_days": 2,
                },
            },
        ]
    }

    async def fake_load_catalogue() -> tuple[dict, dict]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", fake_load_catalogue)

    async with Client(server.mcp) as client:
        result = await client.call_tool(
            "find_anomalies", {"limit": 1, "mode": "cadence_fallback"}
        )

    assert [item["id"] for item in result.data] == ["high-ratio"]
    assert result.data[0]["severity_ratio"] == 6.0


async def test_find_anomalies_filters_by_minimum_reliability(monkeypatch: pytest.MonkeyPatch) -> None:
    manifest = {"datasets": [{"id": key, "name": key} for key in ("a", "c", "d", "unknown")]}
    health = {"datasets": [{"dataset_id": key, "status": "stale", "staleness_days": days, "anomaly_detected": True, "anomaly_detection": {"mode": "cadence_fallback", "latest_days": days, "threshold_days": 1.0}} for key, days in (("a", 2.0), ("c", 3.0), ("d", 10.0), ("unknown", 20.0))]}
    trends = {"datasets": [{"dataset_id": "a", "reliability_grade": "A", "publish_on_time_pct": 100.0, "reliability_sample_days": 4}, {"dataset_id": "c", "reliability_grade": "C", "publish_on_time_pct": 75.0, "reliability_sample_days": 4}, {"dataset_id": "d", "reliability_grade": "D", "publish_on_time_pct": 50.0, "reliability_sample_days": 4}, {"dataset_id": "unknown", "reliability_grade": "insufficient_data", "publish_on_time_pct": None, "reliability_sample_days": 0}]}
    async def fake_load_catalogue() -> tuple[dict, dict]: return manifest, health
    async def fake_load_trends() -> dict: return trends
    monkeypatch.setattr(server, "_load_catalogue", fake_load_catalogue)
    monkeypatch.setattr(server, "_load_trends", fake_load_trends)
    async with Client(server.mcp) as client:
        result = await client.call_tool("find_anomalies", {"limit": 50, "min_reliability": "c"})
    assert [item["id"] for item in result.data] == ["c", "a"]
    assert [item["reliability_grade"] for item in result.data] == ["C", "A"]
    with pytest.raises(ValueError, match="Unknown minimum reliability grade"):
        await server.find_anomalies(min_reliability="unknown")


async def test_find_unreliable_filters_limits_and_ranks(monkeypatch: pytest.MonkeyPatch) -> None:
    manifest = {"datasets": [{"id": grade.casefold(), "name": f"Grade {grade}"} for grade in ("A", "B", "C", "D", "F")]}
    trends = {"datasets": [{"dataset_id": grade.casefold(), "reliability_grade": grade, "publish_on_time_pct": pct, "reliability_sample_days": 4, "latest_status": "stale", "trend": "deteriorating", "reason": "fixture"} for grade, pct in (("A", 100.0), ("B", 90.0), ("C", 75.0), ("D", 50.0), ("F", 25.0))]}
    async def fake_load_manifest() -> dict: return manifest
    async def fake_load_trends() -> dict: return trends
    monkeypatch.setattr(server, "_load_manifest", fake_load_manifest)
    monkeypatch.setattr(server, "_load_trends", fake_load_trends)
    async with Client(server.mcp) as client:
        default = await client.call_tool("find_unreliable", {"limit": 50})
        grade_d = await client.call_tool("find_unreliable", {"limit": 2, "at_or_below_grade": "d"})
    assert [item["id"] for item in default.data] == ["f", "d", "c"]
    assert [item["id"] for item in grade_d.data] == ["f", "d"]
    assert set(default.data[0]) == {"id", "title", "reliability_grade", "publish_on_time_pct", "reliability_sample_days", "latest_status", "trend", "reason"}


async def test_find_unreliable_matches_live_artifact(live_trends: dict) -> None:
    expected = sum(row["reliability_grade"] in {"C", "D", "F"} for row in live_trends["datasets"])
    async with Client(server.mcp) as client:
        result = await client.call_tool("find_unreliable", {"limit": 200})
    assert len(result.data) == min(expected, 200)
    assert all(row["reliability_grade"] in {"C", "D", "F"} and row["reliability_sample_days"] > 0 for row in result.data)


def _trend_fixture() -> tuple[dict, dict]:
    manifest = {
        "datasets": [
            {"id": "fast", "name": "Fast"},
            {"id": "anomalous", "name": "Anomalous"},
            {"id": "recovered", "name": "Recovered"},
        ]
    }
    base = {
        "latest_status": "aging",
        "cadence_days": 1,
        "latest_staleness_days": 4,
        "trend_sample_days": 4,
        "history_span_days": 3.0,
        "publish_on_time_pct": 50.0,
        "reliability_grade": "D",
        "reliability_sample_days": 4,
        "anomaly_sample_days": 4,
        "reason": "fixture",
    }
    trends = {
        "schema": "datapulse/v1/dataset-trends",
        "datasets": [
            {**base, "dataset_id": "fast", "trend": "deteriorating", "slope_days_per_week": 7.0, "anomaly_rate_pct": 25.0},
            {**base, "dataset_id": "anomalous", "trend": "deteriorating", "slope_days_per_week": 3.5, "anomaly_rate_pct": 75.0},
            {**base, "dataset_id": "recovered", "trend": "recovering", "slope_days_per_week": -14.0, "anomaly_rate_pct": 0.0},
        ],
    }
    return manifest, trends


async def test_find_deteriorating_filters_limits_and_ranks(monkeypatch: pytest.MonkeyPatch) -> None:
    manifest, trends = _trend_fixture()

    async def fake_load_manifest() -> dict:
        return manifest

    async def fake_load_trends() -> dict:
        return trends

    monkeypatch.setattr(server, "_load_manifest", fake_load_manifest)
    monkeypatch.setattr(server, "_load_trends", fake_load_trends)
    async with Client(server.mcp) as client:
        ranked = await client.call_tool("find_deteriorating", {"limit": 2})
        filtered = await client.call_tool(
            "find_deteriorating", {"limit": 2, "min_anomaly_rate": 50.0}
        )

    assert [row["id"] for row in ranked.data] == ["fast", "anomalous"]
    assert [row["id"] for row in filtered.data] == ["anomalous"]
    assert set(ranked.data[0]) == {
        "id", "title", "trend", "latest_status", "cadence_days",
        "latest_staleness_days", "slope_days_per_week", "trend_sample_days",
        "history_span_days", "publish_on_time_pct", "reliability_grade",
        "reliability_sample_days", "anomaly_rate_pct", "anomaly_sample_days", "reason",
    }


async def test_find_recovering_returns_most_negative_slope_first(monkeypatch: pytest.MonkeyPatch) -> None:
    manifest, trends = _trend_fixture()
    manifest["datasets"].append({"id": "recovering-slow", "name": "Recovering Slow"})
    trends["datasets"].append(
        {**trends["datasets"][-1], "dataset_id": "recovering-slow", "slope_days_per_week": -3.5}
    )

    async def fake_load_manifest() -> dict:
        return manifest

    async def fake_load_trends() -> dict:
        return trends

    monkeypatch.setattr(server, "_load_manifest", fake_load_manifest)
    monkeypatch.setattr(server, "_load_trends", fake_load_trends)
    async with Client(server.mcp) as client:
        result = await client.call_tool("find_recovering", {"limit": 50})

    assert [row["id"] for row in result.data] == ["recovered", "recovering-slow"]


async def test_trend_tools_match_live_artifact(live_trends: dict) -> None:
    expected_deteriorating = sum(
        row["trend"] == "deteriorating" for row in live_trends["datasets"]
    )
    expected_recovering = sum(
        row["trend"] == "recovering" for row in live_trends["datasets"]
    )
    async with Client(server.mcp) as client:
        deteriorating = await client.call_tool("find_deteriorating", {"limit": 200})
        recovering = await client.call_tool("find_recovering", {"limit": 200})
    assert len(deteriorating.data) == min(expected_deteriorating, 200)
    assert len(recovering.data) == min(expected_recovering, 200)


async def test_trends_resource_returns_complete_published_artifact(live_trends: dict) -> None:
    async with Client(server.mcp) as client:
        result = await client.read_resource("datapulse://trends")
    assert json.loads(result[0].text) == live_trends


async def test_load_trends_rejects_unsupported_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_fetch_json(path: str) -> dict:
        assert path == "health/trends.json"
        return {"schema": "wrong", "datasets": []}

    monkeypatch.setattr(server, "_fetch_json", fake_fetch_json)
    with pytest.raises(ValueError, match="unsupported schema"):
        await LOAD_TRENDS()


async def test_get_provenance_returns_citation_fields(live_data: tuple[dict, dict]) -> None:
    manifest, health = live_data
    dataset_ids = [item["id"] for item in manifest["datasets"][:2]]

    async with Client(server.mcp) as client:
        result = await client.call_tool("get_provenance", {"dataset_ids": dataset_ids})

    assert [item["id"] for item in result.data] == dataset_ids
    assert all("evidence" in item for item in result.data)
    assert all(item["last_verified"] == next(row["last_checked"] for row in health["datasets"] if row["dataset_id"] == item["id"]) for item in result.data)
    assert all(item["licence_url"].startswith("https://") for item in result.data)
    assert all(re.fullmatch(r"sha256:[0-9a-f]{64}", item["receipt_digest"]) for item in result.data)


async def test_get_provenance_accepts_singular_dataset_id_alias(live_data: tuple[dict, dict]) -> None:
    manifest, _ = live_data
    dataset_id = manifest["datasets"][0]["id"]

    async with Client(server.mcp) as client:
        singular = await client.call_tool("get_provenance", {"dataset_id": dataset_id})
        plural = await client.call_tool("get_provenance", {"dataset_ids": [dataset_id]})

        with pytest.raises(ToolError, match="dataset_ids"):
            await client.call_tool("get_provenance", {"dataset_id": 123})
        with pytest.raises(ToolError, match="Unknown dataset id"):
            await client.call_tool("get_provenance", {"dataset_id": "no-such-dataset"})

    assert [item["id"] for item in singular.data] == [dataset_id]
    assert singular.data == plural.data


async def test_get_evidence_projects_complete_published_receipt(monkeypatch: pytest.MonkeyPatch) -> None:
    row = {field: f"value-{field}" for field in server.EVIDENCE_FIELDS}
    row.update({
        "content_length": 123,
        "first_record_timestamp": "value-first_record_timestamp",
        "record_count_within_tolerance": True,
        "last_modified": "value-last_modified",
        "freshness_signal": "value-freshness_signal",
    })
    manifest = {"datasets": [{"id": "sample", "licence": server.CC_BY_4}]}
    health = {"schema": "datapulse/v0.4/dataset-health", "checked_at": "snapshot", "datasets": [{**row, "dataset_id": "sample"}]}
    async def load() -> tuple[dict, dict]: return manifest, health
    monkeypatch.setattr(server, "_load_catalogue", load)
    result = await server.get_evidence("sample")
    expected_digest = "sha256:" + hashlib.sha256(
        server.receipt_statement_bytes(
            server.canonical_evidence_row(health["datasets"][0], manifest["datasets"][0])
        )
    ).hexdigest()
    assert result["evidence"] == {field: row[field] for field in server.EVIDENCE_FIELDS}
    assert result["receipt_digest"] == expected_digest
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", result["receipt_digest"])
    assert result["evidence_url"] == "https://www.data-pulse.my/data/sample.receipt.evidence.json"
    assert result["receipt_bundle_url"] == "https://www.data-pulse.my/data/sample.receipt.sigstore.json"


async def test_get_evidence_call_tool_returns_published_receipt(monkeypatch: pytest.MonkeyPatch) -> None:
    row = {field: f"value-{field}" for field in server.EVIDENCE_FIELDS}
    row.update({
        "content_length": 123,
        "first_record_timestamp": "value-first_record_timestamp",
        "record_count_within_tolerance": True,
        "last_modified": "value-last_modified",
        "freshness_signal": "value-freshness_signal",
    })
    manifest = {"datasets": [{"id": "sample", "licence": server.CC_BY_4}]}
    health = {"schema": "datapulse/v0.4/dataset-health", "checked_at": "snapshot", "datasets": [{**row, "dataset_id": "sample"}]}

    async def load() -> tuple[dict, dict]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", load)

    async with Client(server.mcp) as client:
        result = await client.call_tool("get_evidence", {"dataset_id": "sample"})

    assert result.data["dataset_id"] == "sample"
    assert result.data["evidence_available"] is True
    assert result.data["evidence"] == {field: row[field] for field in server.EVIDENCE_FIELDS}
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", result.data["receipt_digest"])
    assert result.data["evidence_url"] == "https://www.data-pulse.my/data/sample.receipt.evidence.json"
    assert result.data["receipt_bundle_url"] == "https://www.data-pulse.my/data/sample.receipt.sigstore.json"


async def test_get_evidence_keeps_missing_receipts_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    async def load() -> tuple[dict, dict]: return {"datasets": [{"id": "sample"}]}, {"datasets": []}
    monkeypatch.setattr(server, "_load_catalogue", load)
    result = await server.get_evidence("sample")
    assert result["evidence_available"] is False
    assert "receipt_digest" not in result
    assert set(result["evidence"]) == set(server.EVIDENCE_FIELDS)
    assert all(value is None for value in result["evidence"].values())


async def test_get_provenance_includes_compact_receipts_and_row_probe_time(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://api.data.gov.my/data-catalogue?id=sample"
    manifest = {"datasets": [{"id": "sample", "steward": "Agency", "source": "Publisher", "licence": server.CC_BY_4, "url": url}]}
    row = {"dataset_id": "sample", "last_checked": "row-time", "access_method": "direct", "http_status": 200, "request_url": url, "access_dependency": "direct", "freshness_signal_source": "content_date_parse", "freshness_signal": "content_date", "content_freshness_date": "2026-08-14", "record_count": 10, "record_count_within_tolerance": True, "first_row_hash": "shape-v1:abc", "anomaly_detected": False, "status": "fresh", "message": "published", "content_length": 123, "first_record_timestamp": "2026-08-14T00:00:00Z", "last_modified": "2026-08-14T00:00:00Z"}
    health = {"schema": "schema", "checked_at": "snapshot", "datasets": [row]}
    async def load() -> tuple[dict, dict]: return manifest, health
    monkeypatch.setattr(server, "_load_catalogue", load)
    result = await server.get_provenance(["sample"])
    expected_digest = "sha256:" + hashlib.sha256(
        server.receipt_statement_bytes(
            server.canonical_evidence_row(row, manifest["datasets"][0])
        )
    ).hexdigest()
    assert result[0]["last_verified"] == "row-time"
    assert result[0]["receipt_digest"] == expected_digest
    assert result[0]["evidence"] == {**{field: row.get(field) for field in server.COMPACT_EVIDENCE_FIELDS}, "available": True, "snapshot_checked_at": "snapshot"}


async def test_get_provenance_keeps_missing_receipts_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    manifest = {"datasets": [{"id": "sample", "licence": server.CC_BY_4}]}
    async def load() -> tuple[dict, dict]: return manifest, {"schema": "schema", "checked_at": "snapshot", "datasets": []}
    monkeypatch.setattr(server, "_load_catalogue", load)
    result = await server.get_provenance(["sample"])
    assert result[0]["evidence"]["available"] is False
    assert "receipt_digest" not in result[0]


async def test_receipt_digest_matches_verify_and_citation_surfaces(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://api.data.gov.my/data-catalogue?id=sample"
    manifest_entry = {"id": "sample", "licence": server.CC_BY_4, "source": "Publisher", "url": url}
    manifest = {"datasets": [manifest_entry]}
    row = {
        "dataset_id": "sample",
        "last_checked": "row-time",
        "status": "fresh",
        "message": "published",
        "request_url": url,
        "access_method": "direct",
        "http_status": 200,
        "content_length": 123,
        "last_modified": "2026-08-14T00:00:00Z",
        "content_freshness_date": "2026-08-14",
        "first_record_timestamp": "2026-08-14T00:00:00Z",
        "record_count": 10,
        "record_count_within_tolerance": True,
        "freshness_signal": "content_date",
        "freshness_signal_source": "content_date_parse",
    }
    health = {"schema": "schema", "checked_at": "snapshot", "methodology_version": "v1", "datasets": [row]}

    async def load() -> tuple[dict, dict]:
        return manifest, health

    async def fail_fetch(path: str) -> bytes:
        raise httpx.HTTPError(path)

    monkeypatch.setattr(server, "_load_catalogue", load)
    monkeypatch.setattr(server, "_fetch_bytes", fail_fetch)
    evidence = await server.get_evidence("sample")
    provenance = await server.get_provenance(["sample"])
    verification = await server.verify_dataset("sample")
    citation = json.loads(await server.citation_resource("sample"))

    digests = {
        evidence["receipt_digest"],
        provenance[0]["receipt_digest"],
        verification["receipt_digest"],
        citation["receipt_digest"],
    }
    assert len(digests) == 1


def install_fake_live_http(monkeypatch: pytest.MonkeyPatch, responses: list[httpx.Response | Exception]) -> list[httpx.Request]:
    requests: list[httpx.Request] = []
    class FakeAsyncClient:
        def __init__(self, *args, **kwargs) -> None: assert kwargs["timeout"] == server.UPSTREAM_TIMEOUT
        async def __aenter__(self): return self
        async def __aexit__(self, *exc): return None
        def build_request(self, method: str, url: str) -> httpx.Request:
            request = httpx.Request(method, url); requests.append(request); return request
        async def send(self, request: httpx.Request, *, stream: bool) -> httpx.Response:
            assert stream is True
            outcome = responses.pop(0)
            if isinstance(outcome, Exception): raise outcome
            outcome.request = request
            return outcome
    monkeypatch.setattr(server.httpx, "AsyncClient", FakeAsyncClient)
    return requests


def _verification_fixture(url: str) -> tuple[dict, dict]:
    return ({"datasets": [{"id": "sample", "url": url, "source": "data.gov.my"}]}, {"checked_at": "2026-08-15T00:00:00Z", "datasets": [{"dataset_id": "sample", "status": "fresh", "last_checked": "now", "request_url": url, "access_dependency": "direct", "http_status": 200, "last_modified": "2026-08-14T01:02:03Z", "content_length": 123}]})


async def test_verify_evidence_matches_transport_and_marks_content_unverified(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://api.data.gov.my/data-catalogue?id=sample"
    manifest, health = _verification_fixture(url)
    async def load() -> tuple[dict, dict]: return manifest, health
    monkeypatch.setattr(server, "_load_catalogue", load)
    requests = install_fake_live_http(monkeypatch, [httpx.Response(200, headers={"Last-Modified": "Fri, 14 Aug 2026 01:02:03 GMT", "Content-Length": "123"})])
    result = await server.verify_evidence("sample")
    assert [request.url for request in requests] == [httpx.URL(url)]
    assert result["verdict"] == "match" and result["last_modified_match"] is True
    assert result["content_date_match"] is None and result["record_count_match"] is None and result["first_row_hash_match"] is None


async def test_verify_evidence_call_tool_passes_matching_transport(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://api.data.gov.my/data-catalogue?id=sample"
    manifest, health = _verification_fixture(url)

    async def load() -> tuple[dict, dict]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", load)
    install_fake_live_http(monkeypatch, [httpx.Response(200, headers={"Last-Modified": "Fri, 14 Aug 2026 01:02:03 GMT", "Content-Length": "123"})])

    async with Client(server.mcp) as client:
        result = await client.call_tool("verify_evidence", {"dataset_id": "sample"})

    assert result.data["verdict"] == "match"
    assert result.data["request_url_match"] is True
    assert result.data["content_date_match"] is None


async def test_verify_evidence_call_tool_reports_transport_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://api.data.gov.my/data-catalogue?id=sample"
    manifest, health = _verification_fixture(url)

    async def load() -> tuple[dict, dict]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", load)
    install_fake_live_http(monkeypatch, [httpx.Response(200, headers={"Last-Modified": "Sat, 15 Aug 2026 01:02:03 GMT", "Content-Length": "456"})])

    async with Client(server.mcp) as client:
        result = await client.call_tool("verify_evidence", {"dataset_id": "sample"})

    assert result.data["verdict"] == "mismatch"
    assert result.data["last_modified_match"] is False
    assert result.data["content_length_match"] is False


async def test_verify_evidence_reports_transport_mismatch(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://api.data.gov.my/data-catalogue?id=sample"; manifest, health = _verification_fixture(url)
    async def load() -> tuple[dict, dict]: return manifest, health
    monkeypatch.setattr(server, "_load_catalogue", load)
    install_fake_live_http(monkeypatch, [httpx.Response(200, headers={"Last-Modified": "Sat, 15 Aug 2026 01:02:03 GMT", "Content-Length": "456"})])
    result = await server.verify_evidence("sample")
    assert result["verdict"] == "mismatch"


async def test_verify_evidence_reports_timeout_as_unverified_within_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://api.data.gov.my/data-catalogue?id=sample"; manifest, health = _verification_fixture(url)
    async def load() -> tuple[dict, dict]: return manifest, health
    monkeypatch.setattr(server, "_load_catalogue", load)
    install_fake_live_http(monkeypatch, [httpx.ReadTimeout("timed out", request=httpx.Request("GET", url))])
    result = await server.verify_evidence("sample")
    assert result["verdict"] == "not_verifiable"
    assert result["live_http_status"] is None
    assert result["unverified_within_budget"] is True
    assert result["budget_seconds"] == server.UPSTREAM_READ_TIMEOUT_SECONDS
    assert any("unverified within budget" in detail for detail in result["details"])


async def test_verify_evidence_refuses_browser_without_httpx(monkeypatch: pytest.MonkeyPatch) -> None:
    async def load() -> tuple[dict, dict]: return {"datasets": [{"id": "browser", "url": "https://www.eperolehan.gov.my/a", "source": "ePerolehan"}]}, {"checked_at": "2026-08-15T00:00:00Z", "datasets": [{"dataset_id": "browser", "status": "browser-dependent", "access_dependency": "browser", "access_method": "Camofox"}]}
    class ForbiddenClient:
        def __init__(self, *args, **kwargs): raise AssertionError("unexpected HTTP")
    monkeypatch.setattr(server, "_load_catalogue", load); monkeypatch.setattr(server.httpx, "AsyncClient", ForbiddenClient)
    result = await server.verify_evidence("browser")
    assert result["code"] == "browser_dependent" and result["outcome"] == "refusal"


async def test_verify_evidence_refuses_unapproved_redirect(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://api.data.gov.my/data-catalogue?id=sample"; manifest, health = _verification_fixture(url)
    async def load() -> tuple[dict, dict]: return manifest, health
    monkeypatch.setattr(server, "_load_catalogue", load)
    install_fake_live_http(monkeypatch, [httpx.Response(302, headers={"Location": "https://example.com/private"})])
    result = await server.verify_evidence("sample")
    assert result["verdict"] == "not_verifiable" and "example.com" in result["details"][0]


async def test_verify_evidence_uses_cache_without_force_bypass(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://api.data.gov.my/data-catalogue?id=sample"; manifest, health = _verification_fixture(url)
    async def load() -> tuple[dict, dict]: return manifest, health
    monkeypatch.setattr(server, "_load_catalogue", load)
    requests = install_fake_live_http(monkeypatch, [httpx.Response(200)])
    first = await server.verify_evidence("sample"); second = await server.verify_evidence("sample")
    assert len(requests) == 1 and first["cached"] is False and second["cached"] is True


async def test_verify_evidence_expired_cache_is_not_presented_as_live(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    url = "https://api.data.gov.my/data-catalogue?id=sample"
    manifest, health = _verification_fixture(url)
    calls = 0

    async def load() -> tuple[dict, dict]:
        return manifest, health

    async def fetch(value: str) -> dict:
        nonlocal calls
        calls += 1
        return {"request_url": value, "final_url": value, "http_status": 200, "last_modified": None, "content_length": None}

    key = ("sample", url, "now")
    server._VERIFY_CACHE[key] = (server.monotonic() - server.VERIFY_CACHE_SECONDS, {"cached": False})
    monkeypatch.setattr(server, "_load_catalogue", load)
    monkeypatch.setattr(server, "_fetch_live_receipts", fetch)

    result = await server.verify_evidence("sample")

    assert calls == 1
    assert result["cached"] is False


async def test_verify_evidence_does_not_serialize_unrelated_live_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    urls = {
        "one": "https://api.data.gov.my/data-catalogue?id=one",
        "two": "https://api.data.gov.my/data-catalogue?id=two",
    }
    manifest = {"datasets": [{"id": dataset_id, "url": url, "source": "data.gov.my"} for dataset_id, url in urls.items()]}
    health = {"checked_at": "2026-08-15T00:00:00Z", "datasets": [{"dataset_id": dataset_id, "status": "fresh", "last_checked": dataset_id, "request_url": url, "access_dependency": "direct", "http_status": 200} for dataset_id, url in urls.items()]}

    async def load() -> tuple[dict, dict]:
        return manifest, health

    both_started = asyncio.Event()
    started: set[str] = set()

    async def fetch(url: str) -> dict:
        started.add(url)
        if len(started) == 2:
            both_started.set()
        await asyncio.wait_for(both_started.wait(), timeout=0.1)
        return {"request_url": url, "final_url": url, "http_status": 200, "last_modified": None, "content_length": None}

    monkeypatch.setattr(server, "_load_catalogue", load)
    monkeypatch.setattr(server, "_fetch_live_receipts", fetch)

    first, second = await asyncio.gather(
        server.verify_evidence("one"), server.verify_evidence("two")
    )

    assert started == set(urls.values())
    assert first["verdict"] == second["verdict"] == "match"


async def test_verify_evidence_coalesces_identical_concurrent_live_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    url = "https://api.data.gov.my/data-catalogue?id=sample"
    manifest, health = _verification_fixture(url)

    async def load() -> tuple[dict, dict]:
        return manifest, health

    started = asyncio.Event()
    release = asyncio.Event()
    calls = 0

    async def fetch(value: str) -> dict:
        nonlocal calls
        calls += 1
        started.set()
        await release.wait()
        return {"request_url": value, "final_url": value, "http_status": 200, "last_modified": None, "content_length": None}

    monkeypatch.setattr(server, "_load_catalogue", load)
    monkeypatch.setattr(server, "_fetch_live_receipts", fetch)
    first = asyncio.create_task(server.verify_evidence("sample"))
    await started.wait()
    second = asyncio.create_task(server.verify_evidence("sample"))
    await asyncio.sleep(0)
    release.set()

    initial, coalesced = await asyncio.gather(first, second)

    assert calls == 1
    assert initial["cached"] is False
    assert coalesced["cached"] is True


async def test_find_by_licence_returns_summary(live_data: tuple[dict, dict]) -> None:
    manifest, _ = live_data
    expected_count = sum(
        item["licence"] == "Creative Commons Attribution 4.0"
        for item in manifest["datasets"]
    )

    async with Client(server.mcp) as client:
        result = await client.call_tool("find_by_licence", {"licence": "CC BY 4.0"})

    assert result.data["licence"] == "Creative Commons Attribution 4.0"
    assert result.data["count"] == expected_count
    assert len(result.data["datasets"]) == expected_count
    assert all(
        set(item) == {"id", "title", "source", "status"}
        for item in result.data["datasets"]
    )


async def test_index_resource_returns_all_live_datasets(live_data: tuple[dict, dict]) -> None:
    manifest, _ = live_data

    async with Client(server.mcp) as client:
        result = await client.read_resource("datapulse://index")

    payload = json.loads(result[0].text)
    assert len(payload) == len(manifest["datasets"])
    assert all(
        set(item) == {"id", "status", "title", "source", "licence", "namespace"}
        for item in payload
    )


async def test_licences_resource_returns_live_counts(live_data: tuple[dict, dict]) -> None:
    manifest, _ = live_data
    expected = {
        licence: sum(item["licence"] == licence for item in manifest["datasets"])
        for licence in {item["licence"] for item in manifest["datasets"]}
    }

    async with Client(server.mcp) as client:
        result = await client.read_resource("datapulse://licences")

    assert json.loads(result[0].text) == expected


async def test_anomalies_resource_matches_tool_shape_and_order(
    live_data: tuple[dict, dict],
) -> None:
    manifest, health = live_data
    manifest_ids = {item["id"] for item in manifest["datasets"]}
    expected_count = sum(
        item["dataset_id"] in manifest_ids and item.get("anomaly_detected") is True
        for item in health["datasets"]
    )

    async with Client(server.mcp) as client:
        tool_result = await client.call_tool("find_anomalies", {"limit": 200})
        resource_result = await client.read_resource("datapulse://anomalies")

    payload = json.loads(resource_result[0].text)
    assert len(payload) == expected_count
    assert payload[:200] == tool_result.data
    assert all(item["anomaly_detection"] for item in payload)


async def test_reliability_resource_returns_live_grade_counts(live_trends: dict) -> None:
    async with Client(server.mcp) as client:
        result = await client.read_resource("datapulse://reliability")
    assert json.loads(result[0].text) == live_trends["summary"]["by_reliability_grade"]


async def test_dataset_resource_template_returns_full_manifest_entry(
    live_data: tuple[dict, dict],
) -> None:
    manifest, _ = live_data
    expected = manifest["datasets"][0]

    async with Client(server.mcp) as client:
        result = await client.read_resource(f"datapulse://{expected['id']}")

    assert json.loads(result[0].text) == expected


# Statuses that assert a dated temporal judgement: a row carrying one of these
# is only coherent when it also carries a freshness basis (a parsed content date
# or a Last-Modified header). Shared by the coherence invariant and the
# MET-weather assertion so the two readings cannot drift apart.
DATED_TEMPORAL_STATUSES = frozenset({"fresh", "aging", "stale"})


def test_health_rows_are_freshness_coherent() -> None:
    """Gate: no dataset row may assert a temporal freshness age (fresh/aging/stale)
    without a freshness basis, and no row may label an undated observation as
    'fresh'. Third-party sources change behaviour all the time (Cloudflare walls,
    dropped Last-Modified headers, redirects). Per-source tests must not go red
    when a source legitimately stops yielding a date. This cross-cutting invariant
    is the durable guard: it only fails if a row is INTERNALLY incoherent, never
    because an upstream stopped cooperating.
      - fresh/aging/stale => needs content_freshness_date OR last_modified.
      - no basis at all (no-header/none signal, no date, no last-modified) => the
        status must be an HONEST 'could not derive a freshness date' disposition
        (unknown-freshness, reference, discontinued, browser-dependent, ...), never
        fresh/aging/stale (which assert a dated temporal judgement)."""
    health = json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8"))
    problems = []
    for row in health["datasets"]:
        status = row.get("status")
        signal = row.get("freshness_signal") or row.get("freshness_signal_source")
        has_date = bool(row.get("content_freshness_date"))
        has_lm = bool(row.get("last_modified"))
        basis = has_date or has_lm
        if status in DATED_TEMPORAL_STATUSES and not basis:
            problems.append(
                f"{row['dataset_id']}: {status} without content date or Last-Modified "
                f"(signal={signal!r})"
            )
        if (
            not basis
            and signal in {"no-header", "none", None, ""}
            and status in DATED_TEMPORAL_STATUSES
        ):
            problems.append(
                f"{row['dataset_id']}: no freshness basis but labelled {status}"
            )
    assert not problems, "incoherent health rows:\n" + "\n".join(problems)


def test_met_weather_uses_content_freshness() -> None:
    """MET weather must be observed honestly: when the JSON forecast is
    reachable it supplies a parsed content date (content_date_parse with a
    fresh, aging, or stale status, the last when the parsed date has aged past
    its cadence); when the api.data.gov.my weather endpoint serves its
    Cloudflare challenge instead (no JSON body) it is honestly marked
    unknown-freshness with no content date. Either coherent state is valid - we
    must not fake a date the source withheld."""
    health = json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8"))
    weather = next(
        item for item in health["datasets"] if item["dataset_id"] == "met_weather"
    )

    assert weather["last_modified"] is None
    signal = weather["freshness_signal_source"]
    has_content_date = bool(weather["content_freshness_date"])
    ok_fresh = (signal == "content_date_parse" and has_content_date
                and weather["status"] in DATED_TEMPORAL_STATUSES)
    ok_unknown = (signal in {"no-header", "none"} and not has_content_date
                  and weather["status"] in {"unknown-freshness", "fresh", "aging"})
    assert ok_fresh or ok_unknown, (
        f"MET weather freshness signal is incoherent: signal={signal!r} "
        f"content_date={weather['content_freshness_date']!r} status={weather['status']!r}"
    )


def test_pricecatcher_last_modified_from_header() -> None:
    health = json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8"))
    pricecatcher = next(
        item for item in health["datasets"] if item["dataset_id"] == "pricecatcher"
    )

    assert pricecatcher["last_modified"]
    assert pricecatcher["freshness_signal_source"] == "last_modified_header"


def test_fuelprice_content_freshness_date() -> None:
    health = json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8"))
    fuelprice = next(
        item for item in health["datasets"] if item["dataset_id"] == "fuelprice"
    )
    sample = json.loads((REPO_DIR / "samples/fuelprice.json").read_text(encoding="utf-8"))

    observed_date = datetime.fromisoformat(fuelprice["content_freshness_date"])
    captured_sample_date = datetime.fromisoformat(sample["date"])
    assert observed_date >= captured_sample_date
    assert fuelprice["freshness_signal_source"] == "content_date_parse"


def test_browser_content_freshness_extraction() -> None:
    health = json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8"))
    browser_dataset_ids = {
        "doe_apims",
        "doe_rqims",
        "doe_mqims",
        "kkm_idengue",
        "eperolehan-diklankan",
    }
    browser_datasets = [
        item for item in health["datasets"] if item["dataset_id"] in browser_dataset_ids
    ]

    assert any(item["content_freshness_date"] for item in browser_datasets)


def _assert_headerless_direct_datasets_distinguish_reference_data(
    manifest: dict, health: dict
) -> None:
    reference_ids = {
        item["id"] for item in manifest["datasets"] if item.get("data_type") == "reference"
    }
    headerless_without_content_date = [
        item
        for item in health["datasets"]
        if item.get("http_status") == 200
        and item.get("access_dependency") == "direct"
        and item.get("last_modified") is None
        and item.get("content_freshness_date") is None
    ]

    assert headerless_without_content_date
    assert all(
        item["freshness_signal_source"] == "none"
        and item["status"]
        in {
            "degraded",
            "reference" if item["dataset_id"] in reference_ids else "unknown-freshness",
        }
        for item in headerless_without_content_date
    )


def test_headerless_direct_datasets_distinguish_reference_data() -> None:
    manifest = json.loads((REPO_DIR / "datapulse.json").read_text(encoding="utf-8"))
    health = json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8"))
    _assert_headerless_direct_datasets_distinguish_reference_data(manifest, health)


@pytest.fixture
def headerless_direct_snapshot() -> tuple[dict, dict]:
    dataset_id = "synthetic-headerless"
    manifest = {"datasets": [{"id": dataset_id, "data_type": "dataset"}]}
    health = {
        "datasets": [
            {
                "dataset_id": dataset_id,
                "http_status": 200,
                "access_dependency": "direct",
                "last_modified": None,
                "content_freshness_date": None,
                "freshness_signal_source": "none",
                "status": "unknown-freshness",
            }
        ]
    }
    return manifest, health


@pytest.mark.parametrize(
    ("status", "is_reference"),
    [
        ("reference", True),
        ("unknown-freshness", False),
        ("degraded", False),
    ],
)
def test_headerless_direct_statuses(
    headerless_direct_snapshot: tuple[dict, dict], status: str, is_reference: bool
) -> None:
    manifest, health = headerless_direct_snapshot
    if is_reference:
        manifest["datasets"][0]["data_type"] = "reference"
    health["datasets"][0]["status"] = status
    _assert_headerless_direct_datasets_distinguish_reference_data(manifest, health)


@pytest.mark.parametrize(
    "status",
    ["fresh", "aging", "stale", "discontinued", "browser_dependent", "unreachable", "unknown"],
)
def test_headerless_direct_claimed_status_is_rejected(
    headerless_direct_snapshot: tuple[dict, dict], status: str
) -> None:
    manifest, health = headerless_direct_snapshot
    health["datasets"][0]["status"] = status
    with pytest.raises(AssertionError):
        _assert_headerless_direct_datasets_distinguish_reference_data(manifest, health)


def test_headerless_direct_degraded_requires_no_freshness_signal(
    headerless_direct_snapshot: tuple[dict, dict],
) -> None:
    manifest, health = headerless_direct_snapshot
    health["datasets"][0]["status"] = "degraded"
    health["datasets"][0]["freshness_signal_source"] = "content_date_parse"
    with pytest.raises(AssertionError):
        _assert_headerless_direct_datasets_distinguish_reference_data(manifest, health)


def test_gtfs_static_ktmb_in_manifest() -> None:
    manifest = json.loads((REPO_DIR / "datapulse.json").read_text(encoding="utf-8"))
    entry = next(item for item in manifest["datasets"] if item["id"] == "gtfs_static_ktmb")

    assert entry["source"] == "data.gov.my (GTFS API)"
    assert entry["steward"] == "Keretapi Tanah Melayu Berhad (KTMB)"
    assert entry["url"] == "https://api.data.gov.my/gtfs-static/ktmb"
    assert entry["licence"] == "Creative Commons Attribution 4.0"
    assert entry["namespace"] == "transport"


def test_gtfs_realtime_in_manifest() -> None:
    manifest = json.loads((REPO_DIR / "datapulse.json").read_text(encoding="utf-8"))
    entry = next(item for item in manifest["datasets"] if item["id"] == "gtfs_realtime_ktmb")

    assert entry["url"] == "https://api.data.gov.my/gtfs-realtime/vehicle-position/ktmb"
    assert entry["refresh_frequency"] == "30 seconds"
    assert entry["namespace"] == "transport"


async def test_search_datasets_transport_namespace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest = json.loads((REPO_DIR / "datapulse.json").read_text(encoding="utf-8"))
    health = json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8"))

    async def fake_load_catalogue() -> tuple[dict, dict]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", fake_load_catalogue)
    async with Client(server.mcp) as client:
        result = await client.call_tool("search_datasets", {"query": "ktmb"})

    assert result.data["results"][0]["id"] == "gtfs_static_ktmb"


async def test_get_dataset_gtfs_has_calendar_signal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest = json.loads((REPO_DIR / "datapulse.json").read_text(encoding="utf-8"))
    health = json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8"))

    async def fake_load_catalogue() -> tuple[dict, dict]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", fake_load_catalogue)
    async with Client(server.mcp) as client:
        result = await client.call_tool(
            "get_dataset", {"dataset_id": "gtfs_static_ktmb"}
        )

    # GTFS freshness may be signalled by a parsed content date or by the
    # provider's Last-Modified header as the live catalogue changes.
    assert result.data["content_freshness_date"] or result.data["last_modified"]
    assert result.data["freshness_signal_source"] in {
        "content_date_parse",
        "last_modified_header",
    }


async def test_gtfs_namespace_present_in_index_resource(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest = json.loads((REPO_DIR / "datapulse.json").read_text(encoding="utf-8"))
    health = json.loads((REPO_DIR / "health/latest.json").read_text(encoding="utf-8"))

    async def fake_load_catalogue() -> tuple[dict, dict]:
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", fake_load_catalogue)
    async with Client(server.mcp) as client:
        result = await client.read_resource("datapulse://index")

    payload = json.loads(result[0].text)
    assert any(
        item["id"] == "gtfs_static_ktmb" and item["namespace"] == "transport"
        for item in payload
    )


async def test_get_freshness_summary_returns_published_snapshot():
    async with Client(server.mcp) as client:
        result = await client.call_tool("get_freshness_summary", {})
    payload = result.data if hasattr(result, "data") else result
    assert isinstance(payload, dict)
    assert "checked_at" in payload
    assert "dataset_total" in payload
    assert isinstance(payload["dataset_total"], int)
    assert payload["dataset_total"] > 0


async def test_get_freshness_summary_call_tool_matches_direct_handler():
    async with Client(server.mcp) as client:
        via_client = await client.call_tool("get_freshness_summary", {})
    direct = await server.get_freshness_summary()
    client_payload = via_client.data if hasattr(via_client, "data") else via_client
    assert client_payload["dataset_total"] == direct["dataset_total"]
    assert client_payload["checked_at"] == direct["checked_at"]


def test_http_entrypoint_runs_stateless() -> None:
    """The public endpoint must not keep a session table that crawlers can fill."""
    import ast

    tree = ast.parse((MCP_DIR / "server.py").read_text(encoding="utf-8"))
    run_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "run"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "mcp"
    ]
    assert len(run_calls) == 1
    keywords = {kw.arg: kw.value for kw in run_calls[0].keywords}
    assert isinstance(keywords.get("stateless_http"), ast.Constant)
    assert keywords["stateless_http"].value is True
    assert "max_sessions" not in keywords


async def test_pro_bulk_verify_datasets_returns_compact_records(monkeypatch):
    entry = {"id": "fuelprice", "licence": "CC BY 4.0", "name": "Fuel prices", "source": "Test source", "steward": "Ministry of Finance Malaysia", "custodian": "mof", "url": "https://example.test/fuel", "health_report": "data/fuelprice.md"}
    row = {"dataset_id": "fuelprice", "last_checked": "2026-08-30T08:06:09Z", "status": "fresh", "message": "HTTP 200", "request_url": "https://example.test/fuel", "access_method": "direct", "http_status": 200, "content_length": 1, "last_modified": None, "content_freshness_date": "2026-08-30", "first_record_timestamp": "2026-08-30", "record_count": 1, "record_count_within_tolerance": True, "freshness_signal": "content-date-parse", "freshness_signal_source": "content_date_parse"}
    manifest = {"datasets": [entry, {**entry, "id": "pricecatcher", "name": "Price catcher"}]}
    health = {"schema": "datapulse/v0.4/dataset-health", "checked_at": "2026-08-30T08:06:09Z", "datasets": [row, {**row, "dataset_id": "pricecatcher"}]}

    async def load():
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", load)
    async with Client(server.pro_mcp) as client:
        data = (await client.call_tool("bulk_verify_datasets", {"dataset_ids": ["fuelprice", "pricecatcher", "fuelprice"]})).data
    assert data["schema"] == "datapulse/pro/bulk-verification/v2"
    assert data["scope"] == "published_observations" and data["semantic_truth_claimed"] is False
    assert data["snapshot_checked_at"] == health["checked_at"] and data["health_schema"] == health["schema"]
    assert (data["requested_count"], data["verified_count"], data["error_count"]) == (3, 2, 0)
    assert data["summary"] == {"by_status": {"fresh": 2}, "with_receipt_digest": 2}
    assert [r["dataset_id"] for r in data["results"]] == ["fuelprice", "pricecatcher"]
    keys = {"dataset_id", "name", "source", "steward", "custodian", "licence", "licence_url", "source_url", "status", "status_reason", "last_checked", "content_freshness_date", "freshness_signal_source", "staleness_days", "record_count", "expected_record_count", "content_shape_changed", "anomaly_detected", "message", "citation_text", "receipt_digest", "evidence_url", "receipt_bundle_url", "health_report"}
    for record in data["results"]:
        assert set(record) == keys and record["status"] == "fresh"
        assert record["licence_url"] == "https://creativecommons.org/licenses/by/4.0/"
        assert record["receipt_digest"].startswith("sha256:")
        assert record["evidence_url"].endswith(f"/data/{record['dataset_id']}.receipt.evidence.json")
        assert record["receipt_bundle_url"].endswith(f"/data/{record['dataset_id']}.receipt.sigstore.json")
        assert record["name"] in record["citation_text"] and "2026-08-30T08:06:09Z" in record["citation_text"] and "published status fresh." in record["citation_text"]


async def test_pro_v2_accounts_for_unprobed_rows_without_claiming_receipt_checks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def load() -> tuple[dict, dict]:
        return (
            {"datasets": [{"id": "fuelprice", "licence": "CC BY 4.0"}]},
            {"checked_at": "2027-01-01T00:00:00Z", "datasets": [
                {"dataset_id": "fuelprice", "last_checked": None, "status": "unknown-freshness"},
            ]},
        )

    async def no_fetch(path: str) -> bytes:
        pytest.fail(f"unexpected receipt retrieval: {path}")

    monkeypatch.setattr(server, "_load_catalogue", load)
    monkeypatch.setattr(server, "_fetch_bytes", no_fetch)
    args = {"dataset_ids": ["fuelprice", "fuelprice", "absent"]}
    async with Client(server.pro_mcp) as client:
        bulk = (await client.call_tool("bulk_verify_datasets", args)).data
        report = (await client.call_tool("export_evidence_report", args)).data

    assert bulk["schema"] == "datapulse/pro/bulk-verification/v2"
    assert report["schema"] == "datapulse/pro/evidence-report/v2"
    assert bulk["results"] == report["datasets"]
    [row] = bulk["results"]
    assert row["last_checked"] is row["receipt_digest"] is None
    for response in (bulk, report):
        assert response["requested_count"] == 3
        assert response["unique_requested_count"] == response["published_row_count"] + response["error_count"] == 2
        assert response["published_row_count"] == response["unprobed_count"] == 1
        assert response["published_observation_count"] == response["verified_count"] == 0
        assert response["summary"]["with_receipt_digest"] == 0
        assert response["receipt_scope"] == "expected_references_only"
        assert response["receipts_retrieved_count"] == response["evidence_structurally_validated_count"] == 0
        assert response["receipt_content_matched_count"] == response["cryptographically_authenticated_count"] == 0
        assert response["semantic_truth_claimed"] is False


async def test_pro_bulk_verify_datasets_reports_unknown_and_missing_rows(monkeypatch):
    entry = {"id": "fuelprice", "licence": "CC BY 4.0", "name": "Fuel prices", "source": "Test source", "steward": "Ministry of Finance Malaysia", "custodian": "mof", "url": "https://example.test/fuel", "health_report": "data/fuelprice.md"}
    row = {"dataset_id": "fuelprice", "last_checked": "2026-08-30T08:06:09Z", "status": "fresh", "message": "HTTP 200", "request_url": "https://example.test/fuel", "access_method": "direct", "http_status": 200, "content_length": 1, "last_modified": None, "content_freshness_date": "2026-08-30", "first_record_timestamp": "2026-08-30", "record_count": 1, "record_count_within_tolerance": True, "freshness_signal": "content-date-parse", "freshness_signal_source": "content_date_parse"}
    manifest = {"datasets": [entry, {**entry, "id": "pricecatcher", "name": "Price catcher"}]}
    health = {"schema": "datapulse/v0.4/dataset-health", "checked_at": "2026-08-30T08:06:09Z", "datasets": [row, {**row, "dataset_id": "pricecatcher"}]}

    async def load():
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", load)
    manifest["datasets"].append({**entry, "id": "no_health"})
    async with Client(server.pro_mcp) as client:
        data = (await client.call_tool("bulk_verify_datasets", {"dataset_ids": ["fuelprice", "unknown_id", "no_health"]})).data
    assert [r["dataset_id"] for r in data["results"]] == ["fuelprice"]
    assert data["errors"] == [{"dataset_id": "unknown_id", "error": "unknown_dataset_id"}, {"dataset_id": "no_health", "error": "no_published_health_row"}]
    assert (data["requested_count"], data["verified_count"], data["error_count"]) == (3, 1, 2)


async def test_pro_bulk_verify_datasets_rejects_more_than_fifty_ids(monkeypatch):
    entry = {"id": "fuelprice", "licence": "CC BY 4.0", "name": "Fuel prices", "source": "Test source", "steward": "Ministry of Finance Malaysia", "custodian": "mof", "url": "https://example.test/fuel", "health_report": "data/fuelprice.md"}
    row = {"dataset_id": "fuelprice", "last_checked": "2026-08-30T08:06:09Z", "status": "fresh", "message": "HTTP 200", "request_url": "https://example.test/fuel", "access_method": "direct", "http_status": 200, "content_length": 1, "last_modified": None, "content_freshness_date": "2026-08-30", "first_record_timestamp": "2026-08-30", "record_count": 1, "record_count_within_tolerance": True, "freshness_signal": "content-date-parse", "freshness_signal_source": "content_date_parse"}
    manifest = {"datasets": [entry, {**entry, "id": "pricecatcher", "name": "Price catcher"}]}
    health = {"schema": "datapulse/v0.4/dataset-health", "checked_at": "2026-08-30T08:06:09Z", "datasets": [row, {**row, "dataset_id": "pricecatcher"}]}

    async def load():
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", load)
    async with Client(server.pro_mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool("bulk_verify_datasets", {"dataset_ids": [str(i) for i in range(51)]})


async def test_pro_export_evidence_report_is_deterministic_and_digest_bound(monkeypatch):
    entry = {"id": "fuelprice", "licence": "CC BY 4.0", "name": "Fuel prices", "source": "Test source", "steward": "Ministry of Finance Malaysia", "custodian": "mof", "url": "https://example.test/fuel", "health_report": "data/fuelprice.md"}
    row = {"dataset_id": "fuelprice", "last_checked": "2026-08-30T08:06:09Z", "status": "fresh", "message": "HTTP 200", "request_url": "https://example.test/fuel", "access_method": "direct", "http_status": 200, "content_length": 1, "last_modified": None, "content_freshness_date": "2026-08-30", "first_record_timestamp": "2026-08-30", "record_count": 1, "record_count_within_tolerance": True, "freshness_signal": "content-date-parse", "freshness_signal_source": "content_date_parse"}
    manifest = {"datasets": [entry, {**entry, "id": "pricecatcher", "name": "Price catcher"}]}
    health = {"schema": "datapulse/v0.4/dataset-health", "checked_at": "2026-08-30T08:06:09Z", "datasets": [row, {**row, "dataset_id": "pricecatcher"}]}

    async def load():
        return manifest, health

    monkeypatch.setattr(server, "_load_catalogue", load)
    async with Client(server.pro_mcp) as client:
        args = {"dataset_ids": ["fuelprice", "pricecatcher"], "title": "  Audit  "}
        data = (await client.call_tool("export_evidence_report", args)).data
        repeat = (await client.call_tool("export_evidence_report", args)).data
        different = (await client.call_tool("export_evidence_report", {"dataset_ids": ["fuelprice"]})).data
    assert data["schema"] == "datapulse/pro/evidence-report/v2" and data["title"] == "Audit"
    assert data["semantic_truth_claimed"] is False and len(data["datasets"]) == 2
    assert "not a new signature" in data["note"]
    body = data.copy()
    digest = body.pop("report_sha256")
    expected = hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert digest == "sha256:" + expected == repeat["report_sha256"]
    assert digest != different["report_sha256"]


async def test_pro_tools_are_registered_only_on_pro_app():
    free_tools = {tool.name: tool for tool in await server.mcp.list_tools()}
    assert len(free_tools) == 19
    assert not {"bulk_verify_datasets", "export_evidence_report"} & free_tools.keys()
    pro_tools = {tool.name: tool for tool in await server.pro_mcp.list_tools()}
    assert set(pro_tools) == {"bulk_verify_datasets", "export_evidence_report"}
    for tool in pro_tools.values():
        assert tool.annotations.model_dump(by_alias=True, exclude_none=True) == EXPECTED_TOOL_ANNOTATIONS
        assert all(word in tool.description.lower() for word in ("read-only", "published", "semantic truth"))
