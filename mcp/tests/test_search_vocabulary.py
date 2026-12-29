"""Search vocabulary and catalogue coverage contracts, with no network access."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import jsonschema
import pytest
from fastmcp import Client

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mcp"))
import server  # noqa: E402

pytestmark = pytest.mark.anyio


@pytest.fixture
def catalogue(monkeypatch: pytest.MonkeyPatch) -> tuple[dict, dict]:
    manifest = json.loads((ROOT / "datapulse.json").read_text())
    fuel = next(row for row in manifest["datasets"] if row["id"] == "fuelprice")
    rows = [copy.deepcopy(fuel), {"id": "other", "name": "Other", "source": "fixture",
            "licence": "test", "namespace": "weather", "description": "Unique meteorology",
            "aliases": [{"term": "petrol", "lang": "en", "source": "editorial"}]}]
    health = {"checked_at": "2026-01-02T00:00:00Z", "datasets": []}
    async def load() -> tuple[dict, dict]:
        return {"datasets": rows}, health
    monkeypatch.setattr(server, "_load_catalogue", load)
    monkeypatch.setattr(server, "_append_usage_record", lambda *args, **kwargs: None)
    return {"datasets": rows}, health


async def test_search_vocabulary_matches_and_evidence(catalogue: tuple[dict, dict]) -> None:
    async with Client(server.mcp) as client:
        result = (await client.call_tool("search_datasets", {"query": "harga minyak"})).data
        english = (await client.call_tool("search_datasets", {"query": "petrol"})).data
        description = (await client.call_tool("search_datasets", {"query": "meteorology"})).data
        missing = (await client.call_tool("search_datasets", {"query": "zzzzzz"})).data
        limited = (await client.call_tool("search_datasets", {"query": "e", "limit": 1})).data
        evidence = (await client.call_tool("search_datasets", {"query": "fuel fuel price absent"})).data
    assert result["results"][0]["id"] == "fuelprice"
    assert result["results"][0]["matched_on"] == [{"field": "alias", "term": "harga"}, {"field": "alias", "term": "minyak"}]
    assert evidence["results"][0]["matched_on"] == [
        {"field": "name", "term": "fuel"}, {"field": "name", "term": "price"},
        {"field": "alias", "term": "fuel"}, {"field": "alias", "term": "price"},
        {"field": "description", "term": "fuel"}, {"field": "description", "term": "price"},
    ]
    assert english["results"][0]["matched_on"] == [{"field": "alias", "term": "petrol"}]
    assert description["results"][0]["matched_on"] == [{"field": "description", "term": "meteorology"}]
    assert missing["results"] == [] and missing["matched"] == 0
    assert sum(missing["coverage"]["namespaces"].values()) == missing["coverage"]["datasets_total"] == 2
    assert limited["returned"] == len(limited["results"]) == 1
    assert limited["matched"] > limited["returned"]
    assert limited["snapshot_checked_at"] == catalogue[1]["checked_at"]


def test_search_vocabulary_scoring_and_deduplication() -> None:
    entry = {"name": "Alpha", "description": "alpha beta", "aliases": [{"term": "alpha beta"}, {"term": "beta"}]}
    assert server._search_score(entry, "alpha beta") == 5 + 4 * 3 + 2
    assert server._search_score(entry, "alpha") == 5 + 4 + 1 + 100


def test_search_vocabulary_schema_and_pilot() -> None:
    schema = json.loads((ROOT / "datapulse.schema.json").read_text())
    manifest = json.loads((ROOT / "datapulse.json").read_text())
    jsonschema.Draft202012Validator(schema).validate(manifest)
    rows = [row for row in manifest["datasets"] if "aliases" in row]
    assert len(rows) == 10
    assert all(alias["source"] == "editorial" for row in rows for alias in row["aliases"])
    for key in ("source", "term"):
        broken = copy.deepcopy(manifest)
        next(row for row in broken["datasets"] if row["id"] == "fuelprice")["aliases"][0].pop(key)
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.Draft202012Validator(schema).validate(broken)
