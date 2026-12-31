#!/usr/bin/env python3
"""Check independently collected test identities, results, streams and corruptions."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

from replay import CODE, H, RUNS, W, git, load, require, save, sha

FILES = ["scripts/tests/test_harden_evidence.py", "mcp/tests/test_harden_contract.py",
         "scripts/tests/test_verify_failure_corpus.py", "scripts/tests/test_observation_verify.py"]
COLLECTION = "2b62a17bf0ceb98bd2dfe307c28932c7346cc7147f5cbeba14f3f9bfb078e0f1"
CAPTURE = "797cb21738accd300549b136cda445e2cee64dcb330159a5985287837cc2a3e4"
TARGET = H / "HARDEN-001-ADVERSARIAL-RESULTS.json"
CMD = ["python3", "-m", "pytest", "-v", *FILES]


def expected(raw: bytes) -> list:
    nodes, tail = raw.decode().split("\n\n")
    require(sha(nodes.encode()) == COLLECTION and tail.startswith("90 tests collected in "), "collection")
    items = nodes.splitlines()
    require(len(items) == len(set(items)) == 90, "test IDs")
    return items


def parse(raw: bytes) -> list:
    lines = raw.decode().splitlines()
    require("collected 90 items" in lines[6] and re.fullmatch(r"=+ 90 passed in [0-9.]+s =+", lines[-1]),
            "incomplete test run")
    return [{"id": node, "expected": "PASSED", "actual": outcome}
            for line in lines[7:] if line.strip() and line != lines[-1]
            for node, outcome in [re.fullmatch(r"(.+) (\w+)\s+\[\s*\d+%\]", line).groups()]]


def validate(record: dict, ids: list, raw: bytes) -> None:
    require(record["commit"] == CODE and record["collection_sha256"] == COLLECTION, "wrong revision or collection")
    require(record["command"] == CMD, "different test command")
    require(type(record["exit"]) is int and record["exit"] == 0, "wrong exit")
    require(record["stderr"] == "", "unexpected stderr")
    require(record["stdout_sha256"] == sha(raw), "stream binding")
    rows = record["cases"]
    require(len(rows) == len(ids) > 0, "wrong count")
    require(len({r["id"] for r in rows}) == len(rows), "duplicate case")
    for row, node in zip(rows, ids, strict=True):
        require(set(row) == {"id", "actual", "expected"}, "missing or extra fields")
        require(row["id"] == node, "substituted node")
        require(row["expected"] == "PASSED", "incorrect expectation")
        require(row["actual"] == row["expected"], "unexpected outcome")
    require(rows == parse(raw), "result does not match actual command output")
    require(record["totals"] == {"passed": len(ids), "skipped": 0, "failed": 0}, "accounting")
    require(record["evidence"] == "controls.stdout" and (RUNS / record["evidence"]).is_file(), "missing artifact")


def negative_controls(valid: dict, ids: list, raw: bytes) -> list:
    validate(valid, ids, raw)
    changes = {
        "missing expected field": lambda x: x["cases"][3].pop("expected"),
        "wrong expectation": lambda x: x["cases"][3].update(expected="FAILED"),
        "wrong result": lambda x: x["cases"][3].update(actual="FAILED"),
        "coordinated wrong expectation and result": lambda x: x["cases"][3].update(actual="FAILED", expected="FAILED"),
        "duplicate identifier": lambda x: x["cases"][3].update(id=x["cases"][2]["id"]),
        "empty collection": lambda x: x.update(cases=[]),
        "skipped counted as passed": lambda x: x["cases"][3].update(actual="SKIPPED"),
        "incorrect accounting": lambda x: x["totals"].update(passed=91),
        "unexpected stderr": lambda x: x.update(stderr="internal failure"),
        "wrong exit code": lambda x: x.update(exit=1),
        "boolean exit": lambda x: x.update(exit=False),
        "missing artifact": lambda x: x.update(evidence="absent.stdout"),
        "stale code": lambda x: x.update(commit=git("rev-parse", CODE + "^").decode().strip()),
        "substituted collection": lambda x: x.update(collection_sha256=sha(b"other")),
        "substituted result bytes": lambda x: x.update(stdout_sha256=sha(b"other")),
        "missing case": lambda x: x["cases"].pop(),
    }
    negatives = []
    for label, mutate in changes.items():
        broken = copy.deepcopy(valid)
        mutate(broken)
        try:
            validate(broken, ids, raw)
        except ValueError as error:
            negatives.append(dict(mutation=label, expected="reject", actual="reject", diagnostic=str(error)))
        else:
            raise RuntimeError(f"mutation escaped: {label}")
    return negatives


def analyze(ids: list, raw: bytes, stderr: bytes, exit_code: int) -> dict:
    require(not git("diff", CODE, "--", "mcp", "scripts"), "source drift")
    record = dict(commit=CODE, collection_sha256=COLLECTION, command=CMD, exit=exit_code,
                  stderr=stderr.decode(), stdout_sha256=sha(raw), evidence="controls.stdout",
                  cases=parse(raw), totals={"passed": len(ids), "skipped": 0, "failed": 0})
    record["negative_controls"] = negative_controls(record, ids, raw)
    return record


def inspect_saved(write: bool = False) -> dict:
    ids = load(H / "scripts/expected-controls.json")
    require(len(ids) == 90 and sha("\n".join(ids).encode()) == COLLECTION, "invalid expected IDs")
    raw = (RUNS / "controls.stdout").read_bytes()
    require(sha(raw) == CAPTURE, "substituted or stale output")
    result = analyze(ids, raw, (RUNS / "controls.stderr").read_bytes(), int((RUNS / "controls.exit").read_text()))
    if write:
        save(TARGET, result)
    stored = load(TARGET)
    validate(stored, ids, raw)
    require(json.dumps(stored, sort_keys=True) == json.dumps(result, sort_keys=True), "adversarial evidence drift")
    return result


if __name__ == "__main__":
    if sys.argv[1:] == ["--rerun"]:
        collection = sp.run([sys.executable, "-m", "pytest", "--collect-only", "-q", *FILES],
                            capture_output=True, check=True)
        require(not collection.stderr, "collection diagnostics")
        nodes = expected(collection.stdout)
        p = sp.run([sys.executable, *CMD[1:]], capture_output=True)
        out = Path(tempfile.mkdtemp(dir=W, prefix="controls-"))
        for suffix, data in (("stdout", p.stdout), ("stderr", p.stderr), ("exit", str(p.returncode).encode())):
            (out / ("controls." + suffix)).write_bytes(data)
        checked = analyze(nodes, p.stdout, p.stderr, p.returncode)
        save(out / TARGET.name, checked)
        print(out)
    else:
        checked = inspect_saved(sys.argv[1:] == ["--write"])
    print(checked["totals"], len(checked["negative_controls"]), "mutations rejected")
