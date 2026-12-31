#!/usr/bin/env python3
"""Capture and verify the exact selection separately, preserving the archived evidence."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import subprocess as sp
import tempfile

from results import CODE, LINE, LINE_HASH, W, check_acceptance, git, measurements, require, save, sha


def capture() -> Path:
    require(sha(LINE.read_bytes()) == LINE_HASH, "changed acceptance command")
    destination = Path(tempfile.mkdtemp(dir=W, prefix="acceptance-"))
    print("Writing", destination, flush=True)
    prefix = destination / "acceptance"
    prefix.with_suffix(".start").write_text(datetime.now(timezone.utc).isoformat() + "\n")
    with prefix.with_suffix(".stdout").open("wb") as out, prefix.with_suffix(".stderr").open("wb") as err:
        run = sp.run(["bash", LINE], stdout=out, stderr=err)
    prefix.with_suffix(".exit").write_text(str(run.returncode) + "\n")
    prefix.with_suffix(".end").write_text(datetime.now(timezone.utc).isoformat() + "\n")
    require(run.returncode == 0, f"acceptance exit {run.returncode}, see {destination}")
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recorded", type=Path, help="check a completed capture without running the suite again")
    args = parser.parse_args()
    info = measurements()
    target = args.recorded or capture()
    require(not git("diff", CODE, "--", "scripts", "mcp"), "candidate drift during execution")
    info["acceptance"] = result = check_acceptance(False, target)
    output = Path(tempfile.mkdtemp(dir=W, prefix="checked-")) / "regression.json"
    save(output, info)
    print(output, result["pytest_passed"], "passed,", len(result["pytest_skipped"]), "skipped,",
          len(result["shell_passed"]), "shell scripts passed")
