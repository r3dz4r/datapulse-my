from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

import pytest

from scripts.embed_dashboard_data import EmbedError, _dashboard_facts, _render_page, embed_all
from scripts.tests.test_embed_dashboard_data import bounded_verification
from scripts.verify_attestation_binding import ContractError, verify_contract


ROOT = Path(__file__).resolve().parents[2]
FIXTURE_MANIFEST = (
    Path(__file__).parent / "fixtures/repository_contract/valid/datapulse.json"
)
CANONICAL_KEYS = [
    "all",
    "economy",
    "environment",
    "government_open_data",
    "healthcare",
    "other",
    "transport",
    "weather",
]

# The server-rendered register preserves the no-JavaScript public surface.
# Only the client-side contract stays inline; complete machine-readable health
# data is published separately at /health/index.json and /health/latest.json.
# Measured render on 2026-10-04: 1,052,924 bytes at 425 datasets. Its 425
# register <article> elements total 768,377 bytes, leaving 284,547 bytes for
# the shell and other content. Round 768,377 / 425 up to 1,808 bytes per row.
# Keep the former 1,062,600-byte allowance at this count: the shell allowance
# is 1,062,600 - 425 * 1,808 = 294,200 (9,653 bytes above the measured rest).
HOMEPAGE_SHELL_BYTES = 294_200
HOMEPAGE_ROW_BYTES = 1_808
# The homepage embeds only the first manifest dataset and aggregate client
# data, rather than one payload entry per register row. Its measured block is
# 43,035 bytes at 425 datasets, leaving 16,965 bytes under this separate cap.
MAX_EMBEDDED_DATA_BYTES = 60_000
EMBEDDED_DATA_BLOCK = re.compile(rb'<script id="embedded-data">.*?</script>', re.DOTALL)


class CategoryFilterParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_filter_nav = False
        self.buttons = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "nav" and "category-filters" in attributes.get("class", "").split():
            self.in_filter_nav = True
        elif self.in_filter_nav and tag == "button":
            self.buttons.append(attributes)

    def handle_endtag(self, tag: str) -> None:
        if self.in_filter_nav and tag == "nav":
            self.in_filter_nav = False


class RegisterProbeParser(HTMLParser):
    def __init__(self, selector: str) -> None:
        super().__init__()
        self.selector = selector
        self.row_probe_matches: list[int] = []
        self._active_rows: list[int] = []
        self._open_tags: list[int | None] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = attributes.get("class", "").split()
        row_index: int | None = None
        if "register-row" in classes:
            row_index = len(self.row_probe_matches)
            self.row_probe_matches.append(0)
            self._active_rows.append(row_index)
        self._open_tags.append(row_index)
        if self._active_rows and self._matches_probe_selector(attributes):
            self.row_probe_matches[self._active_rows[-1]] += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if not self._open_tags:
            return
        row_index = self._open_tags.pop()
        if row_index is not None:
            assert self._active_rows.pop() == row_index

    def _matches_probe_selector(self, attributes: dict[str, str | None]) -> bool:
        if self.selector.startswith("."):
            return self.selector[1:] in attributes.get("class", "").split()
        attribute = re.fullmatch(r"\[([\w-]+)\]", self.selector)
        return attribute is not None and attribute.group(1) in attributes


def generate_filters(manifest: Path, output: Path) -> dict:
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/gen_dashboard_filters.py"),
            "--manifest",
            str(manifest),
            "--output",
            str(output),
        ],
        check=True,
        cwd=ROOT,
    )
    return json.loads(output.read_text(encoding="utf-8"))


def homepage_byte_budget() -> int:
    manifest = json.loads((ROOT / "datapulse.json").read_text(encoding="utf-8"))
    return HOMEPAGE_SHELL_BYTES + HOMEPAGE_ROW_BYTES * len(manifest["datasets"])


def assert_dashboard_payload_within_budget(document: bytes) -> None:
    embedded_data = EMBEDDED_DATA_BLOCK.search(document)
    assert embedded_data is not None, "generated dashboard is missing embedded-data block"

    maximum = homepage_byte_budget()
    assert len(document) <= maximum, (
        f"homepage HTML is {len(document)} bytes; maximum is {maximum} bytes"
    )
    embedded_bytes = len(embedded_data.group(0))
    assert embedded_bytes <= MAX_EMBEDDED_DATA_BYTES, (
        "embedded-data block is "
        f"{embedded_bytes} bytes; maximum is {MAX_EMBEDDED_DATA_BYTES} bytes"
    )


def test_fixture_generates_all_count_and_zero_canonical_counts(tmp_path: Path) -> None:
    result = generate_filters(FIXTURE_MANIFEST, tmp_path / "dashboard-filters.json")

    assert result["namespaces"][0] == {"key": "all", "count": 2}
    assert result["namespaces"][1:] == [
        {"key": key, "count": 0} for key in CANONICAL_KEYS[1:]
    ]


def test_real_manifest_counts_match_dataset_namespaces(tmp_path: Path) -> None:
    manifest_path = ROOT / "datapulse.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_counts = Counter(row["namespace"] for row in manifest["datasets"])

    result = generate_filters(manifest_path, tmp_path / "dashboard-filters.json")
    namespaces = result["namespaces"]

    assert len(namespaces) == 8
    assert namespaces[0]["count"] == len(manifest["datasets"])
    assert {row["key"]: row["count"] for row in namespaces[1:]} == {
        key: expected_counts.get(key, 0) for key in CANONICAL_KEYS[1:]
    }


def test_namespace_order_is_all_then_alphabetical(tmp_path: Path) -> None:
    result = generate_filters(ROOT / "datapulse.json", tmp_path / "dashboard-filters.json")

    assert [row["key"] for row in result["namespaces"]] == CANONICAL_KEYS


def test_generated_dashboard_payload_stays_within_budget(bounded_verification: Path) -> None:
    document = _render_page(
        ROOT / "docs/index.html",
        ROOT / "datapulse.json",
        ROOT / "health/latest.json",
        ROOT / "docs/.dashboard_filters.json",
        ROOT / "docs/.dashboard_sections.json",
        ROOT / "attestations/latest/index.json",
        ROOT / "attestations/latest/binding.json",
        ROOT,
    ).encode("utf-8")

    assert_dashboard_payload_within_budget(document)


def test_oversized_attestation_index_does_not_grow_homepage(
    tmp_path: Path, bounded_verification: Path,
) -> None:
    index_path = tmp_path / "index.json"
    index_path.write_text(
        json.dumps(
            {
                "schema": "datapulse/v1/attestation-index",
                "attestations": {
                    f"synthetic_{number:04d}": f"attestations/2026-10-08/{'x' * 128}/{number}.json"
                    for number in range(2_000)
                },
            }
        ),
        encoding="utf-8",
    )
    assert index_path.stat().st_size > 100_000

    def render(now: datetime) -> bytes:
        return _render_page(
            ROOT / "docs/index.html",
            ROOT / "datapulse.json",
            ROOT / "health/latest.json",
            ROOT / "docs/.dashboard_filters.json",
            ROOT / "docs/.dashboard_sections.json",
            index_path,
            ROOT / "attestations/latest/binding.json",
            ROOT,
            now=now,
        ).encode("utf-8")

    binding = json.loads((bounded_verification / "attestations/latest/binding.json").read_text(encoding="utf-8"))
    health = json.loads((bounded_verification / "health/latest.json").read_text(encoding="utf-8"))
    published_at = datetime.fromisoformat(
        binding["payload"]["published_at"].replace("Z", "+00:00")
    )
    checked_at = datetime.fromisoformat(health["checked_at"].replace("Z", "+00:00"))
    first_now = max(published_at, checked_at) + timedelta(seconds=1)
    later_now = first_now + timedelta(seconds=1)
    document = render(first_now)
    assert_dashboard_payload_within_budget(document)
    assert render(first_now) == document

    later_document = render(later_now)
    freshness_age = re.compile(rb'("age_seconds":)\d+')
    try:
        verification = verify_contract(bounded_verification, now=first_now)
    except ContractError as error:
        print(f"degraded freshness branch: binding was refused: {error}")
        assert later_document == document
    else:
        freshness_status = verification["freshness"]["status"]
        if freshness_status != "unavailable":
            assert b'"age_seconds":' in document
            print("verified freshness branch: pinned time changes age_seconds only")
            assert later_document != document
            assert freshness_age.sub(rb'\g<1><age>', later_document) == freshness_age.sub(
                rb'\g<1><age>', document
            )
        else:
            assert later_document == document


@pytest.mark.parametrize("budget", ["homepage", "embedded-data"])
def test_dashboard_payload_budget_rejects_synthetic_overage(
    tmp_path: Path, budget: str
) -> None:
    if budget == "homepage":
        maximum = homepage_byte_budget()
        block = b'<script id="embedded-data"></script>'
        fixture = block + b"x" * (maximum - len(block) + 1)
    else:
        prefix = b'<script id="embedded-data">'
        suffix = b"</script>"
        fixture = prefix + b"x" * (MAX_EMBEDDED_DATA_BYTES - len(prefix) - len(suffix) + 1) + suffix
        maximum = MAX_EMBEDDED_DATA_BYTES
    fixture_path = tmp_path / "index.html"
    fixture_path.write_bytes(fixture)

    with pytest.raises(AssertionError, match=rf"actual|maximum|{maximum}"):
        assert_dashboard_payload_within_budget(fixture_path.read_bytes())


@pytest.mark.parametrize("budget", ["homepage", "embedded-data"])
def test_dashboard_payload_budget_accepts_synthetic_at_cap(budget: str) -> None:
    if budget == "homepage":
        block = b'<script id="embedded-data"></script>'
        fixture = block + b"x" * (homepage_byte_budget() - len(block))
    else:
        prefix = b'<script id="embedded-data">'
        suffix = b"</script>"
        fixture = prefix + b"x" * (MAX_EMBEDDED_DATA_BYTES - len(prefix) - len(suffix)) + suffix

    assert_dashboard_payload_within_budget(fixture)


def test_register_search_and_filter_controls_preserve_the_server_rendered_fallback() -> None:
    html = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    assert 'for="register-search"' in html
    assert 'data-register-search' in html
    assert 'data-register-filters' in html
    for dimension in ("status", "publisher", "category", "recency"):
        assert f'id="register-filter-{dimension}"' in html
    assert 'data-register-empty' in html
    assert 'data-register-reset' in html
    assert "filters.every" in html
    assert "filter.addEventListener('change', apply)" in html
    assert "reset?.addEventListener('click'" in html
    assert "'/health/index.json'" in html
    assert "'/health/latest.json'" in html
    assert "AbortController" in html
    assert "4000" in html


def test_register_probe_age_runtime_contract_preserves_utc_fallback_and_maps_documented_buckets() -> None:
    html = (ROOT / "docs/index.html").read_text(encoding="utf-8")

    assert 'data-probe-checked=' in html
    assert "Verdict checked:" in html
    match = re.search(r"const relativeProbeAge = .*?\n      };", html, re.DOTALL)
    assert match is not None
    helper = match.group(0).replace("const relativeProbeAge", "globalThis.relativeProbeAge", 1)
    now = "Date.parse('2026-09-15T12:00:00Z')"
    result = subprocess.run(
        [
            "node",
            "-e",
            f"{helper}\nconsole.log(JSON.stringify(["
            f"relativeProbeAge('2026-09-15T11:58:01Z', {now}), "
            f"relativeProbeAge('2026-09-15T11:58:00Z', {now}), "
            f"relativeProbeAge('2026-09-15T11:00:01Z', {now}), "
            f"relativeProbeAge('2026-09-13T12:00:01Z', {now}), "
            f"relativeProbeAge('2026-09-13T12:00:00Z', {now}), "
            f"relativeProbeAge('2026-08-16T12:00:01Z', {now}), "
            f"relativeProbeAge('2026-08-16T12:00:00Z', {now})]));",
        ],
        check=True,
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert json.loads(result.stdout) == [
        "just now",
        "2 minutes ago",
        "59 minutes ago",
        "47 hours ago",
        "2 days ago",
        "29 days ago",
        None,
    ]


def test_register_probe_age_client_selector_reaches_generated_probe_elements() -> None:
    template = (ROOT / "scripts/templates/register-home.html.tmpl").read_text(encoding="utf-8")
    selector_match = re.search(
        r"const probeAge = row\.querySelector\((['\"])(?P<selector>.*?)\1\);",
        template,
    )
    assert selector_match is not None, "client probe element selector is missing from the template"

    parser = RegisterProbeParser(selector_match.group("selector"))
    parser.feed((ROOT / "docs/index.html").read_text(encoding="utf-8"))

    assert parser.row_probe_matches, "generated register has no rows to wire"
    assert all(parser.row_probe_matches), (
        "client probe selector does not reach the generator-emitted probe element in every register row"
    )


def test_register_embedded_payload_precedes_its_reader_and_keeps_shared_shell_contracts() -> None:
    html = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    embedded = html.index('<script id="embedded-data">')
    reader = html.index("window.__DATAPULSE_DATA__")

    assert embedded < reader
    assert html.count('<link rel="stylesheet" href="/assets/datapulse.css">') == 1
    assert html.count("<!-- BEGIN SITE-NAV (generated from assets/site-nav.html) -->") == 1
    assert '<nav class="site-nav"' in html


def test_homepage_renders_the_compact_register_instead_of_dashboard_sections() -> None:
    html = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    manifest = json.loads((ROOT / "datapulse.json").read_text(encoding="utf-8"))

    assert 'class="register-list"' in html
    assert html.count('class="register-row"') == len(manifest["datasets"])
    assert '<details class="register-evidence">' in html
    assert 'class="dashboard-sections"' not in html


def test_embedded_data_contract_retains_compact_dashboard_sections() -> None:
    html = (ROOT / "docs/index.html").read_text(encoding="utf-8")

    assert "dashboardSections:" in html


def _embedded_attestation_verification(html: str) -> dict:
    """Parse the attestationVerification payload embedded in the page.

    The page embeds it as a property whose value is compact JSON. A substring
    grep is not the contract: the claims flip to true once verification
    succeeds, which is the page reporting what it actually checked.
    """
    key = "attestationVerification:"
    start = html.index("{", html.index(key) + len(key))
    payload, _ = json.JSONDecoder().raw_decode(html[start:])
    return payload


def test_homepage_retains_fail_closed_attestation_verification_payload() -> None:
    html = (ROOT / "docs/index.html").read_text(encoding="utf-8")

    assert "attestationVerification" in html
    payload = _embedded_attestation_verification(html)
    assert payload["schema"] == "datapulse/v1/attestation-verification-result"
    claims = payload["claims"]
    names = ("artifact_signed", "rekor_witnessed", "source_truth_verified")
    for name in names:
        assert isinstance(claims[name], bool), f"{name} must be a boolean claim, got {claims[name]!r}"
    # Fail-closed: a payload that reports verification as unavailable must not
    # assert any verified claim. When verification succeeds the claims may be
    # true — that is the page being honest, not a regression, and asserting the
    # literal false here made a verifiable tree fail its own suite.
    unavailable = bool(payload.get("reason")) or (payload.get("freshness") or {}).get("status") == "unavailable"
    if unavailable:
        assert not any(claims[name] for name in names)


def test_register_labels_the_canonical_ten_status_taxonomy() -> None:
    html = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    expected = [
        "fresh",
        "aging",
        "stale",
        "discontinued",
        "degraded",
        "browser_dependent",
        "unreachable",
        "unknown",
        "unknown_freshness",
        "reference",
    ]

    positions = [html.index(f"Status: {status.replace('_', '-')}") for status in expected]
    assert positions == sorted(positions)


def test_release_build_generates_and_embeds_dashboard_data_before_deploy() -> None:
    listed = subprocess.run(
        ["bash", "scripts/generate.sh", "release-build", "--list"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    generate = listed.stdout
    build_workflow = (ROOT / ".github/workflows" / ("publish-" + "publication.yml")).read_text(encoding="utf-8")
    deploy_workflow = (ROOT / ".github/workflows/deploy-cloudflare-pages.yml").read_text(encoding="utf-8")

    sections = generate.index("gen_dashboard_sections.py")
    filters = generate.index("gen_dashboard_filters.py")
    injector = generate.index("embed_dashboard_data.py")
    assert sections < injector
    assert filters < injector
    assert "bash scripts/generate.sh release-build" in build_workflow
    assert "bash scripts/generate.sh release-build" not in deploy_workflow
    assert "actions/download-artifact@" in deploy_workflow
    assert "python3 scripts/verify_release_artifact.py verify" in deploy_workflow
    assert "Inject embedded data" not in deploy_workflow


def test_dashboard_markers_and_retained_npra_template_are_owned() -> None:
    index = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    npra = (ROOT / "scripts/templates/npra-page.html.tmpl").read_text(encoding="utf-8")
    assert not (ROOT / "docs/npra.html").exists()

    for marker in ("dashboard-summary", "dashboard-trust-facts", "changelog-strip"):
        assert f"<!-- BEGIN {marker} -->" in index
        assert f"<!-- END {marker} -->" in index
    for marker in ("npra-freshness", "npra-connect", "npra-surfaces"):
        assert f"<!-- BEGIN {marker} -->" in npra
        assert f"<!-- END {marker} -->" in npra
    generator = (ROOT / "scripts/embed_dashboard_data.py").read_text(encoding="utf-8")
    assert "DATASET_COUNT_PATTERNS" not in generator
    assert "_replace_dataset_counts" not in generator


def test_marker_failure_preserves_all_dashboard_targets(tmp_path: Path) -> None:
    config = tmp_path / "config"
    config.mkdir()
    (config / "public-surfaces.json").write_text(json.dumps({
        "schema": "datapulse/v1/public-surfaces",
        "product_name": "DataPulse",
        "origins": {"website": "https://www.data-pulse.my", "mcp": "https://mcp.data-pulse.my", "repository": "https://github.com/r3dz4r/datapulse-my"},
        "pages": ["/", "/landing.html", "/npra.html", "/health-methodology.html"],
        "artifacts": ["/llms.txt"], "featured_dataset_ids": ["alpha"],
    }) + "\n", encoding="utf-8")
    (config / "public-surfaces.schema.json").write_text(json.dumps({
        "required": ["schema", "product_name", "origins", "pages", "artifacts", "featured_dataset_ids"], "properties": {"product_name": {"const": "DataPulse"}, "origins": {"required": ["website", "mcp", "repository"], "properties": {key: {"const": value} for key, value in {"website": "https://www.data-pulse.my", "mcp": "https://mcp.data-pulse.my", "repository": "https://github.com/r3dz4r/datapulse-my"}.items()}, "additionalProperties": False}}, "additionalProperties": False,
    }) + "\n", encoding="utf-8")
    manifest = tmp_path / "datapulse.json"
    health = tmp_path / "health.json"
    manifest.write_text(json.dumps({"datasets": []}), encoding="utf-8")
    health.write_text(json.dumps({"checked_at": "2026-08-23T10:06:30Z", "datasets": [], "_trust_summary": {"datasets_total": 0}}), encoding="utf-8")
    filters, sections = tmp_path / "filters.json", tmp_path / "sections.json"
    filters.write_text("{}", encoding="utf-8")
    sections.write_text("{}", encoding="utf-8")
    index, npra = tmp_path / "index.html", tmp_path / "npra.html"
    index.write_text("<!-- BEGIN dashboard-summary -->\nold\n<!-- END dashboard-summary -->\n<!-- BEGIN dashboard-trust-facts -->\nold\n<!-- END dashboard-trust-facts -->\n<!-- BEGIN changelog-strip -->\nold\n<!-- END changelog-strip --><body></body>", encoding="utf-8")
    npra.write_text("<body><!-- BEGIN npra-freshness -->\nold\n<!-- END npra-freshness --></body>", encoding="utf-8")
    before = {path: path.read_bytes() for path in (index, npra)}

    with pytest.raises(EmbedError):
        embed_all((index, npra), manifest, health, filters, sections, None, None, tmp_path)

    assert {path: path.read_bytes() for path in (index, npra)} == before


def test_embed_preserves_canonical_jsonld_site_metadata(tmp_path: Path) -> None:
    """Embed regeneration must never rewrite the generator-owned JSON-LD block."""
    config = tmp_path / "config"
    config.mkdir()
    (config / "public-surfaces.json").write_text(json.dumps({
        "schema": "datapulse/v1/public-surfaces",
        "product_name": "DataPulse",
        "origins": {"website": "https://www.data-pulse.my", "mcp": "https://mcp.data-pulse.my", "repository": "https://github.com/r3dz4r/datapulse-my"},
        "pages": ["/", "/landing.html", "/npra.html", "/health-methodology.html"],
        "artifacts": ["/llms.txt"], "featured_dataset_ids": ["alpha"],
    }) + "\n", encoding="utf-8")
    (config / "public-surfaces.schema.json").write_text(json.dumps({
        "required": ["schema", "product_name", "origins", "pages", "artifacts", "featured_dataset_ids"], "properties": {"product_name": {"const": "DataPulse"}, "origins": {"required": ["website", "mcp", "repository"], "properties": {key: {"const": value} for key, value in {"website": "https://www.data-pulse.my", "mcp": "https://mcp.data-pulse.my", "repository": "https://github.com/r3dz4r/datapulse-my"}.items()}, "additionalProperties": False}}, "additionalProperties": False,
    }) + "\n", encoding="utf-8")
    manifest = tmp_path / "datapulse.json"
    health = tmp_path / "health.json"
    manifest.write_text(json.dumps({"datasets": [{"id": "alpha"}]}), encoding="utf-8")
    health.write_text(json.dumps({
        "checked_at": "2026-08-23T10:06:30Z",
        "datasets": [{"dataset_id": "alpha", "status": "fresh"}],
        "_trust_summary": {"datasets_total": 1, "by_status": {"fresh": 1, "browser_dependent": 0}},
    }), encoding="utf-8")
    filters, sections = tmp_path / "filters.json", tmp_path / "sections.json"
    filters.write_text("{}", encoding="utf-8")
    sections.write_text("{}", encoding="utf-8")
    jsonld = (
        '  <script type="application/ld+json">\n'
        "{\n"
        '  "@context": "https://schema.org",\n'
        '  "@graph": [\n'
        '    {"@type": "Dataset", "@id": "https://www.data-pulse.my/#catalog", "url": "https://www.data-pulse.my/", "publisher": {"@id": "https://www.data-pulse.my/#org"}},\n'
        '    {"@type": "Organization", "@id": "https://www.data-pulse.my/#org", "url": "https://www.data-pulse.my/"},\n'
        '    {"@type": "WebSite", "@id": "https://www.data-pulse.my/#site", "url": "https://www.data-pulse.my/", "publisher": {"@id": "https://www.data-pulse.my/#org"}},\n'
        '    {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "DataPulse MY", "item": "https://www.data-pulse.my/"}]}\n'
        "  ]\n"
        "}\n"
        "  </script>"
    )
    index = tmp_path / "index.html"
    index.write_text(
        "<head>\n"
        + jsonld
        + "\n</head><body>\n"
        "<!-- BEGIN dashboard-summary -->\nold\n<!-- END dashboard-summary -->\n"
        "<!-- BEGIN dashboard-trust-facts -->\nold\n<!-- END dashboard-trust-facts -->\n"
        "<!-- BEGIN changelog-strip -->\nold\n<!-- END changelog-strip -->\n"
        "</body>",
        encoding="utf-8",
    )
    npra = tmp_path / "npra.html"
    npra.write_text(
        "<body><!-- BEGIN npra-freshness -->\nold\n<!-- END npra-freshness -->\n"
        "<!-- BEGIN npra-connect -->\nold\n<!-- END npra-connect -->\n"
        "<!-- BEGIN npra-surfaces -->\nold\n<!-- END npra-surfaces --></body>",
        encoding="utf-8",
    )

    embed_all((index, npra), manifest, health, filters, sections, None, None, tmp_path)

    rendered = index.read_text(encoding="utf-8")
    assert jsonld in rendered
    assert "https://data-pulse.my/" not in rendered
    assert "r3dz4r.github.io/datapulse-my" not in rendered
