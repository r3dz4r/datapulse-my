"""Tests for non-blocking batch receipt signing."""

from __future__ import annotations

import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pytest import LogCaptureFixture, MonkeyPatch

from scripts import sign_per_dataset_receipts as signer
from scripts.sign_per_dataset_receipts import sign_receipts


def test_missing_signer_is_non_blocking_and_removes_stale_bundles(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    (data / "fuelprice.receipt.statement.json").write_text("{}\n", encoding="utf-8")
    stale = data / "fuelprice.receipt.sigstore.json"
    stale.write_text("stale", encoding="utf-8")
    result = tmp_path / "result"

    assert sign_receipts(data_dir=data, cosign="missing-cosign", result_out=result) is False
    assert result.read_text(encoding="utf-8") == "unsigned\n"
    assert not stale.exists()


def _write_receipt(data: Path, identifier: str) -> None:
    for kind in ("statement", "evidence"):
        (data / f"{identifier}.receipt.{kind}.json").write_text("{}\n", encoding="utf-8")


def test_transient_cosign_failure_retries_and_publishes(
    tmp_path: Path, monkeypatch: MonkeyPatch,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    _write_receipt(data, "births")
    result = tmp_path / "result"
    calls = 0
    pool_sizes: list[int] = []
    delays: list[float] = []

    def create_pool(*, max_workers: int) -> ThreadPoolExecutor:
        pool_sizes.append(max_workers)
        return ThreadPoolExecutor(max_workers=max_workers)

    def run(command: list[str], **kwargs: bool) -> subprocess.CompletedProcess[str]:
        nonlocal calls
        calls += 1
        assert kwargs == {"check": False, "capture_output": True, "text": True}
        bundle = Path(command[command.index("--bundle") + 1])
        assert not bundle.exists()
        if calls == 1:
            bundle.write_text("partial", encoding="utf-8")
            return subprocess.CompletedProcess(command, 1, stdout="", stderr="429 Too Many Requests")
        bundle.write_text("bundle", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://oidc.example.invalid")
    monkeypatch.setattr(signer.shutil, "which", lambda executable: executable)
    monkeypatch.setattr(signer, "ThreadPoolExecutor", create_pool)
    monkeypatch.setattr(signer.subprocess, "run", run)
    monkeypatch.setattr(time, "sleep", delays.append)

    assert sign_receipts(data_dir=data, cosign="cosign", result_out=result) is True
    assert result.read_text(encoding="utf-8") == "signed\n"
    assert (data / "births.receipt.sigstore.json").read_text(encoding="utf-8") == "bundle"
    assert calls == 2
    assert pool_sizes == [4]
    assert len(delays) == 1


def test_permanent_cosign_failure_clears_all_bundles_and_logs_diagnostic(
    tmp_path: Path, monkeypatch: MonkeyPatch, caplog: LogCaptureFixture,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    _write_receipt(data, "births")
    for identifier in ("births", "air_pollution"):
        (data / f"{identifier}.receipt.sigstore.json").write_text("stale", encoding="utf-8")
    result = tmp_path / "result"
    calls = 0
    delays: list[float] = []
    stderr_tail = "x" * 479 + "429 Too Many Requests"

    def run(command: list[str], **kwargs: bool) -> subprocess.CompletedProcess[str]:
        nonlocal calls
        calls += 1
        return subprocess.CompletedProcess(command, 1, stdout="unused stdout", stderr="discarded prefix " + stderr_tail)

    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://oidc.example.invalid")
    monkeypatch.setattr(signer.shutil, "which", lambda executable: executable)
    monkeypatch.setattr(signer.subprocess, "run", run)
    monkeypatch.setattr(time, "sleep", delays.append)

    assert sign_receipts(data_dir=data, cosign="cosign", result_out=result) is False
    assert result.read_text(encoding="utf-8") == "unsigned\n"
    assert not list(data.glob("*.receipt.sigstore.json"))
    assert calls == 3
    assert len(delays) == 2
    assert delays[0] < delays[1] <= 4
    assert "births" in caplog.text
    assert "exit code 1" in caplog.text
    assert stderr_tail in caplog.text
    assert "discarded prefix" not in caplog.text
    assert "unused stdout" not in caplog.text
