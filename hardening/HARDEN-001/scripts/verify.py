#!/usr/bin/env python3
"""Check package coverage, integrity and independently rerun offline invariants."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import zipfile

from package import ARCHIVE, LIST, PATCH, SUMS, archive_bytes, checksums, patch, paths, payload
from replay import BASE, CODE, H, RUNS, W, assess, git, load, originals, require, sha


def verify_archive(digest: str | None) -> None:
    originals()
    files = payload()
    require(LIST.read_text() == paths(files), "changed-file inventory")
    require(PATCH.read_bytes() == patch(files), "patch drift")
    files.append(PATCH)
    require(checksums([*files, ARCHIVE]) == SUMS.read_bytes(), "detached manifest")
    raw = ARCHIVE.read_bytes()
    require(digest is None or digest == sha(raw), "external digest mismatch")
    sp.run(["sha256sum", "--check", "--quiet", "SHA256SUMS"], cwd=H, check=True)
    sp.run(["unzip", "-t", ARCHIVE], check=True, stdout=sp.PIPE)
    with zipfile.ZipFile(ARCHIVE) as z:
        inventory = {str(p.relative_to(H)): p for p in files}
        require(z.testzip() is None and len(z.namelist()) == len(inventory)+1
                and set(z.namelist()) == set(inventory) | {"SHA256SUMS"}, "ZIP coverage")
        for name, p in inventory.items():
            require(z.read(name) == p.read_bytes(), name)
        require(z.read("SHA256SUMS") == checksums(files), "internal manifest")
    with tempfile.TemporaryDirectory(dir=W) as temp:
        other = Path(temp) / "repeat.zip"
        archive_bytes(files, checksums(files), other)
        require(other.read_bytes() == raw, "nondeterministic ZIP")
    if git("rev-parse", "HEAD").decode().strip() != CODE:
        committed = git("diff", "--name-only", BASE, "HEAD", "--", ".", ":!hardening/HARDEN-001/original-evidence").decode()
        require(sorted(committed.splitlines()) == LIST.read_text().splitlines(), "committed scope")
        require(not git("diff", "HEAD", "--", "scripts", "mcp", str(H)), "uncommitted drift")
    print("ZIP", len(files) + 1, "members", len(raw), "bytes", sha(raw), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sha256", help="digest recorded independently from this package")
    parser.add_argument("--archive-only", action="store_true", help="integrity and patch checks only")
    args = parser.parse_args()
    verify_archive(args.sha256)
    if not args.archive_only:
        assess(RUNS)
        for name in ("controls", "matrix", "collectors", "limits", "history", "reconcile", "provenance", "results"):
            run = sp.run([sys.executable, H / "scripts" / (name + ".py")])
            if run.returncode:
                raise SystemExit(f"{name} failed, exit {run.returncode}")
        print("Offline evidence checks passed. Full pytest execution is a separate command.")
