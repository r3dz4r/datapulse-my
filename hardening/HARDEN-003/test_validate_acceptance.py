"""Exercise the stream grammar separately from command and capture identity checks."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from validate_acceptance import (
    RUNS,
    SHELL_WARNING,
    _capture,
    check_acceptance,
    validate_stdout,
)

# The old stream is a parser fixture only. These positions correspond to the nine
# named history skips in the independent HARDEN-002 ordered collection.
HISTORY = RUNS.parents[1] / "HARDEN-001" / "runs"
HISTORY_SKIPS = (862, 880, 881, 2779, 2780, 2781, 2782, 2783, 2784)


def _parse_history(stdout: bytes) -> int:
    records = json.loads((HISTORY / "shell-individual.json").read_bytes())
    shell = "".join(record["stdout"] for record in records).encode()
    shell += b"repo-suite-policy-skip scripts/tests/test_openwiki_snapshot.sh\n"
    return validate_stdout(stdout, collected=2835, skipped=HISTORY_SKIPS, shell=shell)


def test_historical_stream_is_a_positive_parser_control() -> None:
    assert _parse_history((HISTORY / "acceptance.stdout").read_bytes()) == 2826


@pytest.mark.parametrize("original,changed", [
    pytest.param(b"2826 passed, 9 skipped", b"1 failed, 2826 passed, 9 skipped", id="contradictory-count"),
    pytest.param(b"Probe adapter tests passed.", b"ERROR: unexpected diagnostic\nProbe adapter tests passed.",
                 id="error-before-success"),
    pytest.param(b"[100%]", b"[  1%]", id="false-final-percentage"),
    pytest.param(b"[  2%]", b"[  3%]", id="false-intermediate-percentage"),
    pytest.param(b"and restore", b"restore", id="missing-marker"),
    pytest.param(b"...", b"..", id="missing-case"),
    pytest.param(b".s", b"s.", id="moved-skip"),
    pytest.param(b"9 skipped", b"8 skipped", id="wrong-skip-count"),
    pytest.param(b"0:49:27", b"0:49:28", id="wrong-duration"),
    pytest.param(b"2826 passed", b"ERROR\n2826 passed", id="error-before-summary"),
    pytest.param(b"0:49:27)", b"0:49:27), 1 failed", id="error-after-summary"),
    pytest.param(b"snapshot.sh\n", b"snapshot.sh\nERROR\n", id="trailing-error"),
])
def test_historical_stdout_mutation_rejected(original: bytes, changed: bytes) -> None:
    pristine = (HISTORY / "acceptance.stdout").read_bytes()
    mutated = pristine.replace(original, changed, 1)
    assert mutated != pristine
    with pytest.raises(ValueError):
        _parse_history(mutated)


def test_gate_enforces_the_direct_command_exit() -> None:
    # A validator test can pass by detecting a failed run. Only the separate
    # validate_acceptance.py invocation issues an acceptance verdict.
    status = (RUNS / "acceptance.exit").read_bytes()
    if status == b"0\n":
        assert check_acceptance(RUNS) == 1319
    else:
        assert status == b"1\n"
        with pytest.raises(ValueError, match="acceptance: wrong command or unsuccessful exit"):
            check_acceptance(RUNS)


def _parse_control(runs: Path) -> int:
    # Exercise the stream grammar on a successful local run even when a failed
    # full command has stopped before the first shell script.
    command = (
        b"python3 -m pytest -q scripts/tests/test_gen_per_dataset_receipt.py "
        b"scripts/tests/test_verify_per_dataset_receipt.py scripts/tests/test_observation_pilot.py "
        b"mcp/tests/test_server.py  && " + (RUNS / "shell.command").read_bytes()
    )
    stdout, elapsed = _capture(runs, "parser-control", command, SHELL_WARNING)
    return validate_stdout(stdout, collected=202, shell=(RUNS / "shell.stdout").read_bytes(), elapsed=elapsed)


def test_passing_control_cannot_substitute_for_acceptance(tmp_path: Path) -> None:
    assert _parse_control(RUNS) == 202
    shutil.copyfile(RUNS / "parser-control.command", tmp_path / "acceptance.command")
    with pytest.raises(ValueError, match="acceptance command drift"):
        check_acceptance(tmp_path)


@pytest.fixture
def captures(tmp_path: Path) -> Path:
    for run in ("acceptance", "collection", "shell", "parser-control"):
        for path in RUNS.glob(f"{run}.*"):
            shutil.copyfile(path, tmp_path / path.name)
    return tmp_path


@pytest.mark.parametrize("original,changed", [
    (b"202 passed", b"1 failed, 202 passed"),
    (b"Probe adapter tests passed.", b"ERROR: unexpected diagnostic\nProbe adapter tests passed."),
    (b"[100%]", b"[  1%]"),
    (b"PASS: spool stuck quarantine\n", b""),
])
def test_direct_stdout_mutation_rejected(captures: Path, original: bytes, changed: bytes) -> None:
    path = captures / "parser-control.stdout"
    pristine = path.read_bytes()
    assert pristine.count(original) == 1
    path.write_bytes(pristine.replace(original, changed))
    with pytest.raises(ValueError):
        _parse_control(captures)


def test_pytest_duration_cannot_exceed_enclosing_command(captures: Path) -> None:
    start = int((captures / "parser-control.start").read_bytes())
    (captures / "parser-control.end").write_bytes(f"{start + 1}\n".encode())
    with pytest.raises(ValueError, match="duration exceeds"):
        _parse_control(captures)


@pytest.mark.parametrize("part,change", [
    ("exit", b"2\n"),
    ("exit", b"0\n1\n"),
    ("start", None),
    ("stdout", None),
    ("end", b"1\n"),
    ("stderr", SHELL_WARNING + b"ERROR: unexpected diagnostic\n"),
    ("stdout", b""),
    ("command", b"true\n"),
])
def test_incomplete_or_inconsistent_run_rejected(
    captures: Path, part: str, change: bytes | None,
) -> None:
    target = captures / f"parser-control.{part}"
    if change is None:
        target.unlink()
    else:
        assert target.read_bytes() != change
        target.write_bytes(change)
    with pytest.raises((OSError, ValueError)):
        _parse_control(captures)


@pytest.mark.parametrize("file,change,reason", [
    ("acceptance.command", b"true\n", "acceptance command drift"),
    ("collection.stdout", b"no tests collected\n", "collection drift"),
    ("collection.command", b"true\n", "collection: wrong command"),
    ("collection.stderr", b"warning\n", "collection: unexpected stderr"),
    ("shell.stdout", b"PASS: spool stuck quarantine\n", "standalone shell output drift"),
    ("shell.exit", b"1\n", "shell: wrong command or unsuccessful exit"),
])
def test_reject_changed_command_or_independent_controls(
    captures: Path, file: str, change: bytes, reason: str,
) -> None:
    (captures / file).write_bytes(change)
    with pytest.raises(ValueError, match=reason):
        check_acceptance(captures)
