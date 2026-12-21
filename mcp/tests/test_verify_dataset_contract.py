"""verify_dataset returns an honest, self-describing verdict for every outcome.

The coverage manifest, the attestation index and the bundle fetch are faked in
memory; no test touches the network or a real cosign. The current attestation
reference from the index must survive every receipt outcome.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastmcp import Client


MCP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MCP_DIR))

import server  # noqa: E402
from test_mcp_verify_dataset import _bundle_for, _catalogue, _statement_for  # noqa: E402


pytestmark = pytest.mark.anyio

LEGACY_KEYS = {
    "dataset_id", "dataset", "health", "evidence", "receipt_digest", "signed",
    "verifier_output", "bundle_ref", "statement_ref", "certificate_identity",
    "certificate_oidc_issuer", "verification_hint", "provenance_artifact_url",
}
CHRONOLOGY_KEYS = {"signature_valid", "current_row_match", "signed_digest", "current_digest", "observation_relation"}
RELATIONS = {
    "exact_match", "current_later", "equal_time_change", "reversed_timestamps",
    "different_dataset", "unavailable",
}
# Signature verified, but the signed statement is not the current row.
SIGNED_CODES = (
    server.RECEIPT_VERIFIED,
    "receipt_statement_superseded",
    "receipt_statement_equal_time",
    "receipt_statement_reversed",
    "receipt_statement_identity_mismatch",
    "receipt_statement_chronology_unavailable",
)
NOT_SUPERSEDED_CODES = SIGNED_CODES[2:]
REF_KEYS = ("bundle_ref", "statement_ref", "provenance_artifact_url")
CURRENT_ATTESTATION_REF = "attestations/2026-12-11/fuelprice.json"


def _coverage(*, signed: list[str], unsigned: list[dict[str, str]] | None = None) -> dict[str, Any]:
    unsigned = unsigned or []
    return {
        "schema": "datapulse/v1/receipt-coverage",
        "generated_at": "2026-11-13T00:00:00Z",
        "total": len(signed) + len(unsigned),
        "signed_count": len(signed),
        "signed": signed,
        "unsigned": unsigned,
    }


def _not_found(path: str) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", f"https://example.test/{path}")
    return httpx.HTTPStatusError("404", request=request, response=httpx.Response(404, request=request))


class Fakes:
    """In-memory published site: one coverage manifest and one bundle source."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.manifest, self.health = _catalogue()
        self.coverage: dict[str, Any] | Exception = _coverage(signed=["fuelprice"])
        self.bundle: bytes | Exception = _bundle_for(self.manifest, self.health)
        self.statement: bytes | Exception = server._decode_payload(json.loads(self.bundle))
        self.verifier: tuple[bool, str] = (True, "Verified OK")
        self.bundle_fetches: list[str] = []
        self.verifier_calls = 0
        self.verified_evidence: dict[str, Any] | None = None
        self.attestation_index: dict[str, Any] = {
            "schema": "datapulse/v1/attestation-index",
            "attestations": {"fuelprice": CURRENT_ATTESTATION_REF},
        }

        async def load_attestation_index() -> dict[str, Any]:
            return self.attestation_index

        async def load_catalogue() -> tuple[dict, dict]:
            return self.manifest, self.health

        async def fetch_json(path: str) -> dict:
            assert path == "data/receipts-manifest.json", path
            if isinstance(self.coverage, Exception):
                raise self.coverage
            return self.coverage

        async def fetch_bytes(path: str) -> bytes:
            self.bundle_fetches.append(path)
            value = self.statement if path.endswith(".receipt.statement.json") else self.bundle
            if isinstance(value, Exception):
                raise value
            return value

        def verify(**kwargs: Any) -> tuple[bool, str]:
            self.verifier_calls += 1
            self.verified_evidence = kwargs["evidence"]
            return self.verifier

        monkeypatch.setattr(server, "_load_catalogue", load_catalogue)
        monkeypatch.setattr(server, "_load_attestation_index", load_attestation_index)
        monkeypatch.setattr(server, "_fetch_json", fetch_json)
        monkeypatch.setattr(server, "_fetch_bytes", fetch_bytes)
        monkeypatch.setattr(server, "_verify_sigstore_receipt", verify)

    async def call(self, include_proof_steps: bool) -> dict[str, Any]:
        async with Client(server.mcp) as client:
            result = await client.call_tool(
                "verify_dataset", {"dataset_id": "fuelprice", "include_proof_steps": include_proof_steps}
            )
        return result.data


def _digest(row: dict[str, Any], manifest: dict[str, Any]) -> str:
    evidence = server.canonical_evidence_row(row, manifest["datasets"][0])
    return f"sha256:{hashlib.sha256(server.receipt_statement_bytes(evidence)).hexdigest()}"


def _sign_other_row(fakes: Fakes, *, row: dict[str, Any] | None = None, statement: dict[str, Any] | None = None) -> str:
    """Publish a signed statement that differs from the current row; return its digest.

    ``row`` replaces the signed health row; ``statement`` post-processes the
    generated statement (e.g. to alter the subject). The current catalogue is
    left untouched, so the signed and current statements differ.
    """
    health = copy.deepcopy(fakes.health)
    if row is not None:
        health["datasets"][0] = row
    manifest = fakes.manifest
    generated = _statement_for(manifest, health)
    if statement is not None:
        generated = statement(generated) if callable(statement) else statement
    payload = server.receipt_statement_bytes(generated)
    bundle = json.loads(_bundle_for(manifest, health))
    bundle["dsseEnvelope"]["payload"] = base64.b64encode(payload).decode()
    fakes.bundle = json.dumps(bundle).encode()
    fakes.statement = payload
    return f"sha256:{hashlib.sha256(server.receipt_statement_bytes(generated['predicate']['health'])).hexdigest()}"


@pytest.fixture
def fakes(monkeypatch: pytest.MonkeyPatch) -> Fakes:
    return Fakes(monkeypatch)


def _assert_reason(data: dict[str, Any], code: str, include_proof_steps: bool) -> None:
    assert LEGACY_KEYS <= set(data)
    assert isinstance(data["signed"], bool)
    reason = data["reason"]
    assert reason["code"] == code
    assert isinstance(reason["message"], str) and reason["message"].strip()
    assert data["signed"] is (code in SIGNED_CODES)
    assert CHRONOLOGY_KEYS <= set(data)
    assert data["signature_valid"] is data["signed"]
    assert isinstance(data["current_row_match"], bool)
    assert data["current_row_match"] is (code == server.RECEIPT_VERIFIED)
    assert data["observation_relation"] in RELATIONS
    assert data["current_digest"] == data["receipt_digest"]
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", data["current_digest"])
    assert data["signed_digest"] is None or re.fullmatch(r"sha256:[0-9a-f]{64}", data["signed_digest"])
    assert (data["observation_relation"] == "current_later") or code != "receipt_statement_superseded"
    assert (code == "receipt_statement_superseded") is (
        data["signature_valid"] is True and data["observation_relation"] == "current_later"
    )
    # The reason and coverage fields are additions: the current attestation
    # reference from the index is published regardless of the receipt outcome.
    assert data["dataset"]["attestation_ref"] == CURRENT_ATTESTATION_REF
    if include_proof_steps:
        assert isinstance(data["verifier_output"], str) and data["verifier_output"]
    else:
        assert data["verifier_output"] is None


both = pytest.mark.parametrize("include_proof_steps", [False, True])


@both
async def test_published_and_verified(fakes: Fakes, include_proof_steps: bool) -> None:
    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_VERIFIED, include_proof_steps)
    assert data["signed"] is True
    assert data["receipt_coverage"]["state"] == "listed_signed"
    assert data["signature_valid"] is True and data["current_row_match"] is True
    assert data["observation_relation"] == "exact_match"
    assert data["signed_digest"] == data["current_digest"] == data["receipt_digest"]
    for key in REF_KEYS:
        assert data[key].startswith("https://")
    assert data["bundle_ref"] in data["verification_hint"]
    assert fakes.bundle_fetches == ["data/fuelprice.receipt.sigstore.json", "data/fuelprice.receipt.statement.json"]


@both
async def test_published_but_signature_rejected(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.verifier = (False, "Error: none of the expected identities matched")

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_VERIFICATION_FAILED, include_proof_steps)
    assert data["signed"] is False
    assert data["signature_valid"] is False and data["current_row_match"] is False
    assert data["observation_relation"] == "exact_match"
    assert data["signed_digest"] == data["current_digest"]
    assert data["bundle_ref"].endswith("/data/fuelprice.receipt.sigstore.json")
    assert "none of the expected identities" not in data["reason"]["message"]


@both
async def test_published_statement_superseded(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.health["datasets"][0]["last_checked"] = "2026-09-01T00:00:00Z"

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, "receipt_statement_superseded", include_proof_steps)
    assert data["signed"] is True
    assert data["signature_valid"] is True and data["current_row_match"] is False
    assert data["observation_relation"] == "current_later"
    assert data["signed_digest"] != data["current_digest"]
    assert data["current_digest"] == data["receipt_digest"] == _digest(fakes.health["datasets"][0], fakes.manifest)
    assert fakes.verifier_calls == 1
    assert fakes.verified_evidence == json.loads(fakes.statement)["predicate"]["health"]
    assert fakes.verified_evidence["last_checked"] != fakes.health["datasets"][0]["last_checked"]


@both
async def test_superseded_statement_with_bad_signature_fails(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.health["datasets"][0]["last_checked"] = "2026-09-01T00:00:00Z"
    fakes.verifier = (False, "bad signature")

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_VERIFICATION_FAILED, include_proof_steps)
    assert data["signed"] is False and data["signature_valid"] is False
    assert data["current_row_match"] is False
    assert data["signed_digest"] != data["current_digest"]
    assert data["reason"]["code"] != "receipt_statement_superseded"
    assert fakes.verifier_calls == 1


@both
async def test_statement_fetch_failure_fails_closed(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.statement = _not_found("data/fuelprice.receipt.statement.json")

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_VERIFICATION_FAILED, include_proof_steps)
    assert fakes.verifier_calls == 0


@both
async def test_published_but_payload_does_not_bind_statement(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.statement = b"{}"

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_VERIFICATION_FAILED, include_proof_steps)
    assert fakes.verifier_calls == 0


@both
async def test_listed_signed_but_bundle_unreachable(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.bundle = _not_found("data/fuelprice.receipt.sigstore.json")

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_VERIFICATION_FAILED, include_proof_steps)
    assert "HTTPStatusError" in data["reason"]["message"]


@both
async def test_receipt_not_published_for_this_dataset(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.coverage = _coverage(signed=["deaths"], unsigned=[{"id": "fuelprice", "reason": "signing_failed"}])

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_NOT_PUBLISHED, include_proof_steps)
    assert data["signed"] is False
    assert "signing_failed" in data["reason"]["message"]
    assert data["receipt_coverage"]["state"] == "listed_unsigned"
    assert data["receipt_coverage"]["unsigned_reason"] == "signing_failed"
    assert data["signature_valid"] is False and data["current_row_match"] is False
    assert data["signed_digest"] is None and data["observation_relation"] == "unavailable"
    assert data["current_digest"] == data["receipt_digest"]
    for key in REF_KEYS:
        assert data[key] is None
    assert data["verification_hint"] is None
    assert fakes.bundle_fetches == []
    assert fakes.verifier_calls == 0
    # The digest and evidence still describe the published health row.
    assert data["receipt_digest"].startswith("sha256:")


@both
async def test_dataset_absent_from_manifest_is_not_published(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.coverage = _coverage(signed=["deaths"])

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_NOT_PUBLISHED, include_proof_steps)
    assert data["receipt_coverage"]["state"] == "not_listed"
    assert all(data[key] is None for key in REF_KEYS)
    assert fakes.bundle_fetches == []


@both
@pytest.mark.parametrize(
    "coverage",
    [
        _not_found("data/receipts-manifest.json"),
        httpx.ConnectError("offline"),
        json.JSONDecodeError("spa fallback", "<html>", 0),
        {"schema": "something/else", "signed": ["fuelprice"], "unsigned": []},
        {"schema": "datapulse/v1/receipt-coverage", "signed": "fuelprice", "unsigned": []},
    ],
    ids=["http-404", "connect-error", "html-fallback", "wrong-schema", "malformed"],
)
async def test_coverage_manifest_unavailable(fakes: Fakes, include_proof_steps: bool, coverage: Any) -> None:
    fakes.coverage = coverage
    fakes.bundle = _not_found("data/fuelprice.receipt.sigstore.json")

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_COVERAGE_UNAVAILABLE, include_proof_steps)
    assert data["signed"] is False
    assert data["receipt_coverage"]["state"] == "unavailable"


@both
async def test_manifest_unavailable_still_verifies_a_published_bundle(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.coverage = _not_found("data/receipts-manifest.json")

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_VERIFIED, include_proof_steps)
    assert data["receipt_coverage"]["state"] == "unavailable"


@both
async def test_server_without_cosign_reports_verifier_unavailable(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.verifier = (False, server._COSIGN_UNAVAILABLE_OUTPUT)

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_VERIFIER_UNAVAILABLE, include_proof_steps)
    assert data["signed"] is False


def _signed_row(fakes: Fakes, **changes: Any) -> dict[str, Any]:
    return {**copy.deepcopy(fakes.health["datasets"][0]), **changes}


def _assert_not_superseded(data: dict[str, Any], code: str, relation: str, signed_digest: str) -> None:
    assert data["reason"]["code"] == code
    assert data["reason"]["code"] != "receipt_statement_superseded"
    assert data["observation_relation"] == relation
    assert data["signed_digest"] == signed_digest
    assert data["current_digest"] == data["receipt_digest"] != signed_digest
    assert data["signature_valid"] is True and data["signed"] is True
    assert data["current_row_match"] is False


@both
async def test_strictly_later_current_observation_is_superseded(fakes: Fakes, include_proof_steps: bool) -> None:
    signed_digest = _sign_other_row(fakes, row=_signed_row(fakes, last_checked="2026-08-29T08:06:09Z"))

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, "receipt_statement_superseded", include_proof_steps)
    assert data["observation_relation"] == "current_later"
    assert data["signed_digest"] == signed_digest != data["current_digest"]
    assert data["signature_valid"] is True and data["current_row_match"] is False


@both
async def test_equal_time_change_is_not_superseded(fakes: Fakes, include_proof_steps: bool) -> None:
    signed_digest = _sign_other_row(fakes, row=_signed_row(fakes, status="stale", message="HTTP 500"))

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, "receipt_statement_equal_time", include_proof_steps)
    _assert_not_superseded(data, "receipt_statement_equal_time", "equal_time_change", signed_digest)


@both
async def test_equal_instant_in_other_offset_is_equal_time(fakes: Fakes, include_proof_steps: bool) -> None:
    signed_digest = _sign_other_row(fakes, row=_signed_row(fakes, last_checked="2026-08-30T16:06:09+08:00"))

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, "receipt_statement_equal_time", include_proof_steps)
    _assert_not_superseded(data, "receipt_statement_equal_time", "equal_time_change", signed_digest)


@both
async def test_reversed_timestamps_are_not_superseded(fakes: Fakes, include_proof_steps: bool) -> None:
    signed_digest = _sign_other_row(fakes, row=_signed_row(fakes, last_checked="2026-09-15T00:00:00Z"))

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, "receipt_statement_reversed", include_proof_steps)
    _assert_not_superseded(data, "receipt_statement_reversed", "reversed_timestamps", signed_digest)


@both
async def test_different_signed_dataset_id_is_identity_mismatch(fakes: Fakes, include_proof_steps: bool) -> None:
    # The signed statement is for another dataset and carries a later-looking
    # (older-current) timestamp pair that would otherwise be "superseded".
    signed_digest = _sign_other_row(
        fakes, row=_signed_row(fakes, dataset_id="cpi", last_checked="2026-08-29T08:06:09Z")
    )

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, "receipt_statement_identity_mismatch", include_proof_steps)
    _assert_not_superseded(data, "receipt_statement_identity_mismatch", "different_dataset", signed_digest)


@both
async def test_different_signed_subject_is_identity_mismatch(fakes: Fakes, include_proof_steps: bool) -> None:
    def other_subject(generated: dict[str, Any]) -> dict[str, Any]:
        generated = copy.deepcopy(generated)
        generated["subject"][0]["name"] = "data/cpi.receipt.evidence.json"
        return generated

    signed_digest = _sign_other_row(
        fakes, row=_signed_row(fakes, last_checked="2026-08-29T08:06:09Z"), statement=other_subject
    )

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, "receipt_statement_identity_mismatch", include_proof_steps)
    _assert_not_superseded(data, "receipt_statement_identity_mismatch", "different_dataset", signed_digest)


@both
@pytest.mark.parametrize("bad", [None, "", "not-a-timestamp", "2026-08-29T08:06:09", 12345], ids=[
    "null", "empty", "garbage", "naive", "number",
])
async def test_invalid_signed_timestamp_is_chronology_unavailable(
    fakes: Fakes, include_proof_steps: bool, bad: Any
) -> None:
    signed_digest = _sign_other_row(fakes, row=_signed_row(fakes, last_checked=bad))

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, "receipt_statement_chronology_unavailable", include_proof_steps)
    _assert_not_superseded(data, "receipt_statement_chronology_unavailable", "unavailable", signed_digest)


@both
@pytest.mark.parametrize("bad", [None, "garbage"], ids=["null", "garbage"])
async def test_invalid_current_timestamp_is_chronology_unavailable(
    fakes: Fakes, include_proof_steps: bool, bad: Any
) -> None:
    signed_digest = _sign_other_row(fakes)  # signs the pristine row, then the current one degrades
    fakes.health["datasets"][0]["last_checked"] = bad

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, "receipt_statement_chronology_unavailable", include_proof_steps)
    _assert_not_superseded(data, "receipt_statement_chronology_unavailable", "unavailable", signed_digest)


@both
async def test_missing_signed_timestamp_field_is_chronology_unavailable(
    fakes: Fakes, include_proof_steps: bool
) -> None:
    def drop_field(generated: dict[str, Any]) -> dict[str, Any]:
        generated = copy.deepcopy(generated)
        generated["predicate"]["health"].pop("last_checked", None)
        return generated

    signed_digest = _sign_other_row(fakes, statement=drop_field)

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, "receipt_statement_chronology_unavailable", include_proof_steps)
    _assert_not_superseded(data, "receipt_statement_chronology_unavailable", "unavailable", signed_digest)


@both
@pytest.mark.parametrize(
    "signed_last_checked, relation",
    [
        ("2026-08-29T08:06:09Z", "current_later"),
        ("2026-08-30T08:06:09Z", "equal_time_change"),
        ("2026-09-15T00:00:00Z", "reversed_timestamps"),
    ],
)
async def test_bad_signature_with_difference_is_never_superseded(
    fakes: Fakes, include_proof_steps: bool, signed_last_checked: str, relation: str
) -> None:
    changes: dict[str, Any] = {"last_checked": signed_last_checked}
    if relation == "equal_time_change":
        changes["status"] = "stale"
    signed_digest = _sign_other_row(fakes, row=_signed_row(fakes, **changes))
    fakes.verifier = (False, "bad signature")

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_VERIFICATION_FAILED, include_proof_steps)
    assert data["signed"] is False and data["signature_valid"] is False
    assert data["current_row_match"] is False
    assert data["signed_digest"] == signed_digest
    assert data["current_digest"] == data["receipt_digest"] != signed_digest
    assert data["observation_relation"] == relation
    assert data["reason"]["code"] != "receipt_statement_superseded"


@both
async def test_unavailable_signed_receipt_reports_unavailable_relation(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.bundle = _not_found("data/fuelprice.receipt.sigstore.json")

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_VERIFICATION_FAILED, include_proof_steps)
    assert data["signature_valid"] is False and data["current_row_match"] is False
    assert data["signed_digest"] is None
    assert data["observation_relation"] == "unavailable"
    assert data["current_digest"] == data["receipt_digest"]


@both
async def test_unbound_statement_reports_no_signed_digest(fakes: Fakes, include_proof_steps: bool) -> None:
    fakes.statement = b"{}"

    data = await fakes.call(include_proof_steps)

    _assert_reason(data, server.RECEIPT_VERIFICATION_FAILED, include_proof_steps)
    assert data["signed_digest"] is None and data["observation_relation"] == "unavailable"
    assert data["signature_valid"] is False and data["current_row_match"] is False


async def test_current_row_match_is_true_only_on_exact_match_with_valid_signature(fakes: Fakes) -> None:
    exact = await fakes.call(False)
    assert exact["current_row_match"] is True

    fakes.verifier = (False, "bad signature")
    rejected = await fakes.call(False)
    assert rejected["observation_relation"] == "exact_match"
    assert rejected["current_row_match"] is False and rejected["signature_valid"] is False


async def test_signed_is_true_only_on_the_verified_path(fakes: Fakes) -> None:
    observed: dict[str, bool] = {}
    scenarios = {
        "verified": lambda: None,
        "rejected": lambda: setattr(fakes, "verifier", (False, "bad signature")),
        "unpublished": lambda: setattr(fakes, "coverage", _coverage(signed=[])),
        "unavailable": lambda: (
            setattr(fakes, "coverage", _not_found("m")), setattr(fakes, "bundle", _not_found("b"))
        ),
    }
    for label, arrange in scenarios.items():
        fakes.coverage = _coverage(signed=["fuelprice"])
        fakes.bundle = _bundle_for(fakes.manifest, fakes.health)
        fakes.verifier = (True, "Verified OK")
        arrange()
        data = await fakes.call(False)
        observed[label] = data["signed"]
        assert data["signed"] is (data["reason"]["code"] == server.RECEIPT_VERIFIED)
    assert observed == {"verified": True, "rejected": False, "unpublished": False, "unavailable": False}


async def test_coverage_manifest_is_read_from_the_local_artifact_path_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "data/receipts-manifest.json").write_text(
        json.dumps(_coverage(signed=[], unsigned=[{"id": "fuelprice", "reason": "signer_unavailable"}])),
        encoding="utf-8",
    )
    monkeypatch.setenv("DATAPULSE_ARTIFACT_ROOT", str(tmp_path))

    async def forbidden_remote(path: str) -> dict:
        raise AssertionError(f"remote fetch attempted for {path}")

    monkeypatch.setattr(server, "_fetch_remote_json", forbidden_remote)

    coverage = await server._load_receipt_coverage()

    assert coverage is not None
    assert coverage["signed"] == frozenset()
    assert coverage["unsigned"] == {"fuelprice": "signer_unavailable"}


async def test_coverage_manifest_falls_back_to_the_published_site(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATAPULSE_DISABLE_LOCAL_ARTIFACTS", "1")
    requested: list[str] = []

    async def remote(path: str) -> dict:
        requested.append(path)
        return _coverage(signed=["fuelprice"])

    monkeypatch.setattr(server, "_fetch_remote_json", remote)

    coverage = await server._load_receipt_coverage()

    assert requested == ["data/receipts-manifest.json"]
    assert coverage is not None and coverage["signed"] == frozenset({"fuelprice"})
