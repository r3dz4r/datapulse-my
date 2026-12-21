"""Deterministic tests for conservative cross-source reconciliation."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("gen_reconciliation", ROOT / "scripts/gen_reconciliation.py")
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def entry(dataset_id, name, url, custodian="dosm", cadence="monthly"):
    return {"id": dataset_id, "name": name, "url": url, "source": "Fixture portal", "custodian": custodian, "refresh_frequency": cadence}


def health(dataset_id, count=100, content_date="2026-08-01", status="fresh"):
    return {"dataset_id": dataset_id, "record_count": count, "record_count_estimated": False, "content_freshness_date": content_date, "freshness_signal_source": "content_date_parse", "status": status}


def snapshot(*rows):
    return {"checked_at": "2026-08-15T00:00:00Z", "datasets": list(rows)}


def seeds(*groups):
    return {"schema": MODULE.SEED_SCHEMA, "groups": list(groups)}


def seed(relationship="equivalent", policy="strict"):
    return {"key": "reviewed-pair", "logical_name": "Reviewed Pair", "members": ["alpha", "beta"], "relationship": relationship, "rationale": "Reviewed synthetic relationship.", "comparison": {"record_count_policy": policy, "record_count_tolerance_pct": 5.0, "content_date_tolerance_days": 2}}


def test_exact_url_group_is_strict_and_deterministic():
    result = MODULE.generate({"datasets": [entry("beta", "Beta", "https://example.test/data.csv#fragment"), entry("alpha", "Alpha", "https://EXAMPLE.test/data.csv")]}, snapshot(health("alpha"), health("beta", 101)), seeds())
    group = result["groups"][0]
    assert result["summary"]["groups_total"] == 1
    assert group["grouping_method"] == "exact_url"
    assert [row["id"] for row in group["members"]] == ["alpha", "beta"]
    assert group["verdict"] == "discrepancy"
    assert group["comparisons"][0]["record_count_within_tolerance"] is False


def test_guarded_name_group_reports_count_delta_as_context():
    manifest = {"datasets": [entry("alpha", "OpenDOSM Annual Population by State", "https://storage.dosm.gov.my/population.csv", cadence="annual"), entry("beta", "Annual Population by State", "https://api.data.gov.my/data-catalogue?id=population_state", cadence="annual")]}
    result = MODULE.generate(manifest, snapshot(health("alpha"), health("beta", 140)), seeds())
    group = result["groups"][0]
    assert group["grouping_method"] == "semantic_title"
    assert group["verdict"] == "agree"
    assert group["comparisons"][0]["record_count_delta_pct"] == 28.571
    assert group["comparisons"][0]["record_count_within_tolerance"] is None


def test_seed_override_uses_reviewed_strict_policy():
    result = MODULE.generate({"datasets": [entry("alpha", "Alpha", "https://example.test/a.csv"), entry("beta", "Beta", "https://other.test/b.csv")]}, snapshot(health("alpha"), health("beta", 120)), seeds(seed()))
    group = result["groups"][0]
    assert group["group_key"] == "seed:reviewed-pair"
    assert group["confidence"] == "reviewed"
    assert group["verdict"] == "discrepancy"
    assert group["requires_human_review"] is True


def test_national_and_state_titles_do_not_auto_group():
    result = MODULE.generate({"datasets": [entry("deaths", "Annual Deaths", "https://api.data.gov.my/data-catalogue?id=deaths", cadence="annual"), entry("deaths_state", "Annual Deaths by State", "https://storage.dosm.gov.my/death_state.csv", cadence="annual")]}, snapshot(health("deaths", 25), health("deaths_state", 390)), seeds())
    assert result["groups"] == []
    assert result["summary"]["datasets_single_source"] == 2


def test_reviewed_different_granularity_is_context_not_issue():
    result = MODULE.generate({"datasets": [entry("alpha", "Annual Deaths", "https://example.test/deaths.csv"), entry("beta", "Annual Deaths by State", "https://other.test/deaths.csv")]}, snapshot(health("alpha", 25), health("beta", 390)), seeds(seed("different_granularity", "context_only")))
    group = result["groups"][0]
    assert group["verdict"] == "different_granularity"
    assert group["requires_human_review"] is False
    assert group["comparisons"][0]["record_count_delta"] == 365


def test_single_source_is_counted_but_not_emitted_as_group():
    result = MODULE.generate({"datasets": [entry("only", "Only Dataset", "https://example.test/only.csv")]}, snapshot(health("only")), seeds())
    assert result["groups"] == []
    assert result["summary"]["datasets_single_source"] == 1
    assert set(result["summary"]["by_verdict"]) == set(MODULE.VERDICTS)


def test_cli_writes_complete_artifact(tmp_path: Path):
    manifest, health_file, seed_file, output = (tmp_path / name for name in ("datapulse.json", "latest.json", "reconciliation_groups.json", "health/reconciliation.json"))
    manifest.write_text(json.dumps({"datasets": [entry("alpha", "Alpha", "https://example.test/data.csv"), entry("beta", "Beta", "https://example.test/data.csv")] }), encoding="utf-8")
    health_file.write_text(json.dumps(snapshot(health("alpha"), health("beta"))), encoding="utf-8")
    seed_file.write_text(json.dumps(seeds()), encoding="utf-8")
    result = subprocess.run([sys.executable, str(ROOT / "scripts/gen_reconciliation.py"), "--manifest", str(manifest), "--health", str(health_file), "--seeds", str(seed_file), "--output", str(output)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["schema"] == "datapulse/v1/dataset-reconciliation"
    assert payload["generated_at"] == "2026-08-15T00:00:00Z"
    assert payload["summary"]["groups_total"] == 1


PORTAL = "https://portal.example.test/statistics"


def decorated(dataset_id, name, url, **extra):
    return {**entry(dataset_id, name, url), **extra}


def test_series_identity_generic_portal_url_is_not_established():
    assert MODULE.series_identity(entry("a", "A", PORTAL))["established"] is False
    assert MODULE.series_identity(entry("a", "A", "https://x.test/d.csv"))["established"] is True
    assert MODULE.series_identity(decorated("a", "A", PORTAL, table_id="t1"))["established"] is True


def test_shared_portal_url_with_distinct_series_is_excluded():
    manifest = {"datasets": [decorated("alpha", "Installed Capacity", PORTAL), decorated("beta", "Maximum Demand", PORTAL)]}
    result = MODULE.generate(manifest, snapshot(health("alpha", 10), health("beta", 99)), seeds())
    assert result["groups"] == []
    assert result["summary"]["by_verdict"]["discrepancy"] == 0
    assert result["summary"]["datasets_single_source"] == 2


def test_distinct_tables_on_one_url_do_not_group():
    for field_a, field_b in (
        ({"table_id": "t1"}, {"table_id": "t2"}),
        ({"measure": "capacity", "unit": "MW"}, {"measure": "demand", "unit": "MW"}),
        ({"measure": "energy", "unit": "MW"}, {"measure": "energy", "unit": "GWh"}),
        ({"geo_coverage": "Malaysia (national)"}, {"geo_coverage": "Selangor state"}),
    ):
        manifest = {"datasets": [decorated("alpha", "A", PORTAL if "table_id" in field_a else "https://x.test/d.csv", **field_a), decorated("beta", "B", PORTAL if "table_id" in field_b else "https://x.test/d.csv", **field_b)]}
        result = MODULE.generate(manifest, snapshot(health("alpha", 10), health("beta", 99)), seeds())
        assert result["groups"] == [], (field_a, field_b)


def test_genuine_mirrors_with_matching_identity_form_one_agreeing_group():
    common = {"table_id": "t1", "measure": "capacity", "unit": "MW", "geo_coverage": "Malaysia (national)"}
    manifest = {"datasets": [decorated("beta", "Mirror B", PORTAL + "/", source="Other", **common), decorated("alpha", "Mirror A", PORTAL, **common)]}
    result = MODULE.generate(manifest, snapshot(health("alpha", 100), health("beta", 100)), seeds())
    assert result["summary"]["groups_total"] == 1
    group = result["groups"][0]
    assert group["verdict"] == "agree"
    assert group["confidence"] == "high"
    assert group["tolerances"]["record_count_tolerance_pct"] == 0.0
    assert group["identity"]["resource_basis"] == "explicit_id"
    assert [row["id"] for row in group["members"]] == ["alpha", "beta"]


def test_methodology_no_longer_claims_url_alone():
    methodology = MODULE.generate({"datasets": []}, snapshot(), seeds())["methodology"]
    assert "exact_canonical_url" not in methodology["identity_precedence"]
    assert "series_identity_rule" in methodology


def test_group_key_distinct_for_same_url_different_granularity():
    url = "https://x.test/d.csv"
    rows = [decorated("a1", "A1", url, granularity="national"), decorated("a2", "A2", url, granularity="national"),
            decorated("b1", "B1", url, granularity="state"), decorated("b2", "B2", url, granularity="state")]
    for row in rows:
        assert not row.get("measure") and not row.get("unit")
    result = MODULE.generate({"datasets": rows}, snapshot(*(health(r["id"]) for r in rows)), seeds())
    keys = [g["group_key"] for g in result["groups"]]
    assert len(keys) == 2 and len(set(keys)) == 2
    assert sorted(sorted(m["id"] for m in g["members"]) for g in result["groups"]) == [["a1", "a2"], ["b1", "b2"]]
    # Old formula omitted granularity from the digest: with empty measure/unit the two groups would collide.
    old = {MODULE.group_key_digest(tuple(MODULE.identity_key(MODULE.series_identity(r))[:4])) for r in (rows[0], rows[2])}
    assert len(old) == 1


def test_same_portal_table_selangor_vs_johor_state_conflict():
    a = decorated("a", "A", PORTAL, table_id="t1", geo_coverage="Selangor state")
    b = decorated("b", "B", PORTAL, table_id="t1", geo_coverage="Johor state")
    assert MODULE.series_identity(a)["granularity"] != MODULE.series_identity(b)["granularity"]
    result = MODULE.generate({"datasets": [a, b]}, snapshot(health("a", 10), health("b", 10)), seeds())
    assert result["groups"] == []


def test_equivalent_coverage_variants_match():
    a = decorated("a", "A", PORTAL, table_id="t1", geo_coverage="Malaysia")
    b = decorated("b", "B", PORTAL, table_id="t1", geo_coverage="Malaysia (national banking system)")
    assert MODULE.series_identity(a)["granularity"] == MODULE.series_identity(b)["granularity"]
    result = MODULE.generate({"datasets": [a, b]}, snapshot(health("a", 10), health("b", 10)), seeds())
    assert result["summary"]["groups_total"] == 1


def test_group_key_digest_covers_every_field():
    base = ("u", "url", "m", "unit", "g")
    digests = {MODULE.group_key_digest(base)}
    for i in range(len(base)):
        digests.add(MODULE.group_key_digest(base[:i] + ("x",) + base[i + 1:]))
    assert len(digests) == len(base) + 1


def test_unrecognised_coverage_names_stay_distinct_on_one_table():
    a = decorated("a", "A", PORTAL, table_id="t1", geo_coverage="Selangor")
    b = decorated("b", "B", PORTAL, table_id="t1", geo_coverage="Johor")
    assert MODULE.series_identity(a)["granularity"] != MODULE.series_identity(b)["granularity"]
    result = MODULE.generate({"datasets": [a, b]}, snapshot(health("a", 10), health("b", 99)), seeds())
    assert result["groups"] == []


def test_national_aliases_still_agree():
    a = decorated("a", "A", PORTAL, table_id="t1", geo_coverage="Malaysia")
    b = decorated("b", "B", PORTAL, table_id="t1", granularity="national")
    assert MODULE.series_identity(a)["granularity"] == MODULE.series_identity(b)["granularity"] == "national"


def test_generated_output_for_worktree_manifest_has_sound_identity():
    manifest = json.loads((ROOT / "datapulse.json").read_text(encoding="utf-8"))
    health_doc = json.loads((ROOT / "health/latest.json").read_text(encoding="utf-8"))
    seed_doc = json.loads((ROOT / "reconciliation_groups.json").read_text(encoding="utf-8"))
    result = MODULE.generate(manifest, health_doc, seed_doc)
    exact = [g for g in result["groups"] if g["grouping_method"] == "exact_url"]
    assert exact
    keys = [g["group_key"] for g in result["groups"]]
    assert len(keys) == len(set(keys))
    for group in exact:
        assert group.get("identity"), group["group_key"]
        assert group["identity"]["resource_basis"] != "generic_portal_url"
    assert result["summary"]["by_verdict"]["discrepancy"] == 0
    for group in result["groups"]:
        assert not any(m["id"].startswith("st_") for m in group["members"])
