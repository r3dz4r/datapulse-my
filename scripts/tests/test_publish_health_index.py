from __future__ import annotations

import importlib.util
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/publish_health_index.py"


def test_namespace_override_routes_all_seven_keys_without_changing_payloads(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    preview = "a" * 32
    monkeypatch.setenv("DATAPULSE_KV_NAMESPACE_ID", preview)
    monkeypatch.setattr(module, "resolve_account_id", lambda *_args: "account")
    requests = []

    def request(method, url, token, body=None, allowed_statuses=()):
        requests.append((method, url, body))
        return (404, b"") if method == "GET" else (200, b"{}")

    monkeypatch.setattr(module, "request_bytes", request)
    payloads = module.health_payloads(health)
    assert module.publish_unchanged_aware("https://api.test", "test-token", payloads) == (7, 0)
    assert len(requests) == 14
    assert all(f"/namespaces/{preview}/values/" in url for _, url, _ in requests)
    assert [body for method, _, body in requests if method == "PUT"] == list(payloads.values())
    monkeypatch.delenv("DATAPULSE_KV_NAMESPACE_ID")
    assert f"/namespaces/{module.NAMESPACE_ID}/" in module.key_url("https://api.test", "account", module.KEY)


@pytest.mark.parametrize("namespace", ["", "abc", "../production", "g" * 32])
def test_explicit_invalid_namespace_never_falls_back_to_production(
    monkeypatch: pytest.MonkeyPatch, namespace: str,
) -> None:
    module = _module()
    monkeypatch.setenv("DATAPULSE_KV_NAMESPACE_ID", namespace)
    with pytest.raises(module.PublishError, match="namespace"):
        module.key_url("https://api.test", "account", module.KEY)


def test_oversized_artifact_compacts_without_changing_data_or_keys(monkeypatch, tmp_path: Path) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    history = tmp_path / "history_daily.json"
    history.write_text(json.dumps({"datasets": ["sample"]}) + " " * 4096)
    monkeypatch.setattr(module, "MAX_KV_VALUE_BYTES", 2048, raising=False)

    payloads = module.health_payloads(health)

    assert len(payloads) == 7
    assert all(len(payload) <= 2048 for payload in payloads.values())
    for name in module.HEALTH_ARTIFACTS:
        original = (tmp_path / name).read_bytes()
        expected = json.loads(original)
        if name == "latest.json":
            expected["datasets"] = [{k: v for k, v in row.items() if k != "quality_profile"} for row in expected["datasets"]]
        assert json.loads(payloads[f"health/{name}"]) == expected
        if name not in ("latest.json", "history_daily.json"):
            assert payloads[f"health/{name}"] == original
    compact = payloads["health/history_daily.json"]
    assert json.loads(payloads[module.KEY])[module.ARTIFACTS_FIELD]["health/history_daily.json"] == {
        "sha256": hashlib.sha256(compact).hexdigest(), "bytes": len(compact),
    }
    assert payloads == module.health_payloads(health)


def test_latest_kv_projection_preserves_rows_and_metadata_without_quality_profiles() -> None:
    module = _module()
    health = ROOT / "health/latest.json"
    original_bytes = health.read_bytes()
    original = json.loads(original_bytes)

    payload = module.health_payloads(health)["health/latest.json"]
    published = json.loads(payload)

    assert len(payload) < 4 * 1024 * 1024
    assert len(published["datasets"]) == len(original["datasets"])
    assert published == {
        **original,
        "datasets": [{k: v for k, v in row.items() if k != "quality_profile"} for row in original["datasets"]],
    }
    assert any("quality_profile" in row for row in original["datasets"])
    assert health.read_bytes() == original_bytes
    assert module.health_payloads(health)["health/latest.json"] == payload


def test_artifact_still_over_kv_limit_fails_before_network(monkeypatch, tmp_path: Path, capsys) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    (tmp_path / "history_daily.json").write_text(json.dumps({"large": "x" * 4096}))
    monkeypatch.setattr(module, "MAX_KV_VALUE_BYTES", 2048, raising=False)

    def no_network(*args):
        raise AssertionError("oversized values must fail before credential lookup or network I/O")

    monkeypatch.setattr(module, "read_token", no_network)
    assert module.main(["--health", str(health)]) == 1
    assert "health/history_daily.json exceeds KV value limit" in capsys.readouterr().err


def test_daily_history_keeps_newest_complete_days_within_target(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    dates = ["2026-09-01", "2026-09-02", "2026-09-03"]
    history = {
        "schema": "datapulse/v1/health-history-daily",
        "retention_days": 7,
        "compacted_cycles": [f"{day}T12:00" for day in dates],
        "aggregates": [
            {"dataset_id": dataset, "date": day, "evidence": "x" * 400}
            for dataset in ("alpha", "beta") for day in dates
        ],
    }
    source = tmp_path / "history_daily.json"
    source.write_text(json.dumps(history, indent=2), encoding="utf-8")
    monkeypatch.setattr(module, "DAILY_HISTORY_TARGET_BYTES", 1200)

    payloads = module.health_payloads(health)
    published = json.loads(payloads["health/history_daily.json"])

    assert len(payloads["health/history_daily.json"]) <= 1200
    assert published["retention_days"] == 7
    assert published["compacted_cycles"] == ["2026-09-03T12:00"]
    assert published["aggregates"] == [row for row in history["aggregates"] if row["date"] == dates[-1]]
    assert json.loads(source.read_text(encoding="utf-8")) == history
    assert json.loads(payloads[module.KEY])[module.ARTIFACTS_FIELD]["health/history_daily.json"] == {
        "sha256": hashlib.sha256(payloads["health/history_daily.json"]).hexdigest(),
        "bytes": len(payloads["health/history_daily.json"]),
    }


@pytest.mark.parametrize("dates", [
    ["2026-10-01", "2026-10-03", "2026-10-02", "2026-10-04", "2026-10-05", "2026-10-06"],
    ["2026-10-06", "2026-10-05", "2026-10-04", "2026-10-02", "2026-10-03", "2026-10-01"],
])
def test_large_daily_history_fits_four_mib_with_only_newest_complete_days(dates: list[str]) -> None:
    module = _module()
    history = {
        "schema": "datapulse/v1/health-history-daily",
        "retention_days": 7,
        "compacted_cycles": [f"{day}T{hour}:00" for day in dates for hour in ("00", "12")],
        "aggregates": [
            {"dataset_id": dataset, "date": day, "evidence": "x" * (512 * 1024)}
            for dataset in ("alpha", "beta") for day in dates
        ],
    }
    payload = json.dumps(history).encode()
    assert len(payload) > 6 * 1024 * 1024

    result = module._published_daily_history(payload)

    assert len(result) <= 4 * 1024 * 1024
    published = json.loads(result)
    retained = {"2026-10-04", "2026-10-05", "2026-10-06"}
    assert published == {
        **history,
        "aggregates": [row for row in history["aggregates"] if row["date"] in retained],
        "compacted_cycles": [cycle for cycle in history["compacted_cycles"] if cycle[:10] in retained],
    }


def test_daily_history_below_four_mib_is_returned_byte_for_byte() -> None:
    module = _module()
    history = {
        "schema": "datapulse/v1/health-history-daily",
        "compacted_cycles": ["2026-10-29T12:00"],
        "aggregates": [{"date": "2026-10-29", "evidence": "x" * 1024}],
    }
    payload = json.dumps(history, indent=2).encode() + b"\n"

    assert module._published_daily_history(payload) == payload


def test_newest_daily_history_over_four_mib_reports_day_and_size() -> None:
    module = _module()
    newest_day = {
        "schema": "datapulse/v1/health-history-daily",
        "compacted_cycles": ["2026-10-29T12:00"],
        "aggregates": [{"date": "2026-10-29", "evidence": "x" * (4 * 1024 * 1024)}],
    }
    newest_size = len(json.dumps(newest_day, separators=(",", ":")).encode())
    history = {
        **newest_day,
        "compacted_cycles": ["2026-10-28T12:00", *newest_day["compacted_cycles"]],
        "aggregates": [{"date": "2026-10-28"}, *newest_day["aggregates"]],
    }

    with pytest.raises(module.PublishError) as error:
        module._published_daily_history(json.dumps(history).encode())

    assert "2026-10-29" in str(error.value)
    assert f"{newest_size} bytes" in str(error.value)
    assert "4194304-byte KV target" in str(error.value)


def test_target_guard_reports_key_size_and_margin_before_hard_limit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    oversized = json.dumps({"evidence": "x" * 2000}).encode()
    compact_size = len(json.dumps(json.loads(oversized), separators=(",", ":")).encode())
    (tmp_path / "drift.json").write_bytes(oversized)
    monkeypatch.setattr(module, "TARGET_KV_VALUE_BYTES", 1500)
    monkeypatch.setattr(module, "MAX_KV_VALUE_BYTES", 4000)

    with pytest.raises(module.PublishError, match=r"health/drift.json is \d+ bytes, exceeds 1500-byte KV target"):
        module.health_payloads(health)
    output = capsys.readouterr().err
    assert f"KV payload health/drift.json: {compact_size} bytes" in output
    assert f"target margin {1500 - compact_size} bytes" in output
    assert f"KV ceiling margin {4000 - compact_size} bytes" in output


def test_single_daily_group_over_target_fails_instead_of_dropping_newest_day(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    (tmp_path / "history_daily.json").write_text(json.dumps({
        "schema": "datapulse/v1/health-history-daily",
        "retention_days": 7,
        "compacted_cycles": ["2026-09-03T12:00"],
        "aggregates": [{"date": "2026-09-03", "evidence": "x" * 2000}],
    }))
    monkeypatch.setattr(module, "DAILY_HISTORY_TARGET_BYTES", 1500)

    with pytest.raises(module.PublishError, match="health/history_daily.json is .* exceeds 1500-byte KV target"):
        module.health_payloads(health)


def _module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("publish_health_index_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _health(path: Path) -> None:
    path.write_text(json.dumps({
        "schema": "datapulse/v1/health",
        "checked_at": "2026-09-13T00:00:00Z",
        "_trust_summary": {"datasets_total": 1},
        "datasets": [{
            "dataset_id": "sample", "status": "fresh", "content_freshness_date": "2026-09-12",
            "last_checked": "2026-09-13T00:00:00Z", "access_method": "api", "record_count": 7,
            "staleness_status": "fresh", "publisher": "Publisher", "category": "Category",
            "name": "Name", "url": "https://example.test", "quality_profile": {"large": True},
        }],
    }), encoding="utf-8")
    for name in (
        "history_daily.json",
        "drift.json",
        "trends.json",
        "reconciliation.json",
        "evidence-coverage.json",
    ):
        (path.parent / name).write_text(json.dumps({"name": name}), encoding="utf-8")


def test_projection_is_exactly_allowlisted_and_stable(tmp_path: Path) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)

    first = module.build_projection(health)
    second = module.build_projection(health)
    projection = json.loads(first)

    assert first == second
    assert set(projection) == {"schema", "checked_at", "_trust_summary", "datasets", module.ARTIFACTS_FIELD}
    assert set(projection["datasets"][0]) == set(module.DATASET_KEYS)
    assert not {"publisher", "category", "name", "url"} & set(projection["datasets"][0])


def test_projection_artifact_digests_cover_every_published_health_file(tmp_path: Path) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)

    projection = json.loads(module.health_payloads(health)[module.KEY])

    assert set(projection[module.ARTIFACTS_FIELD]) == {f"health/{name}" for name in module.HEALTH_ARTIFACTS}
    for name in module.HEALTH_ARTIFACTS:
        payload = module.health_payloads(health)[f"health/{name}"]
        assert projection[module.ARTIFACTS_FIELD][f"health/{name}"] == {
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
        }


def test_read_token_requires_explicit_environment_without_fallback_read(monkeypatch: object) -> None:
    module = _module()
    monkeypatch.delenv(module.TOKEN_ENV, raising=False)  # type: ignore[attr-defined]

    def fail_read(*_args: object, **_kwargs: object) -> str:
        raise AssertionError("credential lookup must not read a fallback file")

    monkeypatch.setattr(module.Path, "read_text", fail_read)  # type: ignore[attr-defined]
    try:
        module.read_token()
    except module.PublishError as exc:
        assert str(exc) == "KV credential unavailable: token is unset"
    else:
        raise AssertionError("missing explicit credential should fail safely")


def test_read_token_accepts_explicit_environment_credential(monkeypatch: object) -> None:
    module = _module()
    monkeypatch.setenv(module.TOKEN_ENV, "injected-test-token")  # type: ignore[attr-defined]

    assert module.read_token() == "injected-test-token"


def test_failure_is_explicit_and_has_a_machine_readable_verdict(tmp_path: Path) -> None:
    health = tmp_path / "latest.json"
    _health(health)
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--health", str(health), "--api-base", "http://127.0.0.1:1"],
        capture_output=True,
        text=True,
        check=False,
        env={
            "DATAPULSE_KV_WRITE": "test-token",
            "DATAPULSE_KV_PUBLICATION_STATE": str(tmp_path / "publication-state.json"),
        },
    )

    assert result.returncode == 2
    assert "health index publish failed: PublishError:" in result.stderr


def test_request_uses_operation_socket_timeout_not_connect_timeout(monkeypatch: object) -> None:
    module = _module()
    constructed: list[float] = []
    socket_timeouts: list[float] = []

    class Socket:
        def settimeout(self, timeout: float) -> None:
            socket_timeouts.append(timeout)

    class Response:
        status = 200

        def read(self) -> bytes:
            return b"ok"

    class Connection:
        sock = Socket()

        def __init__(self, _host: str, _port: int | None, timeout: float) -> None:
            constructed.append(timeout)
            self.timeout = timeout

        def connect(self) -> None:
            return None

        def request(self, *_args: object, **_kwargs: object) -> None:
            return None

        def getresponse(self) -> Response:
            return Response()

        def close(self) -> None:
            return None

    monkeypatch.setattr(module.http.client, "HTTPConnection", Connection)  # type: ignore[attr-defined]
    module.request_bytes("GET", "http://example.test/value", "token")

    assert constructed == [module.SOCKET_TIMEOUT_SECONDS]
    assert socket_timeouts == [module.SOCKET_TIMEOUT_SECONDS]


def test_publish_retries_once_after_timeout_then_succeeds(monkeypatch: object) -> None:
    module = _module()
    attempts = 0

    def publish_once(*_args: object) -> tuple[int, int]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise TimeoutError("read timed out")
        return 3, 4

    monkeypatch.setattr(module, "publish_unchanged_aware", publish_once)
    assert module.publish_unchanged_aware_with_retry("api", "token", {"key": b"value"}) == (3, 4)
    assert attempts == 2


@pytest.mark.parametrize("failure", ["timeout", "oserror", "http", "retryable", "nonretryable", "http_504"])
def test_write_failure_identifies_attempt_and_preserves_retryability(
    monkeypatch: pytest.MonkeyPatch, failure: str,
) -> None:
    module = _module()
    errors = {
        "timeout": TimeoutError("write timed out"),
        "oserror": OSError("connection failed"),
        "http": module.http.client.HTTPException("connection failed"),
        "retryable": module.PublishError("transient", retryable=True),
        "nonretryable": module.PublishError("permanent"),
        "http_504": module.PublishError("HTTP 504"),
    }
    error = errors[failure]
    monkeypatch.setattr(module, "resolve_account_id", lambda *_args: "account")
    monkeypatch.setattr(module, "read_value", lambda *_args: None)
    times = iter((10.0, 10.125))
    monkeypatch.setattr(module.time, "perf_counter", lambda: next(times))

    def fail_write(*_args: object) -> None:
        raise error

    monkeypatch.setattr(module, "publish_value", fail_write)
    with pytest.raises(Exception) as caught:
        module.publish_unchanged_aware("api", "token", {"health/latest.json": b"value"})

    message = str(caught.value)
    assert "health/latest.json" in message
    assert "5 bytes" in message
    assert "125" in message and "ms" in message
    assert module._is_retryable_error(caught.value) is (failure != "nonretryable")


def test_wrapped_write_timeout_retries_once(monkeypatch: pytest.MonkeyPatch) -> None:
    module = _module()
    attempts = 0
    monkeypatch.setattr(module, "resolve_account_id", lambda *_args: "account")
    monkeypatch.setattr(module, "read_value", lambda *_args: None)

    def write(*_args: object) -> None:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise TimeoutError("write timed out")

    monkeypatch.setattr(module, "publish_value", write)
    assert module.publish_unchanged_aware_with_retry("api", "token", {"key": b"value"}) == (1, 0)
    assert attempts == 2


def test_publish_retries_after_http_5xx(monkeypatch: object) -> None:
    module = _module()
    attempts = 0

    def publish_once(*_args: object) -> tuple[int, int]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise module.PublishError("HTTP 504")
        return 3, 4

    monkeypatch.setattr(module, "publish_unchanged_aware", publish_once)
    assert module.publish_unchanged_aware_with_retry("api", "token", {"key": b"value"}) == (3, 4)
    assert attempts == 2


def test_publish_retries_http_5xx_after_long_first_attempt(monkeypatch: object) -> None:
    module = _module()
    attempts = 0
    times = iter((100.0, 100.0 + module.TOTAL_TIMEOUT_SECONDS / 2 + 1))
    monkeypatch.setattr(module.time, "monotonic", lambda: next(times))

    def publish_once(*_args: object) -> tuple[int, int]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise module.PublishError("HTTP 504")
        return 3, 4

    monkeypatch.setattr(module, "publish_unchanged_aware", publish_once)
    assert module.publish_unchanged_aware_with_retry("api", "token", {"key": b"value"}) == (3, 4)
    assert attempts == 2


def test_projection_is_published_after_artifacts(monkeypatch: object, tmp_path: Path) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    payloads = module.health_payloads(health)
    writes: list[str] = []

    monkeypatch.setattr(module, "resolve_account_id", lambda *_args: "account")
    monkeypatch.setattr(module, "read_value", lambda *_args: None)
    monkeypatch.setattr(module, "publish_value", lambda _base, _account, _token, key, _payload: writes.append(key))

    module.publish_unchanged_aware("https://api.example.test", "token", payloads)

    assert writes[-1] == module.KEY
    assert all(key.startswith("health/") for key in writes[:-1])


def test_publish_does_not_retry_http_4xx(monkeypatch: object) -> None:
    module = _module()
    attempts = 0

    def publish_once(*_args: object) -> tuple[int, int]:
        nonlocal attempts
        attempts += 1
        raise module.PublishError("HTTP 403")

    monkeypatch.setattr(module, "publish_unchanged_aware", publish_once)
    try:
        module.publish_unchanged_aware_with_retry("api", "token", {"key": b"value"})
    except module.PublishError:
        pass
    else:
        raise AssertionError("HTTP 4xx should fail")
    assert attempts == 1


def test_main_returns_zero_after_success_and_failure_line_is_bounded(monkeypatch: object, capsys: object, tmp_path: Path) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    monkeypatch.setattr(module, "read_token", lambda: "secret-token")
    monkeypatch.setenv(module.PUBLISH_STATE_ENV, str(tmp_path / "publication-state.json"))
    monkeypatch.setattr(module, "publish_unchanged_aware_with_retry", lambda *_args: (2, 5))
    assert module.main(["--health", str(health)]) == 0
    assert "health index publish succeeded: 2 written, 5 unchanged" in capsys.readouterr().err  # type: ignore[attr-defined]

    message = "secret-token\n" + "x" * 250
    line = module._failure_line("health index publish failed", module.PublishError(message), "secret-token")
    assert "\n" not in line
    assert "secret-token" not in line
    assert len(line.rsplit(": ", 1)[1]) <= 200


def test_main_cadence_skip_is_successful_and_issues_no_publication(monkeypatch: object, capsys: object, tmp_path: Path) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    publish_calls = 0
    transport_calls = 0
    monkeypatch.setattr(module, "read_token", lambda: "secret-token")
    monkeypatch.setenv(module.PUBLISH_STATE_ENV, str(tmp_path / "publication-state.json"))
    monkeypatch.setattr(module.time, "time", lambda: 1_000.0)

    def publish_once(*_args: object) -> tuple[int, int]:
        nonlocal publish_calls
        publish_calls += 1
        return 1, 6

    monkeypatch.setattr(module, "publish_unchanged_aware_with_retry", publish_once)
    def fail_transport(*_args: object, **_kwargs: object) -> None:
        nonlocal transport_calls
        transport_calls += 1
        raise AssertionError("cadence skip must not issue an HTTP request")

    monkeypatch.setattr(module, "request_bytes", fail_transport)
    assert module.main(["--health", str(health)]) == 0
    assert module.main(["--health", str(health)]) == module.EXIT_SKIPPED
    assert publish_calls == 1
    assert transport_calls == 0
    assert "health index publish skipped: cadence window active" in capsys.readouterr().err


def test_main_returns_one_when_credential_is_unavailable(monkeypatch: object, tmp_path: Path) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    monkeypatch.setattr(module, "read_token", lambda: (_ for _ in ()).throw(
        module.PublishError("KV credential unavailable: token is unset")
    ))

    assert module.main(["--health", str(health)]) == 1


def test_dry_run_makes_no_network_call(tmp_path: Path, monkeypatch: object) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)

    def fail_request(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("network call during dry-run")

    monkeypatch.setattr(module, "request_bytes", fail_request)  # type: ignore[attr-defined]
    assert module.main(["--health", str(health), "--dry-run"]) == 0


def test_publish_skips_byte_identical_values(tmp_path: Path, monkeypatch: object) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    payloads = module.health_payloads(health)
    writes: list[str] = []

    monkeypatch.setattr(module, "resolve_account_id", lambda *_args: "account")
    monkeypatch.setattr(module, "read_value", lambda _base, _account, _token, key: payloads[key])
    monkeypatch.setattr(module, "publish_value", lambda _base, _account, _token, key, _payload: writes.append(key))

    assert module.publish_unchanged_aware("https://api.example.test", "token", payloads) == (0, len(payloads))
    assert writes == []


def test_cadence_publishes_first_run_skips_then_recovers(tmp_path: Path) -> None:
    module = _module()
    state_path = tmp_path / "state" / "kv-publication.json"
    calls: list[float] = []

    def publish_once() -> tuple[int, int]:
        calls.append(1.0)
        return 3, 4

    assert module.publish_with_cadence(state_path, 1_000.0, 1_800.0, publish_once) == (False, 3, 4, False)
    assert module.publish_with_cadence(state_path, 1_100.0, 1_800.0, publish_once) == (True, 0, 0, False)
    assert module.publish_with_cadence(state_path, 2_800.0, 1_800.0, publish_once) == (False, 3, 4, False)
    assert len(calls) == 2


def test_cadence_missing_or_corrupt_state_allows_one_publication(tmp_path: Path) -> None:
    module = _module()
    state_path = tmp_path / "kv-publication.json"
    calls: list[float] = []

    def publish_once() -> tuple[int, int]:
        calls.append(1.0)
        return 0, 7

    assert module.publish_with_cadence(state_path, 1_000.0, 1_800.0, publish_once) == (False, 0, 7, False)
    state_path.write_text("not-json", encoding="utf-8")
    assert module.publish_with_cadence(state_path, 1_100.0, 1_800.0, publish_once) == (False, 0, 7, False)
    assert len(calls) == 2


def test_cadence_reservation_survives_http_failure(tmp_path: Path) -> None:
    module = _module()
    state_path = tmp_path / "kv-publication.json"
    calls = 0

    def fail_publish() -> tuple[int, int]:
        nonlocal calls
        calls += 1
        raise module.PublishError("HTTP 429")

    try:
        module.publish_with_cadence(state_path, 1_000.0, 1_800.0, fail_publish)
    except module.PublishError:
        pass
    else:
        raise AssertionError("HTTP failure must be returned")
    assert module.publish_with_cadence(state_path, 1_100.0, 1_800.0, fail_publish) == (True, 0, 0, False)
    assert calls == 1


def test_default_daily_kv_write_budget_is_below_free_quota() -> None:
    module = _module()
    assert module.MAX_PUBLISH_ATTEMPTS == 2
    assert module.max_daily_kv_writes() == len(module.HEALTH_ARTIFACTS + (module.KEY,)) * 48 * 2
    assert module.max_daily_kv_writes() == 672
    assert module.max_daily_kv_writes() < 1_000


def test_kv_daily_budget_allows_publish_and_counts_each_put_attempt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    module = _module()
    state_path = tmp_path / "publication-state.json"
    attempts = 0

    def publish_once(on_put_attempt):
        nonlocal attempts
        def attempt(_api, _token, _payloads, callback):
            nonlocal attempts
            attempts += 1
            callback()
            if attempts == 1:
                raise module.PublishError("HTTP 429", retryable=True)
            return 2, 0

        monkeypatch.setattr(module, "publish_unchanged_aware", attempt)
        return module.publish_unchanged_aware_with_retry("api", "token", {"key": b"value"}, on_put_attempt)

    result = module.publish_with_cadence(
        state_path, 1_800.0, 1_800.0, publish_once,
        daily_budget=10, max_puts_per_publish=2,
    )
    state = json.loads(state_path.read_text())
    assert result == (False, 2, 0, False)
    assert state["kv_daily_budget"] == {"date": "1970-01-01", "put_attempts": 2}


def test_kv_daily_budget_defers_publish_that_would_exceed_allowance(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    module = _module()
    state_path = tmp_path / "publication-state.json"
    state_path.write_text(json.dumps({"kv_daily_budget": {"date": "1970-01-01", "put_attempts": 8}}))
    called = False

    def publish_once(_on_put_attempt):
        nonlocal called
        called = True
        return 1, 0

    assert module.publish_with_cadence(
        state_path, 1_800.0, 1_800.0, publish_once,
        daily_budget=10, max_puts_per_publish=3,
    ) == (True, 0, 0, True)
    assert not called
    assert "kv_daily_budget" in capsys.readouterr().err


def test_main_returns_success_for_budget_deferral(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    module = _module()
    health = tmp_path / "latest.json"
    _health(health)
    monkeypatch.setattr(module, "read_token", lambda: "token")
    monkeypatch.setenv(module.PUBLISH_STATE_ENV, str(tmp_path / "state.json"))
    monkeypatch.setattr(module, "MAX_KV_DAILY_BUDGET", 0)
    monkeypatch.setattr(module, "publish_unchanged_aware_with_retry", lambda *_args: pytest.fail("publish must defer"))

    assert module.main(["--health", str(health)]) == 0
    assert "publish deferred: kv_daily_budget" in capsys.readouterr().err


def test_kv_daily_budget_resets_on_utc_date_change(tmp_path: Path) -> None:
    module = _module()
    state_path = tmp_path / "publication-state.json"
    state_path.write_text(json.dumps({"kv_daily_budget": {"date": "1970-01-01", "put_attempts": 10}}))

    def publish_once(on_put_attempt):
        on_put_attempt()
        return 1, 0

    assert module.publish_with_cadence(
        state_path, 86_400.0, 1.0, publish_once,
        daily_budget=1, max_puts_per_publish=1,
    ) == (False, 1, 0, False)
    assert json.loads(state_path.read_text())["kv_daily_budget"] == {
        "date": "1970-01-02", "put_attempts": 1,
    }


def test_invalid_cadence_interval_is_rejected(monkeypatch: object) -> None:
    module = _module()
    monkeypatch.setenv(module.PUBLISH_INTERVAL_ENV, "0")
    try:
        module.publication_interval_seconds()
    except module.PublishError as exc:
        assert "positive number" in str(exc)
    else:
        raise AssertionError("non-positive cadence must be rejected")
