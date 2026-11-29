#!/usr/bin/env python3
"""Verify the additive health/Ed25519/Rekor attestation binding contract."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


DEFAULT_MAX_AGE_SECONDS = 36 * 60 * 60
DIGEST = re.compile(r"[0-9a-f]{64}")
DSSE_DIGEST = re.compile(r"[0-9a-f]{64}", re.IGNORECASE)
REKOR_INTEGER = re.compile(r"[0-9]+$")
ATTESTATION_KEY_PURPOSE = "attestation-chain-signing"


class ContractError(ValueError):
    """Published attestation metadata violates the binding contract."""


def canonical(value: object) -> bytes:
    """Retain the canonical JSON form used by legacy Ed25519 verifiers."""
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _load(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ContractError(f"{label} is missing or invalid") from error
    if not isinstance(value, dict):
        raise ContractError(f"{label} must be an object")
    return value


def _parse_time(value: object, label: str) -> datetime:
    if not isinstance(value, str):
        raise ContractError(f"{label} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ContractError(f"{label} must be an ISO-8601 timestamp") from error
    if parsed.tzinfo is None:
        raise ContractError(f"{label} must include a UTC offset")
    return parsed.astimezone(timezone.utc)


def _digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _normalise_digest(value: object, label: str) -> str:
    if isinstance(value, str) and DIGEST.fullmatch(value):
        return value
    if isinstance(value, str):
        try:
            decoded = base64.b64decode(value, validate=True)
        except (ValueError, UnicodeEncodeError):
            decoded = b""
        if len(decoded) == hashlib.sha256().digest_size:
            return decoded.hex()
    raise ContractError(f"{label} is not a SHA-256 digest")


def _normalise_rekor_integer(value: object) -> int:
    """Accept protobuf JSON int64 values without accepting numeric lookalikes."""
    if isinstance(value, bool):
        raise ContractError("Rekor inclusion proof is invalid")
    if isinstance(value, int) and value >= 0:
        return value
    if isinstance(value, str) and REKOR_INTEGER.fullmatch(value):
        return int(value)
    raise ContractError("Rekor inclusion proof is invalid")


def _dsse_subject_digest(bundle: dict[str, Any]) -> str:
    """Return the sole in-toto subject digest from a DSSE-only bundle."""
    if "messageSignature" in bundle:
        raise ContractError("Sigstore bundle must contain a DSSE attestation, not a message signature")
    envelope = bundle.get("dsseEnvelope")
    if not isinstance(envelope, dict):
        raise ContractError("Sigstore bundle DSSE envelope is missing")
    if envelope.get("payloadType") != "application/vnd.in-toto+json":
        raise ContractError("Sigstore bundle DSSE payloadType is not application/vnd.in-toto+json")
    payload = envelope.get("payload")
    if not isinstance(payload, str):
        raise ContractError("Sigstore bundle DSSE payload is missing")
    try:
        statement = json.loads(base64.b64decode(payload, validate=True).decode("utf-8"))
    except (ValueError, UnicodeError, json.JSONDecodeError) as error:
        raise ContractError("Sigstore bundle DSSE payload is not valid in-toto JSON") from error
    if not isinstance(statement, dict) or not isinstance(statement.get("subject"), list):
        raise ContractError("Sigstore bundle DSSE statement subject is malformed")
    subjects = statement["subject"]
    if len(subjects) != 1 or not isinstance(subjects[0], dict):
        raise ContractError("Sigstore bundle DSSE statement must contain exactly one subject")
    digest = subjects[0].get("digest")
    value = digest.get("sha256") if isinstance(digest, dict) else None
    if not isinstance(value, str) or DSSE_DIGEST.fullmatch(value) is None:
        raise ContractError("Sigstore bundle DSSE subject digest is not a SHA-256 digest")
    return value.lower()


def _safe_ref(value: object, prefix: str, suffix: str = ".json") -> str:
    if not isinstance(value, str):
        raise ContractError("attestation proof reference is missing")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or ".." in path.parts
        or not value.startswith(prefix)
        or not value.endswith(suffix)
    ):
        raise ContractError("attestation proof reference is unsafe")
    return value


def _registry_key(
    registry: dict[str, Any], key_id: object, published_at: datetime, now: datetime
) -> tuple[dict[str, Any], Ed25519PublicKey]:
    rows = registry.get("keys")
    if registry.get("schema") != "datapulse/v2/probe-key-registry" or not isinstance(rows, list):
        raise ContractError("key registry is invalid")
    matches = [row for row in rows if isinstance(row, dict) and row.get("key_id") == key_id]
    if len(matches) != 1:
        raise ContractError("attestation key is missing or ambiguous")
    row = matches[0]
    if row.get("purpose") != ATTESTATION_KEY_PURPOSE:
        raise ContractError("attestation key has the wrong purpose")
    if registry.get("current_key_id") != key_id or row.get("status") != "active":
        raise ContractError("attestation key is not active")
    not_before = _parse_time(row.get("not_before"), "key not_before")
    not_after = _parse_time(row.get("not_after"), "key not_after")
    if not (not_before <= published_at <= not_after and not_before <= now <= not_after):
        raise ContractError("attestation key is outside its active window")
    try:
        raw = base64.b64decode(row["public_key_base64"], validate=True)
        public = Ed25519PublicKey.from_public_bytes(raw)
    except (KeyError, ValueError, TypeError) as error:
        raise ContractError("attestation public key is invalid") from error
    return row, public


def _verify_signature(
    public: Ed25519PublicKey, payload: object, signature: object, label: str
) -> None:
    if not isinstance(signature, str):
        raise ContractError(f"{label} signature is missing")
    try:
        public.verify(base64.b64decode(signature, validate=True), canonical(payload))
    except (ValueError, InvalidSignature) as error:
        raise ContractError(f"{label} signature is invalid") from error


def _valid_head_ref(reference: object, day: object, digest: object) -> bool:
    if not isinstance(reference, str):
        return False
    return reference in {f"attestations/{day}/chain_head.json", f"attestations/{day}/revisions/{digest}/chain_head.json"}


def _selected_directory(root: Path, *, verify_datasets: bool = True,
                        fork_order: dict[str, int] | None = None) -> str:
    try:
        from scripts.attestation_sets import selected_directory
    except ModuleNotFoundError:
        from attestation_sets import selected_directory
    return selected_directory(root, verify_datasets=verify_datasets, fork_order=fork_order)


def first_parent_order_from(repository: Path) -> dict[str, int]:
    """Read fork-adjudication order from a real repository for a pseudo-root."""
    try:
        from scripts.attestation_sets import require_first_parent_order
    except ModuleNotFoundError:
        from attestation_sets import require_first_parent_order
    return require_first_parent_order(repository)


def _verify_legacy_plane(
    root: Path,
    index: dict[str, Any],
    head: dict[str, Any],
    public: Ed25519PublicKey,
    registry_row: dict[str, Any],
    *,
    verify_datasets: bool = True,
) -> None:
    payload = head.get("payload")
    links = head.get("dataset_links")
    if (
        head.get("schema") != "datapulse/v1/daily-chain-head-envelope"
        or not isinstance(payload, dict)
        or payload.get("schema") != "datapulse/v1/daily-chain-head"
        or not isinstance(links, list)
    ):
        raise ContractError("legacy daily chain head is invalid")
    previous = payload.get("previous_chain_head")
    if not isinstance(previous, str) or not DIGEST.fullmatch(previous):
        raise ContractError("legacy previous chain head is invalid")
    _verify_signature(public, payload, head.get("signature_base64"), "daily chain head")
    if _digest_bytes(bytes.fromhex(previous) + canonical(payload)) != head.get("chain_head"):
        raise ContractError("daily chain head digest is invalid")
    if payload.get("dataset_count") != len(links):
        raise ContractError("daily chain dataset count is invalid")
    if payload.get("dataset_links_sha256") != _digest_bytes(canonical(links)):
        raise ContractError("daily chain dataset hash is invalid")
    if payload.get("key_id") != registry_row.get("key_id"):
        raise ContractError("daily chain key does not match active key")

    refs = index.get("attestations")
    if (
        index.get("schema") != "datapulse/v1/attestation-index"
        or not isinstance(refs, dict)
        or index.get("date") != payload.get("date")
        or not _valid_head_ref(index.get("chain_head_ref"), payload.get("date"), head.get("chain_head"))
    ):
        raise ContractError("latest attestation index is invalid")
    link_by_id = {
        row.get("dataset_id"): row.get("chain_link")
        for row in links
        if isinstance(row, dict)
    }
    if len(link_by_id) != len(links) or set(refs) != set(link_by_id):
        raise ContractError("attestation index and daily links disagree")
    if not verify_datasets:
        return
    for dataset_id, reference in refs.items():
        if not isinstance(dataset_id, str) or re.fullmatch(r"[A-Za-z0-9_-]+", dataset_id) is None:
            raise ContractError("unsafe dataset attestation identifier")
        expected_ref = index["chain_head_ref"].rsplit("/", 1)[0] + f"/{dataset_id}.json"
        if reference != expected_ref:
            raise ContractError("dataset attestation reference is invalid")
        envelope = _load(root / reference, f"dataset attestation {dataset_id}")
        dataset_payload = envelope.get("payload")
        if (
            envelope.get("schema") != "datapulse/v1/probe-attestation-envelope"
            or not isinstance(dataset_payload, dict)
            or dataset_payload.get("schema") != "datapulse/v1/probe-attestation"
            or dataset_payload.get("dataset_id") != dataset_id
            or dataset_payload.get("previous_chain_head") != previous
            or dataset_payload.get("key_id") != registry_row.get("key_id")
            or dataset_payload.get("signer_pubkey_base64")
            != registry_row.get("public_key_base64")
        ):
            raise ContractError("dataset attestation does not match daily chain")
        _verify_signature(
            public, dataset_payload, envelope.get("signature_base64"), "dataset attestation"
        )
        expected_link = _digest_bytes(bytes.fromhex(previous) + canonical(dataset_payload))
        if envelope.get("chain_link") != expected_link or link_by_id[dataset_id] != expected_link:
            raise ContractError("dataset attestation chain link is invalid")


def _verify_merkle_proof(entry: dict[str, Any]) -> None:
    proof = entry.get("inclusionProof")
    promise = entry.get("inclusionPromise")
    body = entry.get("canonicalizedBody")
    if not isinstance(proof, dict) or not isinstance(promise, dict):
        raise ContractError("Rekor inclusion proof reference is missing")
    if not isinstance(promise.get("signedEntryTimestamp"), str) or not promise["signedEntryTimestamp"]:
        raise ContractError("Rekor signed entry timestamp is missing")
    try:
        leaf_body = base64.b64decode(body, validate=True)
        root_hash = base64.b64decode(proof["rootHash"], validate=True)
        hashes = [base64.b64decode(item, validate=True) for item in proof["hashes"]]
        # Rekor protobuf JSON emits int64s as strings.  Newer bundles put the
        # RFC6962 leaf position in the proof; older v1-shaped bundles only have
        # the entry-level value.  The checkpoint is not validated here; that is
        # unchanged behaviour, so this function proves inclusion only.
        index = _normalise_rekor_integer(
            proof["logIndex"] if "logIndex" in proof else entry["logIndex"]
        )
        tree_size = _normalise_rekor_integer(proof["treeSize"])
    except (KeyError, TypeError, ValueError) as error:
        raise ContractError("Rekor inclusion proof is invalid") from error
    if (
        not leaf_body
        or len(root_hash) != 32
        or any(len(item) != 32 for item in hashes)
        or tree_size <= index
    ):
        raise ContractError("Rekor inclusion proof is invalid")
    current = hashlib.sha256(b"\x00" + leaf_body).digest()
    node_index = index
    last_index = tree_size - 1
    for sibling in hashes:
        if node_index % 2 == 1 or node_index == last_index:
            current = hashlib.sha256(b"\x01" + sibling + current).digest()
            while node_index != 0 and node_index % 2 == 0:
                node_index //= 2
                last_index //= 2
        else:
            current = hashlib.sha256(b"\x01" + current + sibling).digest()
        node_index //= 2
        last_index //= 2
    if last_index != 0 or current != root_hash:
        raise ContractError("Rekor inclusion proof root does not verify")


def _verify_rekor(
    root: Path, metadata: object, expected_digest: str
) -> dict[str, Any] | None:
    if metadata is None:
        return None
    if not isinstance(metadata, dict):
        raise ContractError("Rekor binding metadata is invalid")
    reference_ref = _safe_ref(metadata.get("reference_ref"), "attestations/")
    bundle_ref = _safe_ref(metadata.get("bundle_ref"), "attestations/")
    reference = _load(root / reference_ref, "Rekor reference")
    reference_bundle = reference.get("bundle")
    resolved_reference_bundle = (
        (PurePosixPath(reference_ref).parent / reference_bundle).as_posix()
        if isinstance(reference_bundle, str)
        else None
    )
    if (
        reference.get("schema") != "datapulse/v1/sigstore-rekor-reference"
        or reference.get("artifact") != "health/latest.json"
        or reference.get("artifact_sha256") != expected_digest
        or resolved_reference_bundle != bundle_ref
        or reference.get("run_id") != f"health-{expected_digest}"
    ):
        raise ContractError("Rekor reference does not bind the health digest")
    bundle = _load(root / bundle_ref, "Sigstore bundle")
    digest = _dsse_subject_digest(bundle)
    try:
        entries = bundle["verificationMaterial"]["tlogEntries"]
        entry = entries[0]
        log_id = _normalise_digest(entry["logId"]["keyId"], "Rekor LogID")
    except (KeyError, IndexError, TypeError) as error:
        raise ContractError("Sigstore bundle is incomplete") from error
    if (
        digest != expected_digest.lower()
        or not isinstance(entries, list)
        or len(entries) != 1
    ):
        raise ContractError("Sigstore bundle does not bind the health digest")
    _verify_merkle_proof(entry)
    canonicalized_body = base64.b64decode(entry["canonicalizedBody"], validate=True)
    uuid = hashlib.sha256(canonicalized_body).hexdigest()
    summary = reference.get("rekor")
    try:
        summary_log_index = _normalise_rekor_integer(
            summary.get("log_index") if isinstance(summary, dict) else None
        )
        entry_log_index = _normalise_rekor_integer(entry["logIndex"])
    except (KeyError, ContractError) as error:
        raise ContractError("Rekor proof summary does not match the bundle") from error
    if not isinstance(summary, dict) or {
        **summary,
        "log_index": summary_log_index,
    } != {
        "log_id": log_id,
        "log_index": entry_log_index,
        "uuid": uuid,
        "inclusion_proof": True,
        "signed_entry_timestamp": True,
    }:
        raise ContractError("Rekor proof summary does not match the bundle")
    return summary


def verify_rekor_evidence(
    root: Path, metadata: dict[str, Any], expected_digest: str
) -> dict[str, Any]:
    """Validate proposed Rekor evidence before a generator publishes its references."""
    result = _verify_rekor(root, metadata, expected_digest)
    if result is None:
        raise ContractError("required Rekor proof reference is missing")
    return result


def verify_unbound_legacy_plane(
    root: Path, *, now: datetime | None = None, verify_datasets: bool = True,
    fork_order: dict[str, int] | None = None,
) -> None:
    """Validate legacy L1 evidence before allowing an honestly unattested snapshot."""
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    index = _load(root / "attestations/latest/index.json", "latest attestation index")
    head = _load(root / "attestations/latest/chain_head.json", "latest chain head")
    payload = head.get("payload")
    if not isinstance(payload, dict):
        raise ContractError("legacy daily chain head is invalid")
    registry = _load(
        root / "docs/.well-known/datapulse-probe-keys.json", "probe key registry"
    )
    registry_row, public = _registry_key(
        registry, payload.get("key_id"), current, current
    )
    _verify_legacy_plane(
        root, index, head, public, registry_row, verify_datasets=verify_datasets
    )
    _selected_directory(root, verify_datasets=verify_datasets, fork_order=fork_order)


def health_claim(snapshot: dict[str, Any], content: bytes) -> dict[str, Any]:
    """Derive count, membership, clock and exact-byte identity together."""
    datasets = snapshot.get("datasets")
    if not isinstance(datasets, list) or not datasets:
        raise ContractError("health dataset array is invalid")
    ids = [row.get("dataset_id") for row in datasets if isinstance(row, dict)]
    if len(ids) != len(datasets) or any(not isinstance(item, str) or not item for item in ids):
        raise ContractError("health dataset identifiers are invalid")
    if len(ids) != len(set(ids)):
        raise ContractError("health dataset identifiers are ambiguous")
    return {
        "artifact_ref": "health/latest.json", "artifact_sha256": _digest_bytes(content),
        "dataset_count": len(ids), "dataset_ids_sha256": _digest_bytes(canonical(sorted(ids))),
        "observed_at": snapshot.get("checked_at"),
    }


class ReceiptAbsentError(ContractError):
    """No observation receipt names these snapshot bytes (absent, not invalid)."""


# The receipt writer's documented normalization, stated in every receipt's
# signed ``normalization`` field: the volatile liveness stamp is excluded
# before canonical hashing. Kept inline so this verifier stays self-contained.
_VOLATILE_HEALTH_PARENT = "_trust_summary"
_VOLATILE_HEALTH_KEY = "pipeline_heartbeat_at"


def _normalized_health_digest(snapshot: dict[str, Any]) -> str:
    normalized = dict(snapshot)
    trust_summary = normalized.get(_VOLATILE_HEALTH_PARENT)
    if isinstance(trust_summary, dict):
        trimmed = dict(trust_summary)
        trimmed.pop(_VOLATILE_HEALTH_KEY, None)
        normalized[_VOLATILE_HEALTH_PARENT] = trimmed
    return _digest_bytes(canonical(normalized))


def matching_snapshot_receipt(
    root: Path, content: bytes, now: datetime, *, accept_normalized: bool = False,
) -> dict[str, Any]:
    """Require a signed receipt for these exact bytes.

    accept_normalized also admits the receipt writer's documented normalized
    digest of the same bytes. It is used only for the immutable snapshot whose
    exact digest the Ed25519 binding already signs, so the heartbeat field the
    normalization drops is still covered for that snapshot.
    """
    snapshot = json.loads(content)
    claim = health_claim(snapshot, content)
    digests = {claim['artifact_sha256']}
    if accept_normalized:
        digests.add(_normalized_health_digest(snapshot))
    observed = _parse_time(claim['observed_at'], 'snapshot observation time')
    day = observed.date().isoformat()
    reference = f'observation-receipts/days/{day}.json'
    label = f"snapshot sha256={claim['artifact_sha256']} receipt file={root / reference}"
    try:
        if not (root / reference).is_file():
            raise ReceiptAbsentError('observation receipt day is missing or invalid')
        document = _load(root / reference, 'observation receipt day')
        receipts = document.get('receipts')
        if (document.get('schema') != 'datapulse/v1/observation-day'
                or document.get('cycle_date') != day or not isinstance(receipts, list)):
            raise ContractError('observation receipt day is invalid')
        matches = [r for r in receipts if isinstance(r, dict)
                   and isinstance(r.get('payload'), dict)
                   and r['payload'].get('health_artifact_sha256') in digests
                   and r['payload'].get('cycle_date') == day
                   and r['payload'].get('artifact_path') == 'health/latest.json']
        if not matches:
            raise ReceiptAbsentError('no matching signed observation receipt')
        registry = _load(root / 'docs/.well-known/datapulse-probe-keys.json', 'probe key registry')
        if registry.get('schema') != 'datapulse/v2/probe-key-registry' or not isinstance(registry.get('keys'), list):
            raise ContractError('receipt key registry is invalid')
        # Check every matching entry so a corrupted duplicate cannot hide behind
        # a valid entry. Receipt keys are independent of the daily current_key_id.
        for receipt in matches:
            payload = receipt['payload']
            signed_at = _parse_time(payload.get('observed_at'), 'receipt observation time')
            valid_until = _parse_time(payload.get('valid_until'), 'receipt validity time')
            if (payload.get('schema') != 'datapulse/v1/observation-receipt'
                    or type(payload.get('dataset_count')) is not int
                    or payload['dataset_count'] != claim['dataset_count']
                    or not observed <= signed_at <= now <= valid_until
                    or receipt.get('receipt_id') != _digest_bytes(canonical(payload))):
                raise ContractError('observation receipt count/time/identity is invalid')
            rows = [row for row in registry['keys'] if isinstance(row, dict)
                    and row.get('key_id') == payload.get('key_id')]
            if len(rows) != 1:
                raise ContractError('observation receipt key is missing or ambiguous')
            row = rows[0]
            if (row.get('purpose') != 'observation-receipt-signing'
                    or row.get('status') != 'active' or row.get('compromised_at')
                    or not (_parse_time(row.get('not_before'), 'receipt key not_before')
                            <= signed_at <= now
                            <= _parse_time(row.get('not_after'), 'receipt key not_after'))):
                raise ContractError('observation receipt key purpose/status/window is invalid')
            try:
                public = Ed25519PublicKey.from_public_bytes(base64.b64decode(
                    row['public_key_base64'], validate=True))
            except (KeyError, ValueError, TypeError) as error:
                raise ContractError('observation receipt public key is invalid') from error
            _verify_signature(public, payload, receipt.get('signature_base64'), 'observation receipt')
    except ContractError as error:
        raise type(error)(f'{label}: {error}') from error
    return {'reference': reference, 'receipt_id': matches[-1]['receipt_id'],
            'payload': matches[-1]['payload']}


def verify_contract(
    root: Path,
    *,
    now: datetime | None = None,
    require_rekor: bool = False,
    verify_datasets: bool = True,
    allow_newer_health: bool = False,
    fork_order: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Verify the daily anchor and any independently receipt-covered newer health.

    fork_order is first-parent order computed in the real repository. It only
    adjudicates accepted fork pairs; every byte, digest and signature check
    still reads root. None reads the order from Git history at root itself.
    """
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    health_path = root / "health/latest.json"
    health = _load(health_path, "health snapshot")
    index = _load(root / "attestations/latest/index.json", "latest attestation index")
    head = _load(root / "attestations/latest/chain_head.json", "latest chain head")
    binding = _load(root / "attestations/latest/binding.json", "latest binding")
    payload = binding.get("payload")
    if (
        binding.get("schema") != "datapulse/v1/attestation-binding-envelope"
        or not isinstance(payload, dict)
        or payload.get("schema") != "datapulse/v1/attestation-binding"
    ):
        raise ContractError("attestation binding schema is invalid")
    published_at = _parse_time(payload.get("published_at"), "binding publication time")
    health_binding = payload.get("health")
    ed25519 = payload.get("ed25519")
    freshness = payload.get("freshness")
    if not isinstance(health_binding, dict) or not isinstance(ed25519, dict) or not isinstance(freshness, dict):
        raise ContractError("attestation binding payload is incomplete")
    max_age = freshness.get("max_age_seconds")
    if isinstance(max_age, bool) or not isinstance(max_age, int) or max_age <= 0:
        raise ContractError("served freshness contract is invalid")
    registry = _load(
        root / "docs/.well-known/datapulse-probe-keys.json", "probe key registry"
    )
    registry_row, public = _registry_key(
        registry, ed25519.get("key_id"), published_at, current
    )
    _verify_signature(public, payload, binding.get("signature_base64"), "binding")
    if (
        ed25519.get("key_status") != "active"
        or ed25519.get("chain_head") != head.get("chain_head")
        or ed25519.get("chain_head_ref")
        != index.get("chain_head_ref")
        or payload.get("date") != index.get("date")
    ):
        raise ContractError("Ed25519 binding does not match the latest daily head")
    _verify_legacy_plane(
        root, index, head, public, registry_row, verify_datasets=verify_datasets
    )

    selected_directory = _selected_directory(
        root, verify_datasets=verify_datasets, fork_order=fork_order)

    observed_at = _parse_time(health_binding.get("observed_at"), "health observation time")
    if current < published_at or current < observed_at:
        raise ContractError("attestation timestamps are in the future")
    age_seconds = max(
        (current - published_at).total_seconds(),
        (current - observed_at).total_seconds(),
    )
    if age_seconds > max_age:
        raise ContractError("served attestation is stale")

    served_bytes = health_path.read_bytes()
    expected_health = health_claim(health, served_bytes)
    receipt = None
    bound_receipt = None
    served_newer = False
    served_age_seconds = None
    if health_binding != expected_health:
        mismatch = "health digest/count/time binding does not match served health"
        raw_path = root / selected_directory / "health.json"
        compressed_path = root / selected_directory / "health.json.gz"
        if raw_path.is_file() == compressed_path.is_file():
            raise ContractError(mismatch)
        from scripts.attestation_sets import snapshot_content

        signed_bytes = snapshot_content(compressed_path if compressed_path.is_file() else raw_path)
        try:
            signed_document = json.loads(signed_bytes)
        except (UnicodeError, json.JSONDecodeError) as error:
            raise ContractError("signed health snapshot is invalid") from error
        if not isinstance(signed_document, dict):
            raise ContractError("signed health snapshot must be an object")
        signed_health = health_claim(signed_document, signed_bytes)
        if (
            health_binding != signed_health
            or expected_health["dataset_count"] != signed_health["dataset_count"]
            or expected_health["dataset_ids_sha256"] != signed_health["dataset_ids_sha256"]
            or _parse_time(expected_health["observed_at"], "health observation time")
            <= observed_at
        ):
            raise ContractError(mismatch)
        # The authoritative target is the immutable revision snapshot the
        # binding pins: its digest/count/membership/time are checked above and
        # its own receipt is checked here, never the mutable served bytes, so a
        # publisher that has advanced the file past the last receipt cannot
        # break an intact chain. A present receipt that fails any check fails
        # closed. Newer served bytes may still carry their own exact-byte
        # receipt (reported as observation_receipt); one of the two must exist.
        # allow_newer_health bypasses nothing.
        served_newer = True
        bound_absent = None
        try:
            bound_receipt = matching_snapshot_receipt(
                root, signed_bytes, current, accept_normalized=True)
        except ReceiptAbsentError as error:
            bound_absent = error
        try:
            receipt = matching_snapshot_receipt(root, served_bytes, current)
        except ReceiptAbsentError:
            if bound_absent is not None:
                raise bound_absent from None
        snapshot_observed = _parse_time(expected_health['observed_at'], 'snapshot observation time')
        served_age_seconds = (current - snapshot_observed).total_seconds()
        age_seconds = max(age_seconds, served_age_seconds)
        if snapshot_observed > current or age_seconds > max_age:
            raise ContractError('served snapshot is stale or in the future')

    rekor = _verify_rekor(root, binding.get("rekor"), health_binding["artifact_sha256"])
    if require_rekor and rekor is None:
        raise ContractError("required Rekor proof reference is missing")
    claims = {
        "artifact_signed": rekor is not None,
        "rekor_witnessed": rekor is not None,
        "source_truth_verified": False,
    }
    if binding.get("claims") != claims:
        raise ContractError("published trust claims do not match verified evidence")
    # The daily Ed25519/Rekor evidence covers the bound bytes only. Newer
    # served health must never inherit that claim for a different digest.
    served_claims = claims if not served_newer else {
        "artifact_signed": False, "rekor_witnessed": False, "source_truth_verified": False,
    }
    return {
        "schema": "datapulse/v1/attestation-verification-result",
        "claims": served_claims,
        "freshness": {
            "status": "current",
            "age_seconds": int(age_seconds),
            "max_age_seconds": max_age,
        },
        "served_newer_than_binding": served_newer,
        "served_age_seconds": int(served_age_seconds) if served_newer else None,
        "health": expected_health,
        "daily_anchor": {"health": health_binding, "ed25519": ed25519,
                         "published_at": payload['published_at'], "claims": claims, "rekor": rekor},
        "observation_receipt": receipt,
        "bound_snapshot_receipt": bound_receipt,
        "ed25519": ed25519,
        "rekor": rekor if not served_newer else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--now")
    parser.add_argument("--require-rekor", action="store_true")
    parser.add_argument("--allow-unattested-health", action="store_true")
    parser.add_argument("--head-only", action="store_true")
    parser.add_argument(
        "--first-parent-order-repo", type=Path,
        help="real Git repository whose HEAD first-parent order adjudicates accepted "
             "fork pairs when --root is a pseudo-root without Git history")
    args = parser.parse_args()
    now = _parse_time(args.now, "verification time") if args.now else None
    fork_order = None
    try:
        if args.first_parent_order_repo is not None:
            fork_order = first_parent_order_from(args.first_parent_order_repo)
        result = verify_contract(
            args.root,
            now=now,
            require_rekor=args.require_rekor,
            verify_datasets=not args.head_only,
            allow_newer_health=args.require_rekor,
            fork_order=fork_order,
        )
    except ContractError as error:
        allowed_reasons = {
            "latest binding is missing or invalid",
            "served attestation is stale",
            "health digest/count/time binding does not match served health",
        }
        if args.allow_unattested_health and str(error) in allowed_reasons:
            if str(error) == "latest binding is missing or invalid":
                try:
                    verify_unbound_legacy_plane(
                        args.root, now=now, verify_datasets=not args.head_only,
                        fork_order=fork_order,
                    )
                except ContractError as legacy_error:
                    print(f"verify_attestation_binding.py: {legacy_error}")
                    return 1
            result = {
                "schema": "datapulse/v1/attestation-verification-result",
                "claims": {
                    "artifact_signed": False,
                    "rekor_witnessed": False,
                    "source_truth_verified": False,
                },
                "freshness": {"status": "unattested"},
                "reason": str(error),
            }
            print(json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
            return 0
        print(f"verify_attestation_binding.py: {error}")
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
