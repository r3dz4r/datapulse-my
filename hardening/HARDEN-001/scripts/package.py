#!/usr/bin/env python3
"""Build immutable outputs using a disposable Git index, without another checkout."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import zipfile

from replay import BASE, CODE, H, RUNS, W, git, originals, require, sha

PATCH = H / "HARDEN-001-CHANGESET.patch"
SUMS = H / "SHA256SUMS"
ARCHIVE = H / "HARDEN-001-EVIDENCE.zip"
LIST = RUNS / "changed-files.txt"
NAMES = {"HARDEN-001-" + suffix for suffix in (
    "EXECUTIVE-SUMMARY.md", "ROOT-CAUSE-ANALYSIS.md", "CROSS-IMPACT-MATRIX.csv",
    "FRESHNESS-POLICY-RECONCILIATION.csv", "REMEDIATION-REPORT.md",
    "REGRESSION-RESULTS.json", "ADVERSARIAL-RESULTS.json", "API-COMPATIBILITY.md",
    "PRODUCTION-READINESS.md", "ROLLBACK-PLAN.md")}


def payload() -> list[Path]:
    files = []
    for p in H.rglob("*"):
        relative = p.relative_to(H)
        if relative.parts[0] in {"work", "original-evidence"} or "__pycache__" in relative.parts:
            continue
        require(not p.is_symlink(), str(p))
        if p.is_file() and p not in (SUMS, ARCHIVE, PATCH):
            require(relative.parts[0] in NAMES | {".gitignore", "scripts", "runs"}, f"unexpected output {p}")
            files.append(p)
    require(NAMES <= {p.name for p in files if p.parent == H and p.stat().st_size}, "incomplete deliverables")
    return sorted(files)


def paths(files: list[Path]) -> str:
    source = git("diff", "--name-only", BASE, CODE, "--", "scripts", "mcp").decode().splitlines()
    names = set(source) | {str(p) for p in [*files, SUMS, ARCHIVE, PATCH, LIST]}
    return "".join(name + "\n" for name in sorted(names))


def patch(files: list[Path]) -> bytes:
    require(not git("diff", CODE, "--", "scripts", "mcp"), "candidate changed")
    with tempfile.TemporaryDirectory(dir=W) as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp).resolve() / "index"))

        def index(*args: str, data: bytes | None = None) -> bytes:
            return sp.check_output(["git", *args], env=env, input=data)

        index("read-tree", CODE)
        index("add", "--", *map(str, files))
        scope = ["--", "scripts", "mcp", *map(str, files)]
        index("diff", "--cached", "--check", BASE, *scope)
        raw = index("diff", "--cached", "--no-ext-diff", "--no-textconv", "--no-color", "--no-renames",
                    "--binary", "--full-index", "--unified=0", BASE, *scope)
        require(raw and b"original-evidence/" not in b"\n".join(
            x for x in raw.splitlines() if x.startswith(b"diff --git ")), "patch scope")
        expected = index("diff", "--cached", "--raw", "--no-abbrev", "--no-renames", BASE, *scope)
        index("read-tree", BASE)
        index("apply", "--cached", "--unidiff-zero", "--whitespace=error", "-", data=raw)
        require(index("diff", "--cached", "--raw", "--no-abbrev", "--no-renames", BASE) == expected,
                "patch replay changed paths, modes or blob identities")
        return raw


def checksums(files: list[Path]) -> bytes:
    return "".join(f"{sha(p.read_bytes())}  {p.relative_to(H)}\n" for p in sorted(files)).encode()


def archive_bytes(files: list[Path], manifest: bytes, destination: Path) -> None:
    with zipfile.ZipFile(destination, "w") as z:
        for p in sorted([*files, SUMS]):
            member = zipfile.ZipInfo(str(p.relative_to(H)), (2026, 12, 31, 0, 0, 0))
            member.create_system = 3
            member.external_attr = (0o100755 if p != SUMS and os.access(p, os.X_OK) else 0o100644) << 16
            z.writestr(member, manifest if p == SUMS else p.read_bytes(),
                       compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


if __name__ == "__main__":
    require(sys.argv[1:] == ["--build"], "use --build for local packaging")
    originals()
    LIST.write_text(paths(payload()))
    files = payload()
    PATCH.write_bytes(patch(files))
    files.append(PATCH)
    # The inner manifest cannot refer to its enclosing archive. The detached
    # manifest also covers the zip, and is checked against the inner manifest.
    archive_bytes(files, checksums(files), ARCHIVE)
    SUMS.write_bytes(checksums([*files, ARCHIVE]))
    print(ARCHIVE.resolve(), ARCHIVE.stat().st_size, sha(ARCHIVE.read_bytes()))
