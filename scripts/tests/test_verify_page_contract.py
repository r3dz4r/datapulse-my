#!/usr/bin/env python3
"""Keep the static receipt verifier on its public, key-free contract."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs/verify/index.html"
SAMPLE_PATH = "/verify/sample-receipt.json"
KEY_PATH = "/.well-known/datapulse-probe-keys.json"
PUBLIC_HOSTS = {"www.data-pulse.my", "data-pulse.my", "raw.githubusercontent.com"}


def test_default_receipt_url_points_to_published_sample() -> None:
    html = PAGE.read_text(encoding="utf-8")
    receipt_input = re.search(r'<input\b[^>]*\bid="receipt-url"[^>]*>', html)
    assert receipt_input is not None
    value = re.search(r'\bvalue="([^"]+)"', receipt_input[0])
    assert value is not None
    assert value[1] == f"https://www.data-pulse.my{SAMPLE_PATH}"


def test_sample_receipt_verifies_and_rejects_tampered_signature() -> None:
    receipt = json.loads((ROOT / ("docs" + SAMPLE_PATH)).read_text(encoding="utf-8"))
    payload = receipt["payload"]
    assert payload["schema"] == "datapulse/v1/observation-receipt"
    sequence = payload["sequence_number"]
    assert type(sequence) is int and 1 <= sequence <= 2**53 - 1
    observed_at = datetime.fromisoformat(payload["observed_at"])
    message = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert hashlib.sha256(message).hexdigest() == receipt["receipt_id"]

    registry = json.loads((ROOT / ("docs" + KEY_PATH)).read_text(encoding="utf-8"))
    assert registry["schema"] == "datapulse/v2/probe-key-registry"
    [key] = [row for row in registry["keys"] if row["key_id"] == payload["key_id"]]
    assert key["algorithm"] == "Ed25519"
    assert key["purpose"] == "observation-receipt-signing"
    assert key["status"] == "active" and not key.get("compromised_at")
    assert datetime.fromisoformat(key["not_before"]) <= observed_at <= datetime.fromisoformat(key["not_after"])
    raw_key = base64.b64decode(key["public_key_base64"], validate=True)
    assert payload["key_id"] == f"ed25519-{hashlib.sha256(raw_key).hexdigest()[:16]}"

    public_key = Ed25519PublicKey.from_public_bytes(raw_key)
    signature = base64.b64decode(receipt["signature_base64"], validate=True)
    assert base64.b64encode(signature).decode("ascii") == receipt["signature_base64"]
    public_key.verify(signature, message)

    tampered_signature = bytes([signature[0] ^ 1]) + signature[1:]
    with pytest.raises(InvalidSignature):
        public_key.verify(tampered_signature, message)


def test_references_published_registry_and_browser_verifier() -> None:
    html = PAGE.read_text(encoding="utf-8")
    assert KEY_PATH in html
    assert re.search(r"subtle\.importKey\(\s*['\"]raw['\"]", html)
    assert re.search(r"subtle\.verify\(\s*['\"]Ed25519['\"]", html)
    assert not re.search(r"<script\b[^>]*\bsrc\s*=", html, flags=re.IGNORECASE)


def test_network_policy_only_allows_public_https_downloads() -> None:
    html = PAGE.read_text(encoding="utf-8")
    policy = re.search(r'http-equiv="Content-Security-Policy"\s+content="([^"]+)"', html)
    assert policy is not None
    directives = {
        parts[0]: parts[1:]
        for rule in policy[1].split(";")
        if (parts := rule.split())
    }
    assert directives["default-src"] == ["'none'"]
    assert directives["form-action"] == ["'none'"]
    assert set(directives["connect-src"]) == {
        "https://www.data-pulse.my",
        "https://raw.githubusercontent.com",
    }
    assert re.search(r"\bredirect:\s*['\"]error['\"]", html)

    urls = re.findall(r"https?://[^\s<>\"';]+", html)
    assert urls
    for url in urls:
        parsed = urlsplit(url)
        assert parsed.scheme == "https"
        assert parsed.netloc in PUBLIC_HOSTS


def test_all_three_verdicts_are_rendered() -> None:
    html = PAGE.read_text(encoding="utf-8")
    for verdict in ("VERIFIED", "INVALID", "CANNOT VERIFY"):
        assert re.search(rf"\b{verdict}\b", html)


def test_page_contains_no_embedded_key_material() -> None:
    html = PAGE.read_text(encoding="utf-8")
    registry = json.loads((ROOT / ("docs" + KEY_PATH)).read_text(encoding="utf-8"))
    assert all(row["public_key_base64"] not in html for row in registry["keys"])
    assert not re.search(r"-----BEGIN [A-Z ]*KEY-----", html)
    assert not re.search(r"""["'][A-Za-z0-9+/_-]{43}=?["']""", html)
