#!/usr/bin/env python3
"""Only add AST dependencies and catch the two newly expected rejections."""
from __future__ import annotations

from pathlib import Path

probe = Path(__file__).resolve().parents[1] / "work/original/audit_probes.py"
source = probe.read_text()
call = 'ns["_health_by_id"]({"datasets":[{"dataset_id":"x","status":"fresh"},{"dataset_id":"x","status":"stale"}]})'
for before, after in [
    ('names={"_health_by_id",', 'names={"_dataset_index","_parse_observation_time","_health_by_id",'),
    ('ns["_load_catalogue"]=fake_load', 'from scripts.health_policy import parse_instant\n'
     'ns["parse_instant"]=parse_instant\nns["_load_catalogue"]=fake_load'),
    (call, 'invoke(ns["_health_by_id"],' + call.split("(", 1)[1]),
    ('b=norm.normalize(ambiguous,"fuelprice_json_v1").projection_digest',
     'b=invoke(lambda: norm.normalize(ambiguous,"fuelprice_json_v1").projection_digest)'),
]:
    if source.count(before) != 1:
        raise RuntimeError("Unrecognized probe version")
    source = source.replace(before, after)
exec(compile(source, str(probe), "exec"), {"__name__": "__main__"})
