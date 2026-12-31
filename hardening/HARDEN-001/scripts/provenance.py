#!/usr/bin/env python3
"""Validate recorded public observations against immutable local objects. No network."""
from __future__ import annotations

from datetime import datetime, timedelta
import gzip
import importlib.metadata as metadata
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess as sp
import sys
import tempfile

from replay import AUDIT, MAIN, BASE, CODE, RUNS, W, ORIGINAL, DIGESTS, git, load, originals, require, save, sha

INITIAL = "7ff22fcba2c4e60254a1c015e6c91dbb747d0dd8"
OBSERVED_MAIN = "e7303b0f4105ae0433f16e6a9debd6c9df47c026"
RC2 = "892420d7bfe9a5a6687948927db7a56edadf6795"
MCP_FILES = ["mcp/server.py", "scripts/gen_per_dataset_receipt.py", "scripts/verify_per_dataset_receipt.py"]
URLS = {"health": "https://www.data-pulse.my/health/latest.json",
        "publication": "https://www.data-pulse.my/publication-identity.json",
        "version": "https://mcp.data-pulse.my/version"}


def environment() -> dict:
    return dict(python=sys.version, executable=sys.executable, platform=platform.platform(),
                packages={p: metadata.version(p) for p in ["pytest", "cryptography", "fastmcp", "jsonschema",
                                                          "httpx", "requests", "pydantic", "anyio"]},
                tools={tool: [shutil.which(tool), sp.check_output([tool, "--version"], text=True).splitlines()[0]]
                       for tool in ("jq", "curl", "node", "bash", "git")})


def compare(pin: str, identity: dict, received: bytes) -> dict:
    accepted = identity["accepted_main_commit"]
    data = git("show", accepted + ":health/latest.json")
    require(data == received and sha(data) == identity["data_health_sha256"], "served digest")
    require(sha(git("show", accepted + ":datapulse.json")) == identity["manifest_sha256"], "manifest")
    signed = gzip.decompress(git("show", accepted + ":" + identity["health_snapshot_ref"]))
    require(sha(signed) == identity["health_sha256"], "signed snapshot")
    require(json.loads(signed)["checked_at"] == identity["signed_observed_at"], "signed clock")
    require(not git("diff", AUDIT, pin, "--", "mcp", "scripts"), "source changed")
    pinned = git("show", pin + ":health/latest.json")
    result = {"main": pin, "accepted": accepted, "signed_sha256": sha(signed),
              "signed_checked_at": identity["signed_observed_at"], "manifest_sha256": identity["manifest_sha256"]}
    for name, body in (("main", pinned), ("served", data)):
        snapshot = json.loads(body)
        records = snapshot["datasets"]
        require(len({r["dataset_id"] for r in records}) == len(records) == identity["dataset_count"], name)
        result[name + "_snapshot"] = dict(checked_at=snapshot["checked_at"], count=len(records), sha256=sha(body))
    t1, t2 = [datetime.fromisoformat(result[k + "_snapshot"]["checked_at"]) for k in ("main", "served")]
    require(result["served_snapshot"]["checked_at"] == identity["data_observed_at"], "observation clock")
    result["main_ahead_seconds"] = int((t1 - t2).total_seconds())
    result["intervening_health_commits"] = git("log", "--format=%H", accepted + ".." + pin,
                                                "--", "health/latest.json").decode().splitlines()
    return result


def stamp() -> dict:
    version = load(ORIGINAL / "live-mcp-version.json")
    source = version["source"]
    script = git("show", source["commit"] + ":mcp/server.py").decode()
    for key, field in [("SHA", "commit"), ("DATE", "commit_date")]:
        pattern = r'(os.getenv\("DATAPULSE_MCP_SOURCE_' + key + r'", ")[^"]+(")'
        script, n = re.subn(pattern, lambda m: m[1] + source[field] + m[2], script)
        require(n == 1, key)
    require(sha(script.encode()) == version["artifact"]["sha256"] and
            len(script.encode()) == version["artifact"]["bytes"], "stamp")
    ad = (ORIGINAL / "live-mcp-ad.json").read_bytes()
    for rev in (AUDIT, MAIN, OBSERVED_MAIN):
        require(ad == git("show", rev + ":mcp.json"), "advertisement bytes")
    require(json.loads(ad)["server"]["source_commit_sha"] == source["commit"], "ad source")
    return dict(source=source, reconstructed_sha256=sha(script.encode()), bytes=len(script.encode()),
                advertisement_sha256=sha(ad), advertisement_check="archived public vs Git only")


def discovery() -> dict:
    revision, date = git("log", "-1", "--format=%H %cs", CODE, "--", *MCP_FILES).decode().split()
    with tempfile.TemporaryDirectory(dir=W) as folder:
        paths = ["config", "datapulse.json", "health.schema.json", "mcp.schema.json", "agent.schema.json",
                 "README.md", "llms.txt", "docs/mcp-deploy.md"]
        sp.run(["tar", "-xf", "-", "-C", folder], input=git("archive", CODE, *paths), check=True)
        cmd = [sys.executable, "scripts/gen_mcp_reference.py", "--root", folder, "--source-commit-sha",
               revision, "--source-commit-date", date]
        sp.run(cmd, check=True)
        sp.run(cmd + ["--check"], check=True)
        document = load(Path(folder) / "mcp.json")
    reference = load(ORIGINAL / "live-mcp-ad.json")
    reference["server"].update(source_commit_sha=revision, source_commit_date=date)
    require(document == reference, "discovery changed outside source markers")
    keys = {"readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"}
    require(all(keys <= set(t["annotations"]) for t in document["tools"]), "missing annotations")
    return dict(commit=revision, date=date, tools=len(document["tools"]), only_source_markers_changed=True)


def time_controls() -> list:
    funcs = []
    for rev in (AUDIT, MAIN, CODE):
        namespace = {"__name__": "gate"}
        exec(compile(git("show", rev + ":scripts/publication_freshness_gate.py"), rev, "exec"), namespace)
        funcs.append(namespace["deployment_age_verdict"])
    cases = []
    for date, bound in (("9999-01-01", 87649392), ("9999-01-01", 87640656), ("9999-12-31", 87649392)):
        start = "0001-01-01T00:00:00Z"
        for suffix in ("", ".000001"):
            end = date + "T00:00:00" + suffix + "Z"
            elapsed = datetime.fromisoformat(end) - datetime.fromisoformat(start)
            expected = "stale" if elapsed > timedelta(hours=bound) else "fresh"
            verdicts = [f(start, end, bound) for f in funcs]
            require(verdicts == ["fresh", "fresh", expected], end)
            cases.append(dict(start=start, end=end, bound_hours=bound, elapsed_microseconds=elapsed // timedelta(microseconds=1),
                              expected=expected, audited=verdicts[0], main=verdicts[1], candidate=verdicts[2]))
    return cases


def observations(write: bool) -> dict:
    if not write:
        return load(RUNS / "provenance.json")["gets"]
    results = {}
    for name, url in URLS.items():
        def read(ext: str) -> str:
            return (W / "public" / (name + "." + ext)).read_text().strip()
        raw = (W / "public" / (name + ".json")).read_bytes()
        require(read("status") == f"200 {len(raw)}" and read("exit") == "0" and not read("stderr"), name)
        results[name] = dict(url=url, start=read("start"), bytes=len(raw), sha256=sha(raw),
                             status=200, exit=0, stderr="")
    return results


if __name__ == "__main__":
    originals()
    write = sys.argv[1:] == ["--write"]
    require(git("rev-parse", MAIN + "^").decode().strip() == AUDIT, "audit lineage")
    require(git("merge-base", INITIAL, OBSERVED_MAIN).decode().strip() == BASE, "merge base")
    require(git("cat-file", "-t", RC2).strip() == b"commit", "RC2")
    require(not git("diff", AUDIT, MAIN, "--", "scripts", "mcp"), "baseline source drift")
    require(not git("diff", CODE, "--", "scripts", "mcp"), "candidate source drift")
    public = load(RUNS / "publication.json")
    gets = observations(write)
    served = git("show", public["accepted_main_commit"] + ":health/latest.json")
    for name, body in (("version", (ORIGINAL / "live-mcp-version.json").read_bytes()),
                       ("health", served), ("publication", (RUNS / "publication.json").read_bytes())):
        require(gets[name]["sha256"] == sha(body) and gets[name]["bytes"] == len(body)
                and gets[name]["url"] == URLS[name] and gets[name]["status"] == 200
                and gets[name]["exit"] == 0 and not gets[name]["stderr"], name)
    result = dict(gets=gets, original_sha256=DIGESTS, initial=INITIAL, code=CODE, base=BASE, rc2_reference=RC2,
                  diff=git("diff", "--shortstat", AUDIT, MAIN).decode().strip(),
                  pinned_main=MAIN, pinned_snapshot=json.loads(git("show", MAIN + ":health/latest.json"))["checked_at"],
                  historical=compare(AUDIT, load(ORIGINAL / "live-publication.json"),
                                     (ORIGINAL / "live-health-repeat.json").read_bytes()),
                  repeated=compare(OBSERVED_MAIN, public, served), stamp=stamp(), discovery=discovery(),
                  deployment_age=time_controls())
    if write:
        save(RUNS / "provenance.json", result)
        save(RUNS / "environment.json", environment())
    require(result == load(RUNS / "provenance.json"), "provenance drift")
    print("Provenance checks passed", result["repeated"]["main_ahead_seconds"], "seconds to sampled main")
