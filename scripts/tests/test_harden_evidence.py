#!/usr/bin/env python3
"""Independent boundary, transport, signature and mutation controls for HARDEN-001."""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import sys
import threading
import time
from dataclasses import replace
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterator

import pytest
import requests
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from scripts import health_policy, observation_capture, observation_normalize
from scripts import observation_pilot as pilot
from scripts import observation_receipt as signer
from scripts import observation_verify as verifier
from scripts import probe_arcgis, verify_external
from scripts.gen_per_dataset_receipt import generate_receipts
from scripts.publication_freshness_gate import deployment_age_verdict
from scripts.tests.test_gen_per_dataset_receipt import _inputs
from scripts.tests.test_verify_per_dataset_receipt import IDENTITY, ISSUER, _bundle

ROOT = Path(__file__).resolve().parents[2]
NOW = "2026-12-31T00:00:00Z"


def classify(tmp_path: Path, row: dict, *, carried: bool = False, **entry: object) -> dict:
    source = (ROOT / "scripts/check.sh").read_text().split("build_health_snapshot() {", 1)[1]
    program = source.split("\n  '\n", 1)[1].split("\n  ' \"$results_file\"", 1)[0]
    probe = {"dataset_id": "fixture", "http_status": 200, "status": "fresh", **row}
    manifest = {"datasets": [{"id": "fixture", "refresh_frequency": "daily", **entry}]}
    previous = {"datasets": [probe] if carried else []}
    for name, value in (("manifest", manifest), ("previous", previous)):
        (tmp_path / name).write_text(json.dumps(value))
    result = subprocess.run([
        "jq", "-s", "--slurpfile", "manifest", str(tmp_path / "manifest"),
        "--slurpfile", "previous", str(tmp_path / "previous"), "--arg", "schema", "test",
        "--arg", "checked_at", NOW, "--argjson", "checked_epoch", "1798675200",
        "--argjson", "due_mode", json.dumps(carried), program,
    ], input="" if carried else json.dumps(probe), capture_output=True, text=True, check=True)
    assert not result.stderr
    [output] = json.loads(result.stdout)["datasets"]
    return output


@pytest.mark.parametrize("stamp,expected", [
    (NOW, None), ("2026-12-31T08:00:00+08:00", None),
    ("2026-12-31T00:00:00.000001Z", "future-last-modified"),
    ("2027-01-01T00:00:00Z", "future-last-modified"),
    ("2026-12-30T23:00:01-01:00", "future-last-modified"),
    ("2026-02-30T00:00:00Z", "invalid-last-modified"),
    ("2026-12-30", "invalid-last-modified"), ("tomorrow", "invalid-last-modified"),
    ("2026-12-30T21:45:00+00:99", "invalid-last-modified"),
])
def test_header_against_observation(tmp_path: Path, stamp: str, expected: str | None) -> None:
    probe = {"last_modified": stamp, "content_freshness_date": "2026-12-30"}
    actual = classify(tmp_path, probe)
    assert actual["last_modified"] == stamp and actual["status_reason"] == expected
    assert actual["staleness_days"] == (None if expected else 1)
    assert actual["status"] == ("unknown-freshness" if expected else "fresh")
    status, _ = health_policy.classify_status(
        dict(probe, refresh_frequency="daily", last_checked=NOW, http_status=200), health_policy.parse_instant(NOW)
    )
    assert status == actual["status"]


def test_carried_header_cannot_age_into_validity(tmp_path: Path) -> None:
    actual = classify(tmp_path, {"last_modified": "2026-12-30T20:00:00Z",
                                 "last_checked": "2026-12-30T19:59:59Z"}, carried=True)
    assert actual["status"] == "unknown-freshness" and actual["staleness_days"] is None
    assert actual["status_reason"] == "future-last-modified"


def test_effective_date_is_not_publication_or_header(tmp_path: Path) -> None:
    raw = {"content_freshness_date": "2027-01-05"}
    future = classify(tmp_path, raw)
    assert future["status_reason"] == "future-content-date"
    assert future["rejected_content_freshness_date"] == raw["content_freshness_date"]
    assert future["content_freshness_date"] is None
    assert classify(tmp_path, dict(raw, last_modified=NOW))["status"] == "fresh"
    assert classify(tmp_path, raw, data_type="reference")["status"] == "reference"
    lag = {"expected_observation_lag_days": 10}
    assert classify(tmp_path, {"content_freshness_date": "2026-12-20"}, freshness_policy=lag)["status"] == "fresh"


@pytest.mark.parametrize("stamp", [
    "2026-12-30T21:45:00+00:99", "2026-12-30T22:45:00Z:30", "2026-12-30T00:00:00",
    "2026-02-29T00:00:00Z", "2026-12-30T00:00:00+24:00", "2026-12-30T00:00:00.1234567Z",
    "0001-01-01T00:00:00+00:01", "9999-12-31T23:59:59-00:01", None, True,
])
def test_strict_instant(stamp: object) -> None:
    with pytest.raises(signer.ObservationReceiptError):
        signer.parse_time(stamp)
    with pytest.raises(ValueError):
        pilot._parse_instant(stamp)
    with pytest.raises(observation_capture.CaptureError):
        observation_capture._parse_instant(stamp, "observed_at")


def test_exact_time_math() -> None:
    assert signer.parse_time("2026-12-31T08:00:00.123+08:00") == datetime(
        2026, 12, 31, microsecond=123000, tzinfo=timezone.utc)
    start = "0001-01-01T00:00:00Z"
    # The archived probe used the December bound for a January endpoint.
    assert deployment_age_verdict(start, "9999-01-01T00:00:00.000001Z", 87649392) == "fresh"
    for end, bound in (("9999-01-01", 87640656), ("9999-12-31", 87649392)):
        assert deployment_age_verdict(start, end + "T00:00:00Z", bound) == "fresh"
        assert deployment_age_verdict(start, end + "T00:00:00.000001Z", bound) == "stale"
    assert deployment_age_verdict(NOW, "2026-12-31T00:00:39.600000Z", .011) == "fresh"
    assert deployment_age_verdict(NOW, "2026-12-31T00:00:39.600001Z", .011) == "stale"


@pytest.mark.parametrize("bad", [True, False, float("nan"), float("inf"), -1, 0, "24", None])
def test_reject_invalid_duration(bad: object) -> None:
    assert deployment_age_verdict(NOW, NOW, bad) == "unknown"


@pytest.mark.parametrize("raw", [
    b'null', b'[]', b'\xff', b'{"a":{"date":1,"d\\u0061te":2}}', b'{"x":1,"x":1}',
    b'{"x":NaN}', b'{"x":-Infinity}', b'{"x":1e999}', b'{"x":"\\ud800"}',
    b'{"' + b'a' * 4097 + b'":0}', b'[' * 1500 + b']' * 1500,
], ids=["null", "array", "utf8", "nested", "same", "nan", "infinity", "overflow", "surrogate", "key", "depth"])
def test_bad_json_has_named_diagnostic(tmp_path: Path, raw: bytes, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "input"
    path.write_bytes(raw)
    with pytest.raises(verifier.ObservationVerificationError, match="receipt_malformed"):
        verifier.load_json(path, "receipt")
    with pytest.raises(signer.ObservationReceiptError, match="receipt_malformed"):
        signer.load_json(path, "receipt")
    monkeypatch.setattr(verify_external, "fetch", lambda _: raw)
    with pytest.raises(verify_external.VerificationError):
        verify_external.fetch_json("fixture", "receipt")
    assert path.read_bytes() == raw


def test_limits_and_producer_agreement(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert health_policy.strict_json(b'[' * 64 + b']' * 64)
    with pytest.raises(ValueError, match="nesting"):
        health_policy.strict_json(b'[' * 65 + b']' * 65)
    assert health_policy.strict_json(b'{"' + b'x' * 4096 + b'":1}')
    assert signer.load_json(ROOT / "health/latest.json", "health")["datasets"]
    raw = signer._json_bytes({"datasets": [{"id": "test"}]})
    path = tmp_path / "manifest"
    path.write_bytes(raw)
    monkeypatch.setattr(health_policy, "MAX_JSON_BYTES", len(raw))
    assert verifier.load_json(path, "manifest") == {"datasets": [{"id": "test"}]}
    path.write_bytes(raw + b" ")
    with pytest.raises(ValueError, match="byte limit"):
        health_policy.validate_dataset_file(path, "id")
    with pytest.raises(signer.ObservationReceiptError, match="receipt_output_invalid"):
        signer._json_bytes({"datasets": [{"id": "tests"}]})


def test_signed_claims_and_references(tmp_path: Path) -> None:
    key = Ed25519PrivateKey.generate()
    registry = {"keys": [{"key_id": "fixture", "algorithm": "Ed25519", "status": "active",
                          "not_before": "2026-01-01T00:00:00Z", "not_after": "2027-01-01T00:00:00Z",
                          "public_key_base64": base64.b64encode(key.public_key().public_bytes_raw()).decode()}]}
    health = {"checked_at": NOW, "datasets": [{"dataset_id": "a", "status": "fresh"}]}
    payload = signer.build_payload(binding=signer.health_binding(health), observed_at=NOW,
                                   key_id="fixture", sequence_number=1, previous_receipt_id=None,
                                   policy="test", profile_version="test", artifact_commit="a" * 40)
    receipt = signer.create_receipt(payload, key)
    assert receipt == signer.create_receipt(payload, key)
    assert verifier.verify_receipt(receipt, registry=registry, health=health) == []
    wrong = dict(receipt, payload=dict(payload, artifact_commit="b" * 40))
    failures = verifier.verify_receipt(wrong, registry=registry, health=health)
    assert any("signature_invalid" in item for item in failures)
    contradictory = signer.create_receipt(dict(payload, dataset_count=2), key)
    assert any("claim_mismatch" in item for item in verifier.verify_receipt(contradictory, registry=registry, health=health))
    for field in ("receipt_id", "dataset_count", "fresh", "artifact_commit"):
        raw = json.dumps(receipt).replace(f'"{field}":', f'"{field}":null,"{field}":', 1)
        path = tmp_path / "receipt"
        path.write_text(raw)
        with pytest.raises(verifier.ObservationVerificationError, match="duplicate"):
            verifier.load_json(path, "receipt")
    assert verifier.verify_receipt({"unexpected": 1}, registry=registry)


def test_fuel_fields_and_raw_projection_separation() -> None:
    row = {"date": "2026-12-31", "series_type": "level", "ron95": 2.05, "diesel_skds": 2, "diesel_budi": 3}

    def digest(raw: bytes) -> str:
        return observation_normalize.normalize(raw, "fuelprice_json_v1").projection_digest

    raw = json.dumps([row]).encode()
    alternate = json.dumps([row], indent=2).encode()
    assert hashlib.sha256(raw).digest() != hashlib.sha256(alternate).digest()
    assert digest(raw) == digest(alternate)
    for name in ("diesel_skds", "diesel_budi"):
        assert digest(raw) != digest(json.dumps([dict(row, **{name: 7})]).encode())
    with pytest.raises(observation_normalize.NormalizationParseError, match="duplicate"):
        digest(raw.replace(b'"date":', b'"date":"1900-01-01","date":'))


def test_structural_only_and_missing_cosign(tmp_path: Path) -> None:
    health, manifest, data = _inputs(tmp_path)
    generate_receipts(health, manifest, data, quick_test=True)
    bundle = data / "fuelprice.receipt.sigstore.json"
    bundle.write_text(json.dumps(_bundle((data / "fuelprice.receipt.statement.json").read_bytes())))
    args = [sys.executable, "scripts/verify_per_dataset_receipt.py", "--health", str(health),
            "--manifest", str(manifest), "--data-dir", str(data), "--dataset-id", "fuelprice",
            "--certificate-identity", IDENTITY, "--certificate-oidc-issuer", ISSUER]
    result = subprocess.run(args, text=True, capture_output=True)
    assert result.returncode == 0 and "NOT verified (structural checks only)" in result.stderr
    result = subprocess.run(args + ["--cosign", str(tmp_path / "absent")], text=True, capture_output=True)
    assert result.returncode == 1 and "Traceback" not in result.stderr
    manifest.write_bytes(b'{"datasets":[],' + manifest.read_bytes()[1:])
    result = subprocess.run(args, text=True, capture_output=True)
    assert result.returncode == 1 and "duplicate" in result.stderr


@pytest.fixture(scope="module")
def fault_server() -> Iterator[str]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:
            if self.path == "/close":
                self.close_connection = True
                return
            data = b'{"ok":true}'
            self.send_response(503 if self.path == "/error" else 200)
            self.send_header("Connection", "close")
            self.send_header("Content-Type", "application/json")
            if self.path == "/chunk":
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                self.wfile.write(b"20\r\n" + data)
                return
            if self.path == "/compressed":
                self.send_header("Content-Encoding", "gzip")
            if self.path == "/empty":
                data = b""
            if self.path == "/large":
                data += b" " * 60
            self.send_header("Content-Length", str(len(data) + int(self.path == "/short")))
            self.end_headers()
            if self.path == "/timeout":
                self.wfile.write(data[:1])
                time.sleep(.4)
                return
            self.wfile.write(data)

        def log_message(self, *args: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


@pytest.mark.parametrize("path", ["short", "chunk", "close", "timeout", "compressed", "empty", "large", "error"])
def test_faults_and_recovery(fault_server: str, path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    url = f"{fault_server}/{path}"
    monkeypatch.setattr(verify_external, "TIMEOUT_SECONDS", .15)
    for module in (verify_external, pilot):
        monkeypatch.setattr(module, "MAX_TRANSFER_BYTES", 32)
    with pytest.raises(verify_external.VerificationError, match="fixture:"):
        verify_external.fetch_json(url, "fixture")
    if path == "error":
        result = pilot._fetch(url, 1)
        assert result.http_status == 503
        assert observation_capture._decide("fuelprice", result, None).status != "captured"
    else:
        with pytest.raises(pilot.TransportError, match=".+"):
            pilot._fetch(url, .15)
    raw, doc = verify_external.fetch_json(fault_server + "/ok", "fixture")
    valid = pilot._fetch(fault_server + "/ok", 1)
    assert valid.body == raw and doc == {"ok": True}
    assert observation_capture._decide("fuelprice", valid, None).status == "captured"
    assert observation_capture._decide("fuelprice", replace(valid, truncated=True), None).status == "partial"


@pytest.mark.parametrize("path", ["short", "chunk", "error", "large"])
def test_arcgis_rejects_partial_json(fault_server: str, path: str) -> None:
    with requests.Session() as session:
        with pytest.raises(probe_arcgis.ArcGISProbeError):
            probe_arcgis._get(session, f"{fault_server}/{path}", {}, timeout=1, max_bytes=32)
        assert probe_arcgis._get(session, f"{fault_server}/ok", {}, timeout=1, max_bytes=32) == {"ok": True}


def test_standalone_head_signature_control(monkeypatch: pytest.MonkeyPatch) -> None:
    """Follow the standalone verifier through membership, with no network."""
    key = Ed25519PrivateKey.generate()
    public = base64.b64encode(key.public_key().public_bytes_raw()).decode()
    registry = {"schema": "datapulse/v2/probe-key-registry", "current_key_id": "test",
                "keys": [{"key_id": "test", "public_key_base64": public, "algorithm": "Ed25519", "status": "active"}]}
    previous = "0" * 64
    payload = {"schema": "datapulse/v1/probe-attestation", "dataset_id": "sample", "key_id": "test",
               "signer_pubkey_base64": public, "previous_chain_head": previous}

    def sign(value: dict) -> str:
        return base64.b64encode(key.sign(verify_external.canonical_json(value))).decode()

    def link(value: dict) -> str:
        return hashlib.sha256(bytes.fromhex(previous) + verify_external.canonical_json(value)).hexdigest()

    envelope = {"schema": "datapulse/v1/probe-attestation-envelope", "payload": payload,
                "signature_base64": sign(payload), "chain_link": link(payload)}
    links = [{"dataset_id": "sample", "chain_link": link(payload)}]
    claims = {"previous_chain_head": previous,
              "dataset_links_sha256": hashlib.sha256(verify_external.canonical_json(links)).hexdigest()}
    head = {"payload": claims, "dataset_links": links, "signature_base64": sign(claims), "chain_head": link(claims)}
    ref = "attestations/2026-12-31/chain_head.json"
    index = {"schema": "datapulse/v1/attestation-index", "date": "2026-12-31", "chain_head_ref": ref,
             "attestations": {"sample": "attestations/2026-12-31/sample.json"}}
    chain = {"schema": "datapulse/v1/chain-index", "heads": {link(claims): ref}}
    documents = {"datapulse-probe-keys.json": registry, "index.json": index, "chain-index.json": chain,
                 "sample.json": envelope, "chain_head.json": head, "health.latest.sigstore.json": {"fixture": True}}
    reached = []
    monkeypatch.setattr(verify_external, "fetch", lambda url: json.dumps(documents[url.rsplit("/", 1)[1]]).encode())
    monkeypatch.setattr(verify_external, "verify_rekor", reached.append)
    verify_external.verify_live(verify_external.PUBLIC_BASE)
    assert reached == [{"fixture": True}]
    head["signature_base64"] = sign(payload)
    with pytest.raises(verify_external.VerificationError, match="head signature"):
        verify_external.verify_live(verify_external.PUBLIC_BASE)
    assert len(reached) == 1
