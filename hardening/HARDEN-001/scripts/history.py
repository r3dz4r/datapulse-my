#!/usr/bin/env python3
"""Verify every archived daily receipt against its own Git object, offline."""
from __future__ import annotations

import sys
from pathlib import Path
import subprocess as sp

from replay import AUDIT, ORIGINAL, RUNS, git, load, originals, require, save, sha

sys.path.insert(0, str(Path.cwd()))
from scripts.health_policy import strict_json
from scripts.observation_verify import verify_day_receipt

originals()
source = ORIGINAL / "main-receipts-day.json"
registry = ORIGINAL / "probe-public-keys.json"
health = ORIGINAL / "receipt-bound-health.json"
ref = load(ORIGINAL / "receipt-bound-check.json")
require(source.read_bytes() == git("show", AUDIT + ":observation-receipts/days/2026-12-31.json"), "day bytes")
require(health.read_bytes() == git("show", ref["artifact_commit"] + ":" + ref["artifact_path"]), "sample")
commands = {
    "historical-receipt": ["scripts/observation_verify.py", "--day-file", source,
                           "--receipt-id", ref["receipt_id"], "--registry", registry,
                           "--health", health, "--require-health-binding"],
    "external-self-test": ["scripts/verify_external.py", "--self-test"],
}
write = sys.argv[1:] == ["--write"]
for name, args in commands.items():
    p = sp.run([sys.executable, *args], capture_output=True, check=True)
    require(p.stdout and not p.stderr, f"{name} streams")
    path = RUNS / (name + ".txt")
    if write:
        path.write_bytes(p.stdout)
    require(p.stdout == path.read_bytes(), name)
day = load(source)
items = []
for receipt in day["receipts"]:
    claims = receipt["payload"]
    require(claims["artifact_path"] == "health/latest.json", "unexpected path")
    raw = git("show", claims["artifact_commit"] + ":" + claims["artifact_path"])
    errors, checked, linked = verify_day_receipt(day, registry=load(registry),
                                                  receipt_id=receipt["receipt_id"], health=strict_json(raw))
    require(not errors and receipt == checked, f"{receipt['receipt_id']} {errors}")
    items.append(dict(receipt_id=receipt["receipt_id"], artifact_commit=claims["artifact_commit"],
                      raw_sha256=sha(raw), normalized_digest=claims["health_artifact_sha256"],
                      day_linkage_checked=linked, errors=errors))
require(len({x["receipt_id"] for x in items}) == len(items) == 28, "receipt accounting")
out = RUNS / "history.json"
if write:
    save(out, items)
require(load(out) == items, "historical evidence drift")
print(f"Verified {len(items)} signatures and historical bindings, "
      f"{sum(x['day_linkage_checked'] for x in items)} predecessor checks, no external head supplied")
