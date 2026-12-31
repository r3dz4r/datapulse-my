#!/usr/bin/env python3
"""Use the actual limit, including a valid boundary-sized dataset document."""
from __future__ import annotations

from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from replay import RUNS, W, load, require, save

sys.path.insert(0, str(Path.cwd()))
from scripts.health_policy import MAX_JSON_BYTES, MAX_KEY_BYTES, MAX_DEPTH
from scripts.observation_receipt import _json_bytes
from scripts.observation_verify import load_json

require((MAX_JSON_BYTES, MAX_KEY_BYTES, MAX_DEPTH) == (67108864, 4096, 64), "changed limits")
with TemporaryDirectory(dir=W) as tmp:
    path = Path(tmp) / "manifest.json"
    previous = Path(tmp) / "previous.json"
    previous.write_bytes(b'{"datasets":[]}')
    payload = {"datasets": [{"id": "limit", "licence": "CC BY 4.0"}]}
    raw = _json_bytes(payload)
    records = []
    with path.open("wb") as stream:
        stream.write(raw)
        # Valid JSON whitespace keeps decoded memory small at the real wire limit.
        padding = MAX_JSON_BYTES - len(raw)
        block = b" " * 65536
        for _ in range(padding // len(block)):
            stream.write(block)
        stream.write(block[:padding % len(block)])
    require(load_json(path, "manifest") == payload, "verifier boundary read")
    for size, code in ((MAX_JSON_BYTES, 0), (MAX_JSON_BYTES + 1, 2)):
        if code:
            with path.open("ab") as stream:
                stream.write(b" ")
        require(path.stat().st_size == size, "wrong input size")
        run = sp.run([sys.executable, "scripts/health_policy.py", "validate-inputs", path, previous], capture_output=True)
        require(run.returncode == code and not run.stdout, "document limit")
        require((b"exceeds byte limit" in run.stderr and b"Traceback" not in run.stderr)
                if code else not run.stderr, "size diagnostic")
        records.append(dict(bytes=size, exit=run.returncode, expected_exit=code,
                            stdout=run.stdout.decode(), stderr=run.stderr.decode()))
out = RUNS / "limits.json"
if sys.argv[1:] == ["--write"]:
    save(out, records)
require(load(out) == records, "limit controls changed")
print("Actual 64 MiB boundary and one-byte overflow checked")
