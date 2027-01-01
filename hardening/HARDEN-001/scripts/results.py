#!/usr/bin/env python3
"""Tie the fixed acceptance line, independent collection and recorded outputs together."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import re
import shlex
import subprocess as sp
import sys

from controls import inspect_saved
from replay import AUDIT, BASE, CODE, H, ORIGINAL, RUNS, W, assess, git, load, originals, require, save, sha

LINE = H / "scripts/acceptance.sh"
LINE_HASH = "9d13ce6e4c94ef88063c903583614bcea24048e2070f489ec2a4999afb39f43e"
NODES_HASH = "9eab300f5cd5421ff32e60e684c1b502fc05707617eac466864b349d28ae9eea"
OUT = H / "HARDEN-001-REGRESSION-RESULTS.json"


def dimensions(value: object, depth: int = 0) -> tuple[int, int]:
    if not isinstance(value, (dict, list)):
        return 0, depth
    keys = [len(k.encode()) for k in value] if isinstance(value, dict) else []
    children = value.values() if isinstance(value, dict) else value
    sizes = [dimensions(item, depth+1) for item in children]
    return max([0, *keys, *(k for k, _ in sizes)]), max([depth+1, *(d for _, d in sizes)])


def check_sizes() -> None:
    measured = {}
    for key, raw in [("audited_snapshot", (ORIGINAL / "main-health.json").read_bytes()),
                     ("audited_manifest", git("show", AUDIT + ":datapulse.json")),
                     ("archived_day", (ORIGINAL / "main-receipts-day.json").read_bytes()),
                     ("first_served", (ORIGINAL / "live-health.json").read_bytes()),
                     ("repeat_served", (ORIGINAL / "live-health-repeat.json").read_bytes())]:
        data = json.loads(raw)
        max_key, levels = dimensions(data)
        measured[key] = dict(raw_sha256=sha(raw), size=len(raw), max_key_bytes=max_key, levels=levels)
        if data.get("checked_at"):
            measured[key].update(checked_at=data["checked_at"], datasets=len(data["datasets"]),
                                 unique=len({row["dataset_id"] for row in data["datasets"]}))
    require(measured == load(RUNS / "dimensions.json"), "size measurement drift")


def collect(files: list, write: bool) -> list:
    if write and (W / "candidate-collection.stdout").is_file():
        raw = (W / "candidate-collection.stdout").read_bytes()
    else:
        p = sp.run([sys.executable, "-m", "pytest", "--collect-only", "-q", *files], capture_output=True, check=True)
        require(not p.stderr, "collection diagnostics")
        raw = p.stdout
    ids, tail = raw.split(b"\n\n")
    require(sha(ids) == NODES_HASH and tail.startswith(b"2835 tests collected in "), "collection drift")
    nodes = ids.decode().splitlines()
    require(len(set(nodes)) == len(nodes) == 2835 and
            set(files) - {n.split("::")[0] for n in nodes} == {"scripts/tests/generator_harness.py"}, "inventory")
    return nodes


def shell_runs() -> list[dict]:
    records = load(RUNS / "shell-individual.json")
    names = re.findall(r"&& bash (scripts/tests/\S+\.sh)", LINE.read_text())
    require([row["script"] for row in records] == names and len(set(names)) == 11, "shell inventory")
    since = datetime.fromisoformat(git("show", "-s", "--format=%cI", CODE).decode().strip())
    for index, row in enumerate(records):
        require(since <= datetime.fromisoformat(row["start"]) < datetime.fromisoformat(row["end"]),
                "stale standalone shell result")
        since = datetime.fromisoformat(row["end"])
        require(type(row["exit"]) is int and row["exit"] == 0, "shell exit")
        # The first script simulates a missing browser tab, including a single retry.
        warning = "Browser check failed for browser-fixture; retrying once\n"
        require(row["stderr"] == (warning if index == 0 else ""), "shell diagnostic")
    require(sha("".join(row["stdout"] for row in records).encode()) ==
            "4f9721322afd678f3cd40b08561b8beeac6f2340a708e89936177f2cc3cb6333", "standalone shell streams")
    return records


def check_acceptance(write: bool, streams: Path = RUNS) -> dict:
    require(sha(LINE.read_bytes()) == LINE_HASH, "acceptance command drift")
    command = LINE.read_text().splitlines()[1]
    files = shlex.split(command.split("pytest -q ")[1].split("  &&")[0])
    shell = re.findall(r"&& bash (scripts/tests/\S+\.sh)", command)
    require(len(files) == len(set(files)) == 175 and len(shell) == len(set(shell)) == 11, "path accounting")
    if not all((streams / f"acceptance.{part}").is_file() for part in ("start", "stdout", "stderr", "exit", "end")):
        raise SystemExit("BLOCKED: full acceptance has no complete set of recorded streams and exit status")
    require((streams / "acceptance.exit").read_text() == "0\n", "acceptance nonzero")
    start, end = [(streams / ("acceptance." + s)).read_text().strip() for s in ("start", "end")]
    commit_at = git("show", "-s", "--format=%cI", CODE).decode().strip()
    require(datetime.fromisoformat(commit_at) <= datetime.fromisoformat(start) < datetime.fromisoformat(end),
            "stale acceptance")
    nodes = collect(files, write)
    stdout = (streams / "acceptance.stdout").read_text()
    stderr = (streams / "acceptance.stderr").read_text()
    lines = stdout.splitlines()
    marks = ""
    for line in lines:
        match = re.fullmatch(r"([.s]+)\s+\[\s*\d+%\]", line)
        if not match:
            break
        marks += match[1]
    require(len(marks) == len(nodes), "unaccounted tests")
    skipped = [name for status, name in zip(marks, nodes, strict=True) if status == "s"]
    require(f"{marks.count('.')} passed, {len(skipped)} skipped" in stdout, "summary mismatch")
    history_nodes = [name for name in nodes if name.startswith((
        "scripts/tests/test_failure_corpus_format.py::test_cross_family_corpus_baseline",
        "scripts/tests/test_gen_as_of.py::test_real_", "scripts/tests/test_verify_source_cards.py::"))]
    require(len(history_nodes) == 9 and skipped == history_nodes, "unexpected skip inventory")
    require((RUNS / "history-skips.exit").read_text() == "0\n"
            and not (RUNS / "history-skips.stderr").read_bytes()
            and (RUNS / "history-skips.stdout").read_text().count("SKIPPED [1]") == len(history_nodes),
            "missing skip evidence")
    require(lines[-1] == "repo-suite-policy-skip scripts/tests/test_openwiki_snapshot.sh", "missing terminal marker")
    for marker in ("Probe adapter tests passed.", "check.sh comparison mode passed", "test_check_parquet_shape: ok",
                   "PASS: derive-on-merge:", "NPRA probe tests passed.", "test_parquet_shape: ok",
                   "PASS: post-publish ancestor skips detach and restore", "PASS: spool stuck quarantine",
                   "refresh_chain_head.sh tests passed.", "repository suite resolves from the tree under test: PASS"):
        require(marker in stdout, f"missing shell marker {marker}")
    independent = shell_runs()
    require(stderr == "".join(row["stderr"] for row in independent), "unexpected acceptance stderr")
    expected = "".join(row["stdout"] for row in independent) + lines[-1] + "\n"
    require(stdout.endswith(expected), "chained and standalone shell output differ")
    return dict(commit=CODE, command=command, start=start, end=end, exit=0,
                python_paths=len(files), collected=len(nodes), ordered_nodeids_sha256=NODES_HASH,
                pytest_passed=marks.count("."), pytest_skipped=skipped, pytest_failed=0,
                shell_passed=shell, policy_skip=["scripts/tests/test_openwiki_snapshot.sh"],
                excluded_wrapper="scripts/tests/test_shell_suite.py",
                stdout_sha256=sha(stdout.encode()), stderr_sha256=sha(stderr.encode()))


def measurements() -> dict:
    originals()
    require(not git("diff", CODE, "--", "scripts", "mcp"), "code drift")
    require(git("diff", "--name-only", BASE, CODE, "--", "scripts", "mcp") ==
            (RUNS / "candidate-files.txt").read_bytes(), "source inventory")
    check_sizes()
    probes = assess(RUNS)
    controls = inspect_saved()
    history = load(RUNS / "history.json")
    require(len(history) == 28 and all(x["errors"] == [] for x in history), "historical signatures")
    for name in ("boundary", "controls", "mcp", "preview-all"):
        start, end = [datetime.fromisoformat((RUNS / f"{name}.{part}").read_text().strip())
                      for part in ("start", "end")]
        require(datetime.fromisoformat(git("show", "-s", "--format=%cI", CODE).decode().strip()) <= start < end,
                "stale " + name)
        require((RUNS / f"{name}.exit").read_bytes() == b"0\n"
                and not (RUNS / f"{name}.stderr").read_bytes(), name + " exit or diagnostic")
    names = re.findall(r"^(mcp/tests/.*) PASSED", (RUNS / "mcp.stdout").read_text(), re.M)
    require(len(names) == len(set(names)) == 351 and (RUNS / "mcp.exit").read_text() == "0\n"
            and not (RUNS / "mcp.stderr").read_bytes(), "MCP run")
    require("15 passed, 41 deselected" in (RUNS / "preview-all.stdout").read_text()
            and (RUNS / "preview-all.exit").read_text() == "0\n" and not (RUNS / "preview-all.stderr").read_bytes(),
            "isolated preview verification")
    require("114 passed" in (RUNS / "boundary.stdout").read_text(), "boundary run")
    require((RUNS / "candidate-raw.exit").read_text() == "1\n" and not (RUNS / "candidate-raw.json").read_bytes()
            and "NameError: name '_dataset_index'" in (RUNS / "candidate-raw.stderr").read_text(), "raw harness")
    return dict(code=CODE, merge_base=BASE, environment=load(RUNS / "environment.json"),
                probes=probes, candidate_raw_ast={"exit": 1, "status": "incomplete", "adapter": "scripts/adapter.py"},
                standalone_shell_passed=[row["script"] for row in shell_runs()],
                historical_signatures_and_bindings=len(history),
                reconciliation=load(RUNS / "reconciliation.json"),
                loopback_observations=load(RUNS / "collectors.json"), byte_limit=load(RUNS / "limits.json"),
                additional_runs_overlap=True,
                controls=controls["totals"], result_corruptions_rejected=len(controls["negative_controls"]),
                mcp=dict(revision=CODE, command="python3 -m pytest mcp/tests/ -v", passed=len(names), exit=0),
                preview=dict(revision=CODE, passed=15, deselected=41, exit=0, command="python3 -m pytest -q "
                             "scripts/tests/test_preview_served_verification.py -k "
                             "'two_source_served_health_attribution or receipt_coverage_preserves_accepted_report_age_gate "
                             "or receipt_cannot_cover_unattributable_served_bytes'"),
                boundary=dict(revision=CODE, passed=114, exit=0, command="python3 -m pytest -q "
                              "scripts/tests/test_generate_profiles.py scripts/tests/test_gen_okf_bundle.py "
                              "scripts/tests/test_robots_compliance.py scripts/tests/test_observation_receipt.py "
                              "scripts/tests/test_observation_verify.py"),
                deployment_authorisation="NOT AUTHORISED")


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["--write"]), "unknown results argument")
    writing = sys.argv[1:] == ["--write"]
    result = measurements()
    result["acceptance"] = check_acceptance(writing)
    if writing:
        save(OUT, result)
    require(json.dumps(load(OUT), sort_keys=True) == json.dumps(result, sort_keys=True), "regression drift")
    print(result["acceptance"]["pytest_passed"], "passed,", len(result["acceptance"]["pytest_skipped"]), "skipped")
