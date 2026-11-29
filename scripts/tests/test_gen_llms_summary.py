"""Tests for deriving the llms.txt dataset count from the manifest."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from scripts.gen_llms_summary import PUBLIC_SURFACE_LINKS
from scripts.verify_distribution_sync import DATASET_CLAIM


ROOT = Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "scripts/gen_llms_summary.py"
DOCUMENTATION_ARTIFACTS = [
    path
    for path in PUBLIC_SURFACE_LINKS
    if path.endswith(".md") and path != "/agent-workflow-malaysia-public-data.md"
]
DISCOVERY_ARTIFACTS = [
    "/ai-catalog.json",
    "/agent-workflow-malaysia-public-data.md",
]


def _write_public_surface_fixture(
    root: Path, featured_dataset_id: str, *, include_documentation: bool = False
) -> None:
    config_dir = root / "config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "public-surfaces.json").write_text(
        json.dumps({
            "schema": "datapulse/v1/public-surfaces",
            "product_name": "DataPulse",
            "origins": {
                "website": "https://www.data-pulse.my",
                "mcp": "https://mcp.data-pulse.my",
                "repository": "https://github.com/r3dz4r/datapulse-my",
            },
            "pages": ["/", "/health-methodology.html", "/privacy.html", "/learn.html"],
            "compatibility_aliases": [{"path": "/landing.html", "target": "/"}],
            "artifacts": [
                *DISCOVERY_ARTIFACTS,
                *(DOCUMENTATION_ARTIFACTS if include_documentation else []),
                "/llms.txt",
                "/datapulse.json",
                "/datapulse_summary.json",
                "/datapulse.schema.json",
                "/health/latest.json",
                "/health/trends.json",
                "/health/drift.json",
                "/health/reconciliation.json",
                "/feed.xml",
                "/changelog.json",
                "/agent.json",
                "/mcp.json",
                "/data/jsonld/catalog.json",
                "/observation-receipts/chain_head.json",
                "/badges/",
            ],
            "featured_dataset_ids": [featured_dataset_id],
        }) + "\n",
        encoding="utf-8",
    )
    (config_dir / "public-surfaces.schema.json").write_text(
        json.dumps({
            "type": "object",
            "required": ["schema", "product_name", "origins", "pages", "artifacts", "featured_dataset_ids"],
            "properties": {
                "schema": {"const": "datapulse/v1/public-surfaces"},
                "product_name": {"const": "DataPulse"},
                "origins": {
                    "type": "object",
                    "required": ["website", "mcp", "repository"],
                    "properties": {
                        "website": {"const": "https://www.data-pulse.my"},
                        "mcp": {"const": "https://mcp.data-pulse.my"},
                        "repository": {"const": "https://github.com/r3dz4r/datapulse-my"},
                    },
                    "additionalProperties": False,
                },
                "pages": {"type": "array"},
                "artifacts": {"type": "array"},
                "featured_dataset_ids": {"type": "array"},
            },
            "additionalProperties": False,
        }) + "\n",
        encoding="utf-8",
    )


def _write_fixture(root: Path, *, count: int = 3, include_mcp_line: bool = True) -> bytes:
    manifest = {"datasets": [{"id": f"dataset-{index}"} for index in range(count)]}
    (root / "datapulse.json").write_text(
        json.dumps(manifest) + "\n", encoding="utf-8"
    )
    _write_public_surface_fixture(root, "dataset-0", include_documentation=True)

    lines = [
        "# Fixture\n",
        "<!-- BEGIN catalog-summary -->\n",
        "> stale summary\n",
        "<!-- END catalog-summary -->\n",
        "Unrelated content stays byte-identical.\n",
        "## Datasets\n",
        "<!-- BEGIN featured-datasets -->\n",
        "- stale featured dataset\n",
        "<!-- END featured-datasets -->\n",
        "<!-- BEGIN public-artifacts -->\n",
        "- [Stale manifest](https://r3dz4r.github.io/datapulse-my/datapulse.json)\n",
        "- [Stale docs path](https://data-pulse.my/docs/health/latest.json)\n",
        "<!-- END public-artifacts -->\n",
    ]
    if not include_mcp_line:
        lines[-1] = "<!-- END wrong-marker -->\n"
    content = "".join(lines).encode("utf-8")
    (root / "llms.txt").write_bytes(content)
    return content


def _run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(GENERATOR), "--root", str(root)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_updates_count_from_manifest(tmp_path: Path) -> None:
    before = _write_fixture(tmp_path)

    result = _run(tmp_path)

    assert result.returncode == 0, result.stderr
    output = (tmp_path / "llms.txt").read_text(encoding="utf-8")
    assert (
        "> DataPulse — an open, read-only verification layer for Malaysian public data, "
        "publishing per-dataset freshness, licence, structure and signed-observation evidence "
        "for AI agents, analysts and auditors. It publishes a machine-readable manifest of 3 "
        "official datasets."
    ) in output
    assert "Unrelated content stays byte-identical." in output
    assert "dataset-0" in output
    artifacts = output.split("<!-- BEGIN public-artifacts -->", 1)[1].split("<!-- END public-artifacts -->", 1)[0]
    assert "https://www.data-pulse.my/datapulse.json" in artifacts
    assert "https://www.data-pulse.my/health/latest.json" in artifacts
    assert "[Data collection and privacy](https://www.data-pulse.my/privacy.html): Published disclosure of public-lane data collection and privacy boundaries." in artifacts
    assert "[Learn](https://www.data-pulse.my/learn.html): Practical verification-first guidance for building with Malaysian public data." in artifacts
    assert "r3dz4r.github.io" not in artifacts
    assert "/docs/" not in artifacts


def test_all_dataset_count_claims_follow_manifest(tmp_path: Path) -> None:
    _write_fixture(tmp_path, count=3)
    path = tmp_path / "llms.txt"
    path.write_text((ROOT / "llms.txt").read_text(encoding="utf-8"), encoding="utf-8")
    result = _run(tmp_path)
    assert result.returncode == 0, result.stderr
    first = path.read_bytes()
    claims = DATASET_CLAIM.findall(first.decode("utf-8"))
    # The floor is a canary that this test is not vacuous, not a target: the
    # agent-facing tool descriptions became count-free so no surface can carry a
    # frozen total, which leaves three catalogue-level claims in llms.txt. Every
    # one of them must still follow the manifest, which the set assertion proves.
    assert len(claims) >= 3
    assert set(claims) == {"3"}
    result = _run(tmp_path)
    assert result.returncode == 0, result.stderr
    assert path.read_bytes() == first


def test_idempotent_second_run(tmp_path: Path) -> None:
    _write_fixture(tmp_path)

    first = _run(tmp_path)
    after_first = (tmp_path / "llms.txt").read_bytes()
    second = _run(tmp_path)

    assert first.returncode == second.returncode == 0, first.stderr or second.stderr
    assert (tmp_path / "llms.txt").read_bytes() == after_first


def test_renders_configured_documentation_artifacts(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    _write_public_surface_fixture(
        tmp_path, "dataset-0", include_documentation=True
    )

    result = _run(tmp_path)

    assert result.returncode == 0, result.stderr
    artifacts = (tmp_path / "llms.txt").read_text(encoding="utf-8").split(
        "<!-- BEGIN public-artifacts -->", 1
    )[1].split("<!-- END public-artifacts -->", 1)[0]
    for documentation_path in DOCUMENTATION_ARTIFACTS:
        assert f"https://www.data-pulse.my{documentation_path}" in artifacts

    for discovery_path in DISCOVERY_ARTIFACTS:
        assert f"https://www.data-pulse.my{discovery_path}" in artifacts
    assert "https://www.data-pulse.my/.well-known/ai-catalog.json" not in artifacts


def test_removes_per_dataset_bullets_absent_from_manifest(tmp_path: Path) -> None:
    manifest = {
        "datasets": [
            {"id": "current"},
            {"id": "renamed", "canonical_id": "legacy"},
        ]
    }
    (tmp_path / "datapulse.json").write_text(
        json.dumps(manifest) + "\n", encoding="utf-8"
    )
    (tmp_path / "llms.txt").write_text(
        "\n".join(
            [
                "# Fixture",
                "<!-- BEGIN catalog-summary -->",
                "> stale summary",
                "<!-- END catalog-summary -->",
                "## Datasets",
                "<!-- BEGIN featured-datasets -->",
                "- [Current](https://example.test/data/current.md)",
                "- [Legacy](https://example.test/data/legacy.md)",
                "- [Stale](https://example.test/data/removed.md)",
                    "- stale featured dataset",
                    "<!-- END featured-datasets -->",
                    "<!-- BEGIN public-artifacts -->",
                    "- stale public artifact",
                    "<!-- END public-artifacts -->",
                    "",
            ]
        ),
        encoding="utf-8",
    )
    _write_public_surface_fixture(tmp_path, "current", include_documentation=True)

    result = _run(tmp_path)

    assert result.returncode == 0, result.stderr
    output = (tmp_path / "llms.txt").read_text(encoding="utf-8")
    assert "data/current.md" in output
    assert "data/removed.md" not in output


def test_missing_pattern_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path, include_mcp_line=False)

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "marker" in result.stderr


def test_missing_public_artifact_marker_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    path = tmp_path / "llms.txt"
    path.write_text(
        path.read_text(encoding="utf-8").replace("<!-- END public-artifacts -->", "<!-- END wrong-artifacts -->"),
        encoding="utf-8",
    )

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "marker" in result.stderr


def test_missing_declared_artifact_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    config_path = tmp_path / "config/public-surfaces.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["artifacts"].remove("/feed.xml")
    config_path.write_text(json.dumps(config) + "\n", encoding="utf-8")

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "/feed.xml" in result.stderr


def test_configured_documentation_artifact_without_mapping_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    _write_public_surface_fixture(
        tmp_path, "dataset-0", include_documentation=True
    )
    config_path = tmp_path / "config/public-surfaces.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["artifacts"].append("/unmapped-documentation.md")
    config_path.write_text(json.dumps(config) + "\n", encoding="utf-8")

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "/unmapped-documentation.md" in result.stderr
    assert "no llms.txt rendering" in result.stderr


def test_documentation_mapping_without_configured_path_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    _write_public_surface_fixture(
        tmp_path, "dataset-0", include_documentation=True
    )
    config_path = tmp_path / "config/public-surfaces.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["artifacts"].remove("/documentation-map.md")
    config_path.write_text(json.dumps(config) + "\n", encoding="utf-8")

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "/documentation-map.md" in result.stderr
    assert "absent from public-surfaces.json" in result.stderr


def test_rejects_invalid_root(tmp_path: Path) -> None:
    result = _run(tmp_path / "does-not-exist")

    assert result.returncode != 0


def test_npra_page_is_listed_only_when_declared(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    first = _run(tmp_path)
    assert first.returncode == 0, first.stderr
    assert "/npra.html" not in (tmp_path / "llms.txt").read_text(encoding="utf-8")

    config_path = tmp_path / "config/public-surfaces.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["pages"].insert(1, "/npra.html")
    config_path.write_text(json.dumps(config), encoding="utf-8")
    second = _run(tmp_path)
    assert second.returncode == 0, second.stderr
    assert "https://www.data-pulse.my/npra.html" in (tmp_path / "llms.txt").read_text(encoding="utf-8")
