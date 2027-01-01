python3 -B - <<'PY'
import asyncio
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch
from fastmcp import Client
sys.path.insert(0, str(Path("mcp").resolve()))
import server

# Use the real probed row and an explicit unprobed fixture, in memory only.
manifest = json.loads(Path("datapulse.json").read_bytes())
health = json.loads(Path("health/latest.json").read_bytes())
observed = next(row for row in health["datasets"] if row["dataset_id"] == "fuelprice")
health["datasets"] = [observed, {"dataset_id": "pricecatcher", "last_checked": None, "status": "unknown-freshness"}]
probe_hash = next(line.split()[1] for line in Path("hardening/HARDEN-003/runs/offline-smoke.stdout").read_text().splitlines()
                  if line.startswith("fuelprice.receipt.evidence.json "))
async def inspect():
    with patch.object(server, "_load_catalogue", return_value=(manifest, health)), \
         patch.object(server, "_fetch_bytes", side_effect=AssertionError("unexpected fetch")) as fetch:
        async with Client(server.pro_mcp) as client:
            tools = {t.name:t for t in await client.list_tools()}
            args = {"dataset_ids":["fuelprice","pricecatcher","pricecatcher","absent"]}
            views = []
            for name,kind,field in (("bulk_verify_datasets", "bulk-verification", "results"),
                                    ("export_evidence_report", "evidence-report", "datasets")):
                tool = tools[name]
                print(name, tool.description)
                assert "v2" in tool.description and "null receipt_digest" in tool.description
                a = tool.annotations
                assert (a.read_only_hint, a.destructive_hint, a.idempotent_hint, a.open_world_hint) == (True,False,True,True)
                payload = (await client.call_tool(name, args)).data
                assert payload["schema"] == f"datapulse/pro/{kind}/v2"
                rows = payload[field]
                views.append(rows)
                assert rows[0]["receipt_digest"] == "sha256:" + probe_hash
                assert rows[1]["last_checked"] is rows[1]["receipt_digest"] is None
                assert payload["requested_count"] == 4
                assert payload["unique_requested_count"] == payload["published_row_count"] + payload["error_count"] == 3
                assert payload["published_row_count"] == payload["published_observation_count"] + payload["unprobed_count"] == 2
                assert payload["verified_count"] == payload["published_observation_count"] == payload["unprobed_count"] == 1
                for key in ("receipts_retrieved_count","evidence_structurally_validated_count",
                            "receipt_content_matched_count","cryptographically_authenticated_count"):
                    assert payload[key] == 0
                print(payload["schema"], {k:v for k,v in payload.items() if k.endswith("_count")})
                print("Projected digests:", [row["receipt_digest"] for row in rows])
                if kind == "evidence-report":
                    digest = payload.pop("report_sha256")
                    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
                    assert digest == "sha256:" + hashlib.sha256(raw).hexdigest()
                    print("Unsigned report checksum reproduced:", digest)
            assert views[0] == views[1]
        fetch.assert_not_called()
        print("Both tools expose all four annotations. No retrieval occurred.")
asyncio.run(inspect())
PY
