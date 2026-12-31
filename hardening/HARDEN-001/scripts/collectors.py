#!/usr/bin/env python3
"""Exercise the shell collector and GTFS transports against localhost only."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import zipfile

from jsonschema import ValidationError, validate

from replay import AUDIT, RUNS, W, git, load, require, save

sys.path.insert(0, str(Path.cwd()))
from scripts import probe_gtfs

body = io.BytesIO()
with zipfile.ZipFile(body, "w") as z:
    for name in probe_gtfs.REQUIRED_STATIC_FILES:
        z.writestr(name, "start_date,end_date\n20261201,20270131\n" if name == "calendar.txt" else "id\n1\n")


class Loopback(BaseHTTPRequestHandler):
    def do_HEAD(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Content-Length", str(len(body.getvalue())))
        self.end_headers()

    def do_GET(self) -> None:
        data = body.getvalue() if self.path.startswith("/feed") else b'[{"sample":1}]'
        if self.path == "/robots.txt":
            data = b"User-agent: *\nAllow: /\n"
        self.send_response(200)
        stamp = {"/future": "Fri, 01 Jan 2027 00:00:00 GMT", "/bad": "tomorrow"}.get(
            self.path, "Thu, 31 Dec 2026 00:00:00 GMT")
        self.send_header("Last-Modified", stamp)
        self.send_header("Content-Length", str(len(data) + 5 * self.path.endswith("short")))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args: object) -> None:
        pass


def exercise(base: str, tmp: Path) -> dict:
    os.environ.update(NO_PROXY="127.0.0.1", no_proxy="127.0.0.1", CURL_HOME=str(tmp))
    expected = {"future": ("unknown-freshness", "future-last-modified", "2027-01-01T00:00:00Z", None),
                "bad": ("unknown-freshness", "invalid-last-modified", "tomorrow", None),
                "short": ("unreachable", None, None, None), "valid": ("fresh", None, "2026-12-31T00:00:00Z", 0)}
    manifest = dict(datasets=[dict(id=case, url=base + "/" + case, refresh_frequency="daily", namespace="test")
                              for case in expected])
    save(tmp / "manifest.json", manifest)
    (tmp / "health").mkdir()
    # An interrupted first-ever attempt is not a successful observation.
    # Check the rejection on both revisions before exercising prior data.
    def run(shell: Path) -> dict:
        result = sp.run(["bash", shell.resolve(), "manifest.json"], cwd=tmp,
                        env={"PATH": os.environ["PATH"], "HOME": str(tmp), "CURL_HOME": str(tmp),
                             "NO_PROXY": "127.0.0.1", "DATAPULSE_CHECKED_AT": "2026-12-31T00:00:00Z"},
                        capture_output=True, timeout=90)
        require(result.returncode == 0 and not result.stderr, str((result.returncode, result.stderr)))
        return json.loads(result.stdout)

    schema = load(Path("health.schema.json"))
    require(git("show", AUDIT + ":health.schema.json") == Path("health.schema.json").read_bytes(), "schema drift")
    save(tmp / "health/latest.json", {"datasets": []})
    save(tmp / "manifest.json", {"datasets": [item for item in manifest["datasets"] if item["id"] == "short"]})
    sp.run(["tar", "-xf", "-", "-C", tmp], input=git("archive", AUDIT, "scripts"), check=True)
    results = {}
    for name, shell in (("audited", tmp / "scripts/check.sh"), ("candidate", Path("scripts/check.sh"))):
        first = run(shell)
        [r] = first["datasets"]
        require(r["status"] == "unreachable" and r["last_checked"] is None, name)
        try:
            validate(instance=first, schema=schema)
        except ValidationError as error:
            require(error.validator == "const" and error.instance in {"unreachable", "curl request failed"}, str(error))
        else:
            raise ValueError("first-attempt failure with no measurement passed schema")
        results[name + "_first_failure"] = dict(status=r["status"], last_checked=r["last_checked"],
                                                 schema_valid=False, message=r["message"])

    save(tmp / "manifest.json", manifest)
    previous = "2026-12-30T00:00:00Z"
    save(tmp / "health/latest.json", {"datasets": [{"dataset_id": "short", "last_checked": previous,
                                                     "status": "fresh", "url": base + "/short"}]})
    document = run(Path("scripts/check.sh"))
    validate(instance=document, schema=schema)
    rows = document["datasets"]
    require(len(rows) == len(expected) and {r["dataset_id"] for r in rows} == set(expected), "shell inventory")
    for r in rows:
        case = r["dataset_id"]
        if case == "short":
            require(r["last_checked"] == previous, "failed transfer advanced the observation clock")
        value = tuple(r.get(k) for k in ("status", "status_reason", "last_modified", "staleness_days"))
        require(value == expected[case], f"{case} {value}")
        results[case] = dict(zip(["status", "reason", "last_modified", "age"], value, strict=True))
    for kind, fn in (("static", probe_gtfs.check_gtfs_static_dataset), ("realtime", probe_gtfs.check_gtfs_realtime_dataset)):
        sample = tmp / f"{kind}.bin"
        row = fn(kind, base + "/feed-short", sample, 10)
        require(row["status"] == "unreachable" and "exit 18" in row["message"] and not sample.exists(), kind)
        results[kind + "_short"] = dict(status=row["status"], reason=row["message"], sample_saved=False)
    path = tmp / "valid.zip"
    row = probe_gtfs.check_gtfs_static_dataset("static", base + "/feed", path, 10)
    require(row["status"] == "fresh" and path.read_bytes() == body.getvalue(), "valid archive")
    results["static_complete"] = dict(status=row["status"], sample_saved=True)
    return results


with TemporaryDirectory(dir=W) as scratch, ThreadingHTTPServer(("127.0.0.1", 0), Loopback) as server:
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        measured = exercise(f"http://127.0.0.1:{server.server_port}", Path(scratch).resolve())
    finally:
        server.shutdown()
        thread.join()
out = RUNS / "collectors.json"
if sys.argv[1:] == ["--write"]:
    save(out, measured)
require(load(out) == measured, "collector results changed")
print(json.dumps(measured, indent=2))
