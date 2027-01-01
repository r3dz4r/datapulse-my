#!/usr/bin/env python3
"""Exercise in-process FastMCP and corpus controls against one local tree."""
from __future__ import annotations

import asyncio
import contextlib
import copy
import io
import json
import os
import runpy
import sys
import tempfile
from pathlib import Path

from fastmcp import Client

root = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(root), str(root / "mcp")]
import server
from scripts.gen_per_dataset_receipt import EVIDENCE_FIELDS


async def exercise() -> dict:
    row = dict.fromkeys(EVIDENCE_FIELDS)
    row.update(dataset_id="fixture", status="unknown-freshness", last_checked=None)

    async def load() -> tuple[dict, dict]:
        return ({"datasets": [{"id": "fixture", "name": "fixture", "licence": "CC BY 4.0"}]},
                {"checked_at": "2026-12-30T21:45:00+00:99", "datasets": [row]})

    server._load_catalogue = load
    async with Client(server.mcp) as public, Client(server.pro_mcp) as pro:
        public_result = await public.call_tool("verify_evidence", {"dataset_id": "fixture"})
        bulk = await pro.call_tool("bulk_verify_datasets", {"dataset_ids": ["fixture", "fixture", "missing"]})
        return {"public": public_result.data, "pro": bulk.data}


with tempfile.TemporaryDirectory() as scratch:
    os.environ["DATAPULSE_USAGE_DIR"] = scratch
    results = asyncio.run(exercise())
    os.environ["DATAPULSE_CORPUS_HISTORY"] = str(Path(scratch) / "absent")
    with contextlib.redirect_stdout(io.StringIO()):
        corpus = runpy.run_path(str(root / "scripts/tests/test_verify_failure_corpus.py"))
    records = corpus["load_records"](root / "notes/failure-corpus")
    emptied = copy.deepcopy(records)
    next(row for row in emptied if row["failure_id"] == "gtfs-api-discontinued-line-404")["affected_datasets"] = []
    results["corpus_derived"] = {
        kind: corpus["verify_records"](rows, corpus["HISTORY_ROWS"])
        for kind, rows in (("original", records), ("duplicate", records + [records[0]]), ("empty", emptied))
    }
    print(json.dumps(results, indent=2, sort_keys=True))
