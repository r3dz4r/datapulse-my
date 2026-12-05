#!/usr/bin/env python3
"""Keep emitted shape bases within the health schema vocabulary."""
from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_emitted_shape_bases_are_in_health_schema() -> None:
    schema = json.loads((ROOT / "health.schema.json").read_text(encoding="utf-8"))
    allowed = set(schema["properties"]["datasets"]["items"]["properties"]["shape_basis"]["enum"])
    emitters = {
        "scripts/check.sh": r'\bshape_basis(?:=|:\s*)"([^"]+)"',
        "scripts/probe_gtfs.py": r'["\']shape_basis["\']\s*(?:\]|:)\s*(?:=\s*)?["\']([^"\']+)["\']',
        "scripts/parquet_shape.py": r'^SHAPE_BASIS\s*=\s*["\']([^"\']+)["\']',
    }
    for path, pattern in emitters.items():
        source = (ROOT / path).read_text(encoding="utf-8")
        emitted = set(re.findall(pattern, source, re.MULTILINE))
        # Each explicitly named emitter must match, so a syntax change cannot silently yield no values.
        assert emitted, f"No shape basis values found in {path}"
        missing = emitted - allowed
        assert not missing, f"{path} emits shape basis values absent from health.schema.json: {sorted(missing)}"
