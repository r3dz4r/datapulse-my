#!/usr/bin/env python3
"""Keep the static receipt verifier on its public, key-free contract."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs/verify/index.html"
KEY_PATH = "/.well-known/datapulse-probe-keys.json"
PUBLIC_HOSTS = {"www.data-pulse.my", "data-pulse.my", "raw.githubusercontent.com"}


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
