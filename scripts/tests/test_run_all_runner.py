from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

RUNNER = Path(__file__).resolve().with_name("run-all.sh")
REPO_ROOT = RUNNER.parents[2]


def test_runner_exists_and_is_executable() -> None:
    assert RUNNER.is_file()
    assert os.access(RUNNER, os.X_OK)


@pytest.mark.parametrize(
    ("args", "status"),
    [
        pytest.param((), 0, id="unfiltered"),
        pytest.param(("-q", "-k", "two words"), 5, id="caller-arguments-and-status"),
        pytest.param((), 1, id="test-failure"),
    ],
)
def test_runner_passes_both_trees_and_pytest_status(
    tmp_path: Path, args: tuple[str, ...], status: int
) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for command in ("bash", "dirname"):
        executable = shutil.which(command)
        assert executable is not None
        (bin_dir / command).symlink_to(executable)

    python_stub = bin_dir / "python3"
    python_stub.write_text(
        f"#!/bin/sh\nprintf '%s\\0' \"$PWD\" \"$@\"\nexit {status}\n",
        encoding="utf-8",
    )
    python_stub.chmod(0o755)

    result = subprocess.run(
        [RUNNER, *args],
        cwd=tmp_path,
        env={"PATH": str(bin_dir)},
        capture_output=True,
        check=False,
        timeout=10,
    )

    assert result.returncode == status, result.stderr
    assert result.stdout.split(b"\0") == [
        os.fsencode(value)
        for value in (REPO_ROOT, "-m", "pytest", "scripts/tests/", "mcp/tests/", *args, "")
    ]
