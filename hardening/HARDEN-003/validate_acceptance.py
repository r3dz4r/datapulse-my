"""Validate direct HARDEN-003 captures without executing their recorded commands."""
from __future__ import annotations

import argparse
import hashlib
import re
from datetime import timedelta
from pathlib import Path

RUNS = Path(__file__).resolve().parent / "runs"
# Pin the brief, independent ordered collection and standalone seven-script transcript.
COMMAND_SHA256 = "6617835648de4822fb5d5dc0c77992c9c999b11753144d30cb133d716c969887"
NODES_SHA256 = "96c1a504dc31870c662d9efcacc39fb2db9a1dfa659189cb9300ffc9c1d2f594"
SHELL_SHA256 = "eb353f1fa749afbeabe6394637e5a0b51ef3a7ab635ba54ac3c839b963a7082e"
SHELL_WARNING = b"Browser check failed for browser-fixture; retrying once\n"
PROGRESS = re.compile(rb"([.s]+) +\[([ 0-9]{3})%\]\n")


def validate_stdout(
    stdout: bytes, *, collected: int, shell: bytes, skipped: tuple[int, ...] = (),
    elapsed: int | None = None,
) -> int:
    """Consume every byte. Skip positions are one-based in the ordered collection."""
    if collected <= 0 or not shell:
        raise ValueError("empty collection or shell transcript")
    offset = done = 0
    actual_skips = []
    while match := PROGRESS.match(stdout, offset):
        marks, percent = match.groups()
        actual_skips.extend(done + i for i, mark in enumerate(marks, 1) if mark == ord("s"))
        done += len(marks)
        if done > collected or percent != f"{done * 100 // collected:3d}".encode():
            raise ValueError("progress percentage or count mismatch")
        offset = match.end()
    if done != collected or tuple(actual_skips) != skipped:
        raise ValueError("unaccounted tests or unexpected skips")

    summary, newline, rest = stdout[offset:].partition(b"\n")
    if not newline or rest != shell:
        raise ValueError("unexpected output or incomplete shell transcript")
    passed = collected - len(skipped)
    counts = f"{passed} passed" + (f", {len(skipped)} skipped" if skipped else "")
    duration = re.fullmatch(
        counts.encode() + rb" in ([0-9]{1,8})\.([0-9]{2})s(.*)", summary,
    )
    if not duration:
        raise ValueError("inconsistent pytest summary")
    # pytest rounds the decimal duration but truncates the optional wall clock.
    seconds, fraction, suffix = duration.groups()
    whole = int(seconds)
    # The enclosing shell includes pytest startup and the chained scripts.
    # Integer epoch captures can lose up to one second at the endpoints.
    if elapsed is not None and whole * 100 + int(fraction) > (elapsed + 1) * 100:
        raise ValueError("pytest duration exceeds the recorded interval")
    possible = (whole, whole - 1) if fraction == b"00" else (whole,)
    if suffix not in {f" ({timedelta(seconds=n)})".encode() if n >= 60 else b"" for n in possible}:
        raise ValueError("invalid pytest duration or extra diagnostic")
    return passed


def _capture(runs: Path, name: str, command: bytes, stderr: bytes) -> tuple[bytes, int]:
    def read(part: str) -> bytes:
        return (runs / f"{name}.{part}").read_bytes()

    if read("command") != command or read("exit") != b"0\n":
        raise ValueError(f"{name}: wrong command or unsuccessful exit")
    start, end = read("start"), read("end")
    if not all(re.fullmatch(rb"[1-9][0-9]*\n", stamp) for stamp in (start, end)) or int(start) >= int(end):
        raise ValueError(f"{name}: invalid execution interval")
    if read("stderr") != stderr:
        raise ValueError(f"{name}: unexpected stderr")
    return read("stdout"), int(end) - int(start)


def check_acceptance(runs: Path) -> int:
    """Check the fixed command, collection, status, diagnostics and entire chained output."""
    command = (runs / "acceptance.command").read_bytes()
    if hashlib.sha256(command).hexdigest() != COMMAND_SHA256:
        raise ValueError("acceptance command drift")
    pytest, shell_command = command.split(b"  && ", 1)
    collect = pytest.replace(b"pytest -q ", b"pytest --collect-only -q ", 1) + b"\n"
    raw, _ = _capture(runs, "collection", collect, b"")
    nodes, _, tail = raw.partition(b"\n\n")
    count = len(nodes.splitlines())
    if (hashlib.sha256(nodes).hexdigest() != NODES_SHA256
            or not re.fullmatch(fr"{count} tests collected in [0-9]+\.[0-9]{{2}}s\n".encode(), tail)):
        raise ValueError("collection drift or unexpected collection diagnostic")
    shell, _ = _capture(runs, "shell", shell_command, SHELL_WARNING)
    if hashlib.sha256(shell).hexdigest() != SHELL_SHA256:
        raise ValueError("standalone shell output drift")
    stdout, elapsed = _capture(runs, "acceptance", command, SHELL_WARNING)
    return validate_stdout(stdout, collected=count, shell=shell, elapsed=elapsed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=RUNS)
    try:
        passed = check_acceptance(parser.parse_args().runs)
    except (OSError, ValueError) as error:
        raise SystemExit(f"Acceptance rejected: {error}") from error
    print(f"Accepted {passed} pytest passes, no skips and all seven shell checks.")
