from __future__ import annotations

import base64
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

from scripts import gen_attestations as ga
from scripts.gen_sigstore_bundle import generate_statement, statement_bytes


def write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) + "\n")


def fixture_root(tmp_path: Path) -> tuple[Path, Path]:
    private = Ed25519PrivateKey.generate()
    raw = private.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    pub = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    key_id = "ed25519-test"
    key = tmp_path / "private.json"
    write(key, {"key_id": key_id, "private_key_base64": base64.b64encode(raw).decode(), "public_key_base64": base64.b64encode(pub).decode()})
    write(tmp_path / "docs/.well-known/datapulse-probe-keys.json", {"schema":"datapulse/v2/probe-key-registry", "current_key_id":key_id, "keys":[{"key_id":key_id,"purpose":"attestation-chain-signing","public_key_base64":base64.b64encode(pub).decode(),"not_before":"2026-01-01T00:00:00Z","not_after":"2027-01-01T00:00:00Z","status":"active"}]})
    write(tmp_path / "datapulse.json", {"datasets":[{"id":"sample","name":"Sample","source":"Agency","url":"https://example.test/data","refresh_frequency":"daily","methodology_version":1}]})
    write(tmp_path / "health/latest.json", {"schema":"datapulse/v0.4/dataset-health","checked_at":"2026-08-15T00:00:00Z","_trust_summary":{},"datasets":[{"dataset_id":"sample","last_checked":"2026-08-15T00:00:00Z","request_url":"https://example.test/data","access_dependency":"direct","status":"fresh","staleness_days":0,"first_row_hash":"shape-v1:"+"a"*64}]})
    write(tmp_path / "health/trends.json", {"datasets":[{"dataset_id":"sample","publish_on_time_pct":100,"trend":"stable"}]})
    write(tmp_path / "health/drift.json", {"datasets":[{"dataset_id":"sample","verdict":"stable"}]})
    write(tmp_path / "health/reconciliation.json", {"groups":[]})
    (tmp_path / "health/history.jsonl").write_text(json.dumps({"dataset_id":"sample","observed_at":"2026-08-15T00:00:00Z"})+"\n")
    write(tmp_path / ".attestations/chain_head.json", {"schema":"datapulse/v1/daily-chain-head-envelope","chain_head":"b" * 64,"payload":{"dataset_count":1}})
    return tmp_path, key


def immutable_directory(root: Path, day: str = "2026-08-15") -> Path:
    """Locate the first accepted set for a day without assuming a date alias."""
    index = ga.load(root / "attestations/chain-index.json")
    return root / Path(index["heads"][index["days"][day][0]]).parent

def fixture_rekor_reference(root: Path, name: str) -> Path:
    """Write deterministic Rekor evidence bound to the fixture health bytes."""
    digest = hashlib.sha256((root / "health/latest.json").read_bytes()).hexdigest()
    directory = root / "attestations" / name
    bundle_path = directory / "bundle.json"
    canonicalized_body = base64.b64encode(b"fixture Rekor body").decode("ascii")
    leaf_hash = hashlib.sha256(b"\x00" + base64.b64decode(canonicalized_body)).digest()
    write(
        bundle_path,
        {
            "mediaType": "application/vnd.dev.sigstore.bundle.v0.3+json",
            "dsseEnvelope": {
                "payloadType": "application/vnd.in-toto+json",
                "payload": base64.b64encode(statement_bytes(generate_statement(
                    root / "health/latest.json",
                    root / "datapulse.json",
                    root / ".attestations/chain_head.json",
                    "c" * 40,
                ))).decode("ascii"),
                "signatures": [{"sig": base64.b64encode(b"fixture signature").decode("ascii")}],
            },
            "verificationMaterial": {
                "tlogEntries": [
                    {
                        "logId": {
                            "keyId": base64.b64encode(bytes.fromhex("a" * 64)).decode("ascii")
                        },
                        "logIndex": 0,
                        "canonicalizedBody": canonicalized_body,
                        "inclusionProof": {
                            "rootHash": base64.b64encode(leaf_hash).decode("ascii"),
                            "hashes": [],
                            "treeSize": 1,
                        },
                        "inclusionPromise": {"signedEntryTimestamp": "fixture-set"},
                    }
                ]
            },
        },
    )
    reference_path = directory / "reference.json"
    write(
        reference_path,
        {
            "schema": "datapulse/v1/sigstore-rekor-reference",
            "artifact": "health/latest.json",
            "artifact_sha256": digest,
            "bundle": "bundle.json",
            "run_id": f"health-{digest}",
            "rekor": {
                "log_id": "a" * 64,
                "log_index": 0,
                "uuid": hashlib.sha256(base64.b64decode(canonicalized_body)).hexdigest(),
                "inclusion_proof": True,
                "signed_entry_timestamp": True,
            },
        },
    )
    return reference_path


def fixture_root_with_rekor(tmp_path: Path) -> tuple[Path, Path, Path]:
    root, key = fixture_root(tmp_path)
    return root, key, fixture_rekor_reference(root, "rekor-fixture")


def test_generator_signs_daily_digest_and_chain(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    env = json.loads((immutable_directory(root) / "sample.json").read_text())
    payload = env["payload"]
    Ed25519PublicKey.from_public_bytes(base64.b64decode(payload["signer_pubkey_base64"])).verify(base64.b64decode(env["signature_base64"]), ga.canonical(payload))
    assert env["chain_link"] == ga.sha(bytes.fromhex(payload["previous_chain_head"])+ga.canonical(payload))
    assert payload["probe_count_24h"] == 1 and payload["content_fingerprint"]["scope"] == "first-row-or-headers"


@pytest.mark.parametrize("shape", ["absent", "zero_sized"])
def test_missing_probe_history_publishes_null_counts(tmp_path: Path, shape: str):
    root, key = fixture_root(tmp_path)
    history = root / "health/history.jsonl"
    if shape == "absent":
        history.unlink()
    else:
        history.write_bytes(b"")
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    payload = json.loads((immutable_directory(root) / "sample.json").read_text())["payload"]
    assert "probe_count_14d" in payload and "probe_count_24h" in payload
    assert payload["probe_count_14d"] is None
    assert payload["probe_count_24h"] is None


def test_present_history_without_window_rows_publishes_real_zero(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    (root / "health/history.jsonl").write_text(
        json.dumps({"dataset_id": "sample", "observed_at": "2026-07-01T00:00:00Z"}) + "\n"
    )
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    payload = json.loads((immutable_directory(root) / "sample.json").read_text())["payload"]
    assert isinstance(payload["probe_count_14d"], int)
    assert isinstance(payload["probe_count_24h"], int)
    assert payload["probe_count_14d"] == 0
    assert payload["probe_count_24h"] == 0


def write_probe_counts(
    root: Path,
    generated_at: str,
    counts: dict | None = None,
    *,
    schema: str = "datapulse/v1/probe-counts",
) -> Path:
    path = root / "health/probe_counts.json"
    write(
        path,
        {
            "schema": schema,
            "generated_at": generated_at,
            "window_days": 14,
            "counts": counts or {},
        },
    )
    return path


def test_probe_counts_artifact_fresh_publishes_artifact_counts(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    write_probe_counts(root, "2026-08-15T00:00:00Z", {"sample": {"d1": 7, "d14": 88}})

    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))

    payload = json.loads((immutable_directory(root) / "sample.json").read_text())["payload"]
    assert payload["probe_count_14d"] == 88
    assert payload["probe_count_24h"] == 7


def test_probe_counts_artifact_absent_publishes_null(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    # The release workflow reaches neither the raw history nor the artifact, so
    # an absent artifact with no reachable fallback stays an honest null.
    (root / "health/history.jsonl").unlink()

    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))

    payload = json.loads((immutable_directory(root) / "sample.json").read_text())["payload"]
    assert "probe_count_14d" in payload and "probe_count_24h" in payload
    assert payload["probe_count_14d"] is None
    assert payload["probe_count_24h"] is None


def test_probe_counts_artifact_stale_publishes_null(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    write_probe_counts(root, "2026-08-12T01:00:00Z", {"sample": {"d1": 7, "d14": 88}})

    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))

    payload = json.loads((immutable_directory(root) / "sample.json").read_text())["payload"]
    assert payload["probe_count_14d"] is None
    assert payload["probe_count_24h"] is None


@pytest.mark.parametrize("kind", ["unparseable", "wrong-schema"])
def test_probe_counts_artifact_invalid_publishes_null(tmp_path: Path, kind: str):
    root, key = fixture_root(tmp_path)
    if kind == "unparseable":
        (root / "health/probe_counts.json").write_text("{not json", encoding="utf-8")
    else:
        write_probe_counts(
            root,
            "2026-08-15T00:00:00Z",
            {"sample": {"d1": 7, "d14": 88}},
            schema="datapulse/v1/not-probe-counts",
        )

    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))

    assert (immutable_directory(root) / "sample.json").is_file()
    payload = json.loads((immutable_directory(root) / "sample.json").read_text())["payload"]
    assert payload["probe_count_14d"] is None
    assert payload["probe_count_24h"] is None


def test_probe_counts_artifact_missing_dataset_publishes_null(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    write_probe_counts(root, "2026-08-15T00:00:00Z", {"other": {"d1": 3, "d14": 9}})

    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))

    payload = json.loads((immutable_directory(root) / "sample.json").read_text())["payload"]
    assert payload["probe_count_14d"] is None
    assert payload["probe_count_24h"] is None
    assert (root / "attestations/latest/scores.json").is_file()


def test_probe_counts_artifact_null_window_keeps_other_window(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    write_probe_counts(root, "2026-08-15T00:00:00Z", {"sample": {"d1": 4, "d14": None}})

    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))

    payload = json.loads((immutable_directory(root) / "sample.json").read_text())["payload"]
    assert payload["probe_count_14d"] is None
    assert payload["probe_count_24h"] == 4


def test_signed_manifest_url_tamper_invalidates_signature(tmp_path: Path):
    root, key = fixture_root(tmp_path); ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    env = json.loads((immutable_directory(root) / "sample.json").read_text()); env["payload"]["source_url"] = "https://attacker.test/data"
    with pytest.raises(InvalidSignature):
        Ed25519PublicKey.from_public_bytes(base64.b64decode(env["payload"]["signer_pubkey_base64"])).verify(base64.b64decode(env["signature_base64"]), ga.canonical(env["payload"]))


def test_second_day_links_to_first_day(tmp_path: Path):
    root, key = fixture_root(tmp_path); ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc)); first = json.loads((root / "attestations/latest/chain_head.json").read_text())["chain_head"]
    ga.generate(root, key, datetime(2026, 8, 16, 1, tzinfo=timezone.utc)); second = json.loads((root / "attestations/latest/chain_head.json").read_text())
    assert second["payload"]["previous_chain_head"] == first and second["chain_head"] != first


def test_reuse_path_refreshes_manifest(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    manifest = json.loads((root / "datapulse.json").read_text())
    manifest["datasets"].append({"id": "sample-two", "name": "Sample Two", "source": "Agency", "url": "https://example.test/data-two", "refresh_frequency": "daily", "methodology_version": 1})
    write(root / "datapulse.json", manifest)
    health = json.loads((root / "health/latest.json").read_text())
    health["datasets"].append({**health["datasets"][0], "dataset_id": "sample-two"})
    write(root / "health/latest.json", health)
    day = "2026-08-15"
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    # Reproduce the defect's shape: the manifest froze on an older day while
    # the dated set on disk (and its derived latest view) moved on.
    stale = json.loads((root / "datapulse.json").read_text())
    for entry in stale["datasets"]:
        entry["attestation_ref"] = f"attestations/2026-07-20/{entry['id']}.json"
    write(root / "datapulse.json", stale)
    shutil.rmtree(root / "attestations/latest")
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    refreshed = json.loads((root / "datapulse.json").read_text())
    assert refreshed["datasets"]
    assert all(entry["attestation_ref"] == immutable_directory(root, day).relative_to(root).as_posix() + f"/{entry['id']}.json" for entry in refreshed["datasets"])
    assert json.loads((root / "attestations/latest/index.json").read_text())["date"] == day


def _break_dated_set(root: Path, kind: str) -> None:
    dated = immutable_directory(root)
    if kind == "incomplete":
        (dated / "scores.json").unlink()
    elif kind == "mismatched":
        binding = json.loads((dated / "binding.json").read_text())
        binding["payload"]["ed25519"]["chain_head"] = "f" * 64
        write(dated / "binding.json", binding)
    elif kind == "unsigned":
        binding = json.loads((dated / "binding.json").read_text())
        binding["signature_base64"] = base64.b64encode(b"not-a-signature").decode()
        write(dated / "binding.json", binding)
    elif kind == "ambiguous":
        chain = json.loads((root / "attestations/chain-index.json").read_text())
        chain["heads"]["f" * 64] = "attestations/2026-08-15/chain_head.json"
        write(root / "attestations/chain-index.json", chain)
    else:
        raise AssertionError(kind)


@pytest.mark.parametrize("kind", ["incomplete", "mismatched", "unsigned", "ambiguous"])
def test_reuse_path_refuses_broken_dated_set(tmp_path: Path, kind: str):
    root, key = fixture_root(tmp_path)
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    _break_dated_set(root, kind)
    with pytest.raises(ValueError, match="corrupt or inconsistent"):
        ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))


def test_build_path_writes_manifest_refs_without_preexisting_set(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    assert not (root / "attestations/2026-08-15").exists()
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    manifest = json.loads((root / "datapulse.json").read_text())
    assert all(entry["attestation_ref"] == immutable_directory(root).relative_to(root).as_posix() + f"/{entry['id']}.json" for entry in manifest["datasets"])
    assert (immutable_directory(root) / "binding.json").is_file()
    dated = json.loads((immutable_directory(root) / "index.json").read_text())
    assert dated["attestations"] == {entry["id"]: entry["attestation_ref"] for entry in manifest["datasets"]}


def test_browser_digest_does_not_invent_receipt(tmp_path: Path):
    root, key = fixture_root(tmp_path); health = json.loads((root / "health/latest.json").read_text()); health["datasets"][0].update(access_dependency="browser", first_row_hash=None); write(root / "health/latest.json", health)
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc)); payload = json.loads((immutable_directory(root) / "sample.json").read_text())["payload"]
    assert payload["content_fingerprint"] is None and payload["browser_receipt"]["available"] is False


def load_score_inputs(root: Path) -> tuple[dict, dict, dict, dict, dict]:
    return ga.load_score_inputs(root)


def test_component_keys_and_not_applicable_are_explicit(tmp_path: Path):
    root, key = fixture_root(tmp_path); ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc)); row = json.loads((root / "attestations/latest/scores.json").read_text())["datasets"][0]
    assert row["components"] == {"freshness":100,"reliability":100,"trend":75,"drift":100,"cross_source_agreement":50}
    assert row["component_availability"].keys() == row["components"].keys()
    assert row["component_availability"]["cross_source_agreement"] == {"available":False,"reason":"not_applicable"}
    assert row["score"] == 94.4


def test_measured_neutral_reliability_counts(tmp_path: Path):
    root, _ = fixture_root(tmp_path); trends = json.loads((root / "health/trends.json").read_text())
    trends["datasets"][0]["publish_on_time_pct"] = 50; write(root / "health/trends.json", trends)
    row = ga.score_rows(*load_score_inputs(root), "2026-08-15T01:00:00Z")["datasets"][0]
    assert row["component_availability"]["reliability"] == {"available":True,"reason":"measured"}
    assert row["score"] == 77.8


def test_measured_neutral_reconciliation_counts(tmp_path: Path):
    root, _ = fixture_root(tmp_path)
    write(root / "health/reconciliation.json", {"groups":[{"verdict":"different_granularity","members":[{"id":"sample"}]}]})
    row = ga.score_rows(*load_score_inputs(root), "2026-08-15T01:00:00Z")["datasets"][0]
    assert row["components"]["cross_source_agreement"] == 50
    assert row["component_availability"]["cross_source_agreement"] == {"available":True,"reason":"measured"}


@pytest.mark.parametrize(("artifact", "field"), [("trends", "trend"), ("drift", "verdict")])
def test_insufficient_history_is_excluded(tmp_path: Path, artifact: str, field: str):
    root, _ = fixture_root(tmp_path); path = root / f"health/{artifact}.json"; doc = json.loads(path.read_text())
    doc["datasets"][0][field] = "insufficient_data"; write(path, doc)
    row = ga.score_rows(*load_score_inputs(root), "2026-08-15T01:00:00Z")["datasets"][0]
    component = "trend" if artifact == "trends" else "drift"
    assert row["component_availability"][component] == {"available":False,"reason":"insufficient_history"}


def test_missing_record_is_explicit(tmp_path: Path):
    root, _ = fixture_root(tmp_path); trends = json.loads((root / "health/trends.json").read_text())
    trends["datasets"][0]["publish_on_time_pct"] = None; write(root / "health/trends.json", trends)
    row = ga.score_rows(*load_score_inputs(root), "2026-08-15T01:00:00Z")["datasets"][0]
    assert row["component_availability"]["reliability"] == {"available":False,"reason":"missing_record"}


@pytest.mark.parametrize("status", ["browser-dependent", "unknown", "unknown-freshness", "reference", "discontinued"])
def test_classified_freshness_counts(tmp_path: Path, status: str):
    root, _ = fixture_root(tmp_path); health = json.loads((root / "health/latest.json").read_text())
    health["datasets"][0]["status"] = status; write(root / "health/latest.json", health)
    row = ga.score_rows(*load_score_inputs(root), "2026-08-15T01:00:00Z")["datasets"][0]
    assert row["component_availability"]["freshness"] == {"available":True,"reason":"classified"}


def test_unknown_status_is_excluded_and_visible(tmp_path: Path):
    root, _ = fixture_root(tmp_path); health = json.loads((root / "health/latest.json").read_text())
    health["datasets"][0]["status"] = "future-status"; write(root / "health/latest.json", health)
    row = ga.score_rows(*load_score_inputs(root), "2026-08-15T01:00:00Z")["datasets"][0]
    assert row["component_availability"]["freshness"] == {"available":False,"reason":"unknown_status"}


def test_reference_status_caps_freshness_at_90(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    health = json.loads((root / "health/latest.json").read_text())
    health["datasets"][0]["status"] = "reference"
    write(root / "health/latest.json", health)
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    row = json.loads((root / "attestations/latest/scores.json").read_text())["datasets"][0]
    assert row["components"]["freshness"] == 90


def test_stale_status_remains_low_when_missing_components_are_removed(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    health = json.loads((root / "health/latest.json").read_text())
    health["datasets"][0].update(status="stale", staleness_days=365)
    write(root / "health/latest.json", health)
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    row = json.loads((root / "attestations/latest/scores.json").read_text())["datasets"][0]
    assert row["score"] == 30.0


def test_score_floor_avoids_absolute_zero_from_a_single_component(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    health = json.loads((root / "health/latest.json").read_text())
    health["datasets"][0]["status"] = "unreachable"
    write(root / "health/latest.json", health)
    write(root / "health/trends.json", {"datasets": []})
    write(root / "health/drift.json", {"datasets": []})
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    row = json.loads((root / "attestations/latest/scores.json").read_text())["datasets"][0]
    assert row["score"] == 25.0


def test_methodology_version_is_bumped_everywhere(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    scores = json.loads((root / "attestations/latest/scores.json").read_text())
    manifest = json.loads((root / "datapulse.json").read_text())
    assert scores["methodology_version"] == 3
    assert all(row["methodology_version"] == 3 for row in scores["datasets"])
    assert all(entry["methodology_version"] == 3 for entry in manifest["datasets"])


def test_canonical_json_is_utf8_sorted_and_compact() -> None:
    assert ga.canonical({"é": "✓", "a": 1}) == b'{"a":1,"\xc3\xa9":"\xe2\x9c\x93"}'


def test_missing_shape_fingerprint_is_null(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    health = json.loads((root / "health/latest.json").read_text()); health["datasets"][0].pop("first_row_hash")
    write(root / "health/latest.json", health)
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    payload = json.loads((immutable_directory(root) / "sample.json").read_text())["payload"]
    assert payload["content_fingerprint"] is None


def test_key_registry_rejects_expired_signer(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    registry = json.loads((root / "docs/.well-known/datapulse-probe-keys.json").read_text()); registry["keys"][0]["not_after"] = "2026-08-01T00:00:00Z"
    write(root / "docs/.well-known/datapulse-probe-keys.json", registry)
    with pytest.raises(ValueError, match="not active"):
        ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))


def test_key_registry_rejects_non_attestation_signer(tmp_path: Path):
    root, key = fixture_root(tmp_path)
    registry_path = root / "docs/.well-known/datapulse-probe-keys.json"
    registry = json.loads(registry_path.read_text())
    registry["keys"][0]["purpose"] = "observation-receipt-signing"
    write(registry_path, registry)
    with pytest.raises(ValueError, match="not active"):
        ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))


def test_init_key_refuses_overwrite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    path = tmp_path / "key.json"; path.write_text("{}")
    monkeypatch.setattr("sys.argv", ["init_keys.py", "--private-key", str(path), "--registry", str(tmp_path / "registry.json"), "--purpose", "attestation-chain-signing"])
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        __import__("scripts.init_keys", fromlist=["main"]).main()


def ledger_bytes(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in (root / "attestations").rglob("*.json") if "/latest/" not in str(p) and p.name != "chain-index.json"}


def test_same_day_418_to_425_append_and_next_day(tmp_path: Path) -> None:
    from scripts.verify_attestation_binding import verify_contract
    from scripts.verify_chain_linearity import verify_chain_linearity
    root, key = fixture_root(tmp_path)
    manifest, health = ga.load(root / "datapulse.json"), ga.load(root / "health/latest.json")
    template, probe = manifest["datasets"][0], health["datasets"][0]
    for count, hour in [(418, 1), (425, 2)]:
        manifest["datasets"] = [{**template, "id": f"sample-{n}"} for n in range(count)]
        health["datasets"] = [{**probe, "dataset_id": f"sample-{n}"} for n in range(count)]
        write(root / "datapulse.json", manifest)
        write(root / "health/latest.json", health)
        ga.generate(root, key, datetime(2026, 8, 15, hour, tzinfo=timezone.utc))
        if count == 418:
            old = ledger_bytes(root)
            parent = ga.load(root / "attestations/latest/chain_head.json")["chain_head"]
    child = ga.load(root / "attestations/latest/chain_head.json")
    assert child["payload"]["previous_chain_head"] == parent
    assert child["payload"]["dataset_count"] == 425
    assert all((root / path).read_bytes() == value for path, value in old.items())
    index = ga.load(root / "attestations/latest/index.json")
    assert f"/revisions/{child['chain_head']}/" in index["chain_head_ref"]
    verify_contract(root, now=datetime(2026, 8, 15, 2, tzinfo=timezone.utc))
    assert verify_chain_linearity(root).chain_head == child["chain_head"]
    accepted = {p.relative_to(root): p.read_bytes() for p in (root / "attestations").rglob("*.json")}
    ga.generate(root, key, datetime(2026, 8, 15, 3, tzinfo=timezone.utc))
    assert all((root / p).read_bytes() == value for p, value in accepted.items())
    ga.generate(root, key, datetime(2026, 8, 16, 1, tzinfo=timezone.utc))
    assert ga.load(root / "attestations/latest/chain_head.json")["payload"]["previous_chain_head"] == child["chain_head"]


@pytest.mark.parametrize("change", ["health", "url", "ids"])
def test_equal_count_corrections_append(tmp_path: Path, change: str) -> None:
    root, key = fixture_root(tmp_path)
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    before = ledger_bytes(root)
    parent = ga.load(root / "attestations/latest/chain_head.json")["chain_head"]
    manifest, health = ga.load(root / "datapulse.json"), ga.load(root / "health/latest.json")
    if change == "health":
        health["datasets"][0]["status"] = "degraded"
    elif change == "url":
        manifest["datasets"][0]["url"] = "https://example.test/corrected"
    else:
        manifest["datasets"][0]["id"] = "replacement"
        health["datasets"][0]["dataset_id"] = "replacement"
    write(root / "datapulse.json", manifest)
    write(root / "health/latest.json", health)
    ga.generate(root, key, datetime(2026, 8, 15, 2, tzinfo=timezone.utc))
    assert ga.load(root / "attestations/latest/chain_head.json")["payload"]["previous_chain_head"] == parent
    assert all((root / path).read_bytes() == value for path, value in before.items())


def test_signing_failure_does_not_move_projections(tmp_path: Path) -> None:
    root, key = fixture_root(tmp_path)
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    before = {p.relative_to(root): p.read_bytes() for p in (root / "attestations").rglob("*.json")}
    health = ga.load(root / "health/latest.json")
    health["datasets"][0]["status"] = "degraded"
    write(root / "health/latest.json", health)
    write(key, {})
    with pytest.raises(ValueError):
        ga.generate(root, key, datetime(2026, 8, 15, 2, tzinfo=timezone.utc))
    assert all((root / p).read_bytes() == value for p, value in before.items())


@pytest.mark.parametrize("corruption", ["selector", "parent", "sequence", "days", "projection"])
def test_revision_discovery_rejects_tampering(tmp_path: Path, corruption: str) -> None:
    from scripts.verify_chain_linearity import ChainLinearityError, verify_chain_linearity
    root, key = fixture_root(tmp_path)
    ga.generate(root, key, datetime(2026, 8, 15, 1, tzinfo=timezone.utc))
    parent = ga.load(root / "attestations/latest/chain_head.json")["chain_head"]
    health = ga.load(root / "health/latest.json")
    health["datasets"][0]["status"] = "degraded"
    write(root / "health/latest.json", health)
    ga.generate(root, key, datetime(2026, 8, 15, 2, tzinfo=timezone.utc))
    discovery = ga.load(root / "attestations/chain-index.json")
    current = discovery["current_head"]
    if corruption == "selector":
        discovery["current_head"] = parent
    elif corruption == "parent":
        discovery["envelopes"][current]["parent_head"] = "f" * 64
    elif corruption == "sequence":
        discovery["envelopes"][current]["sequence"] = 3
    elif corruption == "days":
        discovery["days"]["2026-08-15"].reverse()
    else:
        write(root / "attestations/latest/scores.json", {})
    write(root / "attestations/chain-index.json", discovery)
    if corruption == "projection":
        # Linearity resolves signed sets; publication still rejects stale outputs.
        from scripts.attestation_sets import selected_directory
        from scripts.verify_attestation_binding import ContractError
        assert verify_chain_linearity(root).chain_head == current
        with pytest.raises(ContractError):
            selected_directory(root)
    else:
        with pytest.raises(ChainLinearityError):
            verify_chain_linearity(root)
