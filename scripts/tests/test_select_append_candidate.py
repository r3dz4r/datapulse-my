"""Selector and workflow contracts for attestation append promotion."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from scripts.select_append_candidate import (
    _append_day,
    select_stale_appends,
    select_superseded_siblings,
)

import yaml


ROOT = Path(__file__).resolve().parents[2]
SELECTOR = ROOT / "scripts/select_append_candidate.py"
WORKFLOW = ROOT / ".github/workflows/attestation-append-merge.yml"
DEPLOY_WORKFLOW = ROOT / ".github/workflows/deploy-cloudflare-pages.yml"
BUILD_WORKFLOW = ROOT / ".github/workflows/publish-publication.yml"
APPEND_PRODUCER = ROOT / "scripts/submit_attestation_append.sh"


def _produced_title(day: str) -> str:
    producer = APPEND_PRODUCER.read_text(encoding="utf-8")
    match = re.search(r'--title "([^"\n]+)"', producer)
    assert match is not None
    template = match.group(1)
    assert "$day" in template
    return template.replace("$day", day)


def test_append_day_matches_producer_title() -> None:
    day = "2026-10-09"
    assert _append_day({"title": _produced_title(day)}) == day


def _pull_request(
    number: int, head: str, created_at: str, mergeable: str = "MERGEABLE"
) -> dict[str, object]:
    return {"number": number, "headRefName": head, "createdAt": created_at, "mergeable": mergeable}


def _select(rows: list[dict[str, object]], *, path: Path | None = None) -> subprocess.CompletedProcess[str]:
    if path is None:
        return subprocess.run(
            [sys.executable, str(SELECTOR)],
            input=json.dumps(rows),
            text=True,
            capture_output=True,
            check=False,
        )
    path.write_text(json.dumps(rows), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SELECTOR), str(path)],
        text=True,
        capture_output=True,
        check=False,
    )


def test_newest_append_is_selected_from_file(tmp_path: Path) -> None:
    rows = [
        _pull_request(11, "attestation/append-old", "2026-10-09T00:01:00Z"),
        _pull_request(12, "attestation/append-new", "2026-10-09T00:02:00Z"),
    ]
    result = _select(rows, path=tmp_path / "prs.json")
    assert (result.returncode, result.stdout, result.stderr) == (0, "12\n", "")


def test_non_append_heads_are_ignored() -> None:
    rows = [
        _pull_request(11, "attestation/append-witness", "2026-10-09T00:01:00Z"),
        _pull_request(12, "session/other", "2026-10-09T00:02:00Z"),
        _pull_request(13, "health-automation", "2026-10-09T00:03:00Z"),
    ]
    result = _select(rows)
    assert (result.returncode, result.stdout, result.stderr) == (0, "11\n", "")


def test_empty_list_has_empty_output_and_succeeds() -> None:
    result = _select([])
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


def test_freshest_sibling_wins_over_older_live_sibling() -> None:
    # Measured 2026-12-08/09: 4984, 5011 and 5040 all extended head 56cbd421.
    # Only one can land; oldest-first landed 4984 (2026-12-08 evidence) and
    # stranded 5040, which carried the 2026-12-09 set.
    rows = [
        _pull_request(4984, "attestation/append-039a6dcb", "2026-12-08T03:28:37Z"),
        _pull_request(5011, "attestation/append-93b3bbea", "2026-12-08T14:27:06Z"),
        _pull_request(5040, "attestation/append-4f09cfc3", "2026-12-09T03:30:35Z"),
    ]
    result = _select(rows)
    assert (result.returncode, result.stdout, result.stderr) == (0, "5040\n", "")


def test_newest_conflicting_append_falls_back_to_newest_live_one() -> None:
    rows = [
        _pull_request(30, "attestation/append-older", "2026-10-09T00:01:00Z"),
        _pull_request(31, "attestation/append-middle", "2026-10-09T00:02:00Z"),
        _pull_request(32, "attestation/append-newest", "2026-10-09T00:03:00Z", "CONFLICTING"),
    ]
    assert _select(rows).stdout == "31\n"


def test_created_at_tie_selects_higher_number() -> None:
    rows = [
        _pull_request(42, "attestation/append-higher", "2026-10-09T00:01:00Z"),
        _pull_request(41, "attestation/append-lower", "2026-10-09T00:01:00Z"),
    ]
    result = _select(rows)
    assert (result.returncode, result.stdout, result.stderr) == (0, "42\n", "")


def test_same_day_does_not_prove_supersession() -> None:
    def row(number: int, day: str, state: str = "OPEN") -> dict[str, object]:
        result = _pull_request(number, f"attestation/append-{number}", f"2026-10-{number:02d}T00:00:00Z")
        result.update(title=_produced_title(day), state=state)
        return result

    rows = [row(50, "2026-10-09"), row(48, "2026-10-09"), row(47, "2026-10-09"), row(49, "2026-10-09", "CLOSED"), row(51, "2026-10-10")]
    assert select_superseded_siblings(rows, 50) == []


def test_close_only_same_day_exact_blob_subset_after_merge() -> None:
    first = "attestations/2026-10-09/revisions/" + "a" * 64 + "/chain_head.json"
    second = "attestations/2026-10-09/revisions/" + "b" * 64 + "/chain_head.json"

    def file(path: str, sha: str = "1" * 40) -> dict[str, str]:
        return {"filename": path, "sha": sha, "status": "added"}

    def row(number: int, state: str, day: str, files: list[dict[str, str]]) -> dict[str, object]:
        return {
            "number": number, "state": state, "title": _produced_title(day),
            "headRefName": f"attestation/append-{number}", "files": files,
        }

    merged = row(50, "MERGED", "2026-10-09", [file(first), file(second)])
    rows = [
        merged,
        row(48, "OPEN", "2026-10-09", [file(first)]),
        row(47, "OPEN", "2026-10-09", [file(first, "2" * 40)]),
        row(46, "OPEN", "2026-10-09", [file("attestations/2026-10-09/revisions/" + "c" * 64 + "/chain_head.json")]),
        row(45, "OPEN", "2026-10-10", [file(first)]),
        row(44, "OPEN", "2026-10-09", []),
    ]
    assert select_superseded_siblings(rows, 50) == [48]
    assert select_superseded_siblings([{**merged, "state": "OPEN"}, *rows[1:]], 50) == []


def test_conflicting_or_failed_append_does_not_starve_compatible_evidence() -> None:
    rows = [
        {**_pull_request(1, "attestation/append-conflicting", "2026-10-09T00:01:00Z"), "mergeable": "CONFLICTING"},
        {**_pull_request(2, "attestation/append-fork", "2026-10-09T00:02:00Z"),
         "statusCheckRollup": [{"conclusion": "FAILURE"}]},
        _pull_request(3, "attestation/append-compatible", "2026-10-09T00:03:00Z"),
    ]
    assert _select(rows).stdout == "3\n"


def test_unknown_mergeability_is_not_selectable() -> None:
    rows = [
        _pull_request(4898, "attestation/append-a", "2026-12-06T03:31:29Z", "UNKNOWN"),
        _pull_request(4984, "attestation/append-b", "2026-12-08T03:28:37Z"),
        _pull_request(5040, "attestation/append-c", "2026-12-09T03:30:35Z", "UNKNOWN"),
    ]
    result = _select(rows)
    assert (result.returncode, result.stdout, result.stderr) == (0, "4984\n", "")


def test_mergeability_requires_a_positive_verdict() -> None:
    def only(row: dict[str, object]) -> str:
        return _select([row]).stdout

    assert only(_pull_request(1, "attestation/append-clean", "2026-10-09T00:01:00Z")) == "1\n"
    assert only(_pull_request(2, "attestation/append-conflict", "2026-10-09T00:01:00Z", "CONFLICTING")) == ""
    missing = _pull_request(3, "attestation/append-missing", "2026-10-09T00:01:00Z")
    del missing["mergeable"]
    assert only(missing) == ""
    assert only({**_pull_request(4, "attestation/append-closed", "2026-10-09T00:01:00Z"), "state": "CLOSED"}) == ""
    assert only(_pull_request(5, "session/other", "2026-10-09T00:01:00Z")) == ""
    assert only({**_pull_request(6, "attestation/append-failed", "2026-10-09T00:01:00Z"),
                 "statusCheckRollup": [{"conclusion": "FAILURE"}]}) == ""


def test_append_merge_workflow_push_trigger_and_shape() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    triggers = workflow.get("on", workflow.get(True, {}))
    assert {"push", "schedule", "workflow_dispatch"} <= set(triggers)
    assert triggers["push"] == {"branches": ["attestation/append-*"]}
    assert triggers["schedule"] == [{"cron": "37 * * * *"}]
    assert triggers["workflow_dispatch"] is None
    assert workflow["permissions"] == {"contents": "write", "pull-requests": "write"}
    assert workflow["concurrency"]["cancel-in-progress"] is False
    job = workflow["jobs"]["merge"]
    assert job["environment"] == "production"
    checkout = next(step for step in job["steps"] if step.get("uses") == "actions/checkout@v4")
    assert checkout["with"]["persist-credentials"] is False
    assert any(step.get("uses") == "actions/create-github-app-token@v1" for step in job["steps"])


def test_append_merge_workflow_run_trigger_tracks_append_ci() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    triggers = workflow.get("on", workflow.get(True, {}))
    assert triggers["workflow_run"] == {
        "workflows": ["Pull request CI"],
        "types": ["completed"],
        "branches": ["attestation/append-*"],
    }


def test_append_merge_workflow_run_requires_same_repository() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    job = workflow["jobs"]["merge"]
    condition = job["if"]
    assert "needs.check_production_ref.outputs.admitted == 'true'" in condition
    assert "github.event_name != 'workflow_run'" in condition
    assert "github.event.workflow_run.head_repository.full_name == github.repository" in condition
    assert job["needs"] == "check_production_ref"
    assert job["environment"] == "production"


def test_accepted_append_retriggers_pages_deploy() -> None:
    build = yaml.safe_load(BUILD_WORKFLOW.read_text(encoding="utf-8"))
    build_triggers = build.get("on", build.get(True, {}))
    deploy = yaml.safe_load(DEPLOY_WORKFLOW.read_text(encoding="utf-8"))
    deploy_triggers = deploy.get("on", deploy.get(True, {}))

    assert build_triggers["push"]["branches"] == ["main"]
    assert "attestations/**" in build_triggers["push"]["paths"]
    assert deploy_triggers["workflow_run"] == {
        "workflows": [build["name"]],
        "types": ["completed"],
        "branches": ["main"],
    }


def _run_candidate_step(
    tmp_path: Path, rows: list[dict[str, object]], *, event: str, ref: str,
    views: dict[int, str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], Path]:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    step = next(step for step in workflow["jobs"]["merge"]["steps"] if step.get("id") == "candidate")
    bin_path = tmp_path / "bin"
    bin_path.mkdir()
    gh = bin_path / "gh"
    gh.write_text(
        '#!/bin/sh\n'
        'if [ "$1 $2" = "pr view" ]; then\n'
        '  printf "%s\\n" "$3" >> "$FAKE_PR_VIEW_LOG"\n'
        '  printf "%s\\n" "$FAKE_PR_VIEW" | jq -c --arg n "$3" \'{mergeable: .[$n]}\'\n'
        '  exit 0\n'
        'fi\n'
        'printf "%s\\n" "$FAKE_PR_LIST"\n',
        encoding="utf-8",
    )
    gh.chmod(0o755)
    output = tmp_path / "github-output"
    env = {
        **os.environ,
        "PATH": f"{bin_path}:{os.environ['PATH']}",
        "FAKE_PR_LIST": json.dumps(rows),
        "FAKE_PR_VIEW": json.dumps({str(number): value for number, value in (views or {}).items()}),
        "FAKE_PR_VIEW_LOG": str(tmp_path / "pr-view.log"),
        "MERGEABLE_MAX_ATTEMPTS": "3",
        "MERGEABLE_RETRY_SECONDS": "0",
        "RUNNER_TEMP": str(tmp_path),
        "GITHUB_EVENT_NAME": event,
        "GITHUB_REF_NAME": ref,
        "GITHUB_OUTPUT": str(output),
    }
    result = subprocess.run(
        ["bash", "-c", step["run"]],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=5,
    )
    return result, output


def test_scheduled_append_merge_exits_early_without_open_append(tmp_path: Path) -> None:
    rows = [_pull_request(5, "session/other", "2026-10-09T00:01:00Z")]
    result, output = _run_candidate_step(tmp_path, rows, event="schedule", ref="main")
    assert (result.returncode, result.stdout, result.stderr) == (
        0,
        "No open attestation append pull request; nothing to do.\n",
        "",
    )
    assert not output.exists()


def test_scheduled_append_merge_selects_newest_from_main(tmp_path: Path) -> None:
    rows = [
        _pull_request(30, "attestation/append-older", "2026-10-09T00:01:00Z"),
        _pull_request(31, "attestation/append-newer", "2026-10-09T00:02:00Z"),
    ]
    result, output = _run_candidate_step(tmp_path, rows, event="schedule", ref="main")
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Selected pull request #31 for attestation/append-newer.\n"
    assert output.read_text(encoding="utf-8") == "number=31\n"


def test_push_for_superseded_append_waits_without_arming(tmp_path: Path) -> None:
    rows = [
        _pull_request(30, "attestation/append-older", "2026-10-09T00:01:00Z"),
        _pull_request(31, "attestation/append-newer", "2026-10-09T00:02:00Z"),
    ]
    result, output = _run_candidate_step(
        tmp_path, rows, event="push", ref="attestation/append-older"
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == (
        "Waiting append attestation/append-older; "
        "selected append is #31 (attestation/append-newer).\n"
    )
    assert not output.exists()


def test_candidate_step_resolves_unknown_mergeability(tmp_path: Path) -> None:
    rows = [
        _pull_request(30, "attestation/append-older", "2026-10-09T00:01:00Z"),
        _pull_request(31, "attestation/append-newer", "2026-10-09T00:02:00Z", "UNKNOWN"),
    ]
    result, output = _run_candidate_step(
        tmp_path, rows, event="schedule", ref="main", views={31: "MERGEABLE"}
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Selected pull request #31 for attestation/append-newer.\n"
    assert output.read_text(encoding="utf-8") == "number=31\n"
    assert (tmp_path / "pr-view.log").read_text(encoding="utf-8") == "31\n"
    resolved = json.loads((tmp_path / "append-prs.json").read_text(encoding="utf-8"))
    assert [row["mergeable"] for row in resolved] == ["MERGEABLE", "MERGEABLE"]


def test_candidate_step_skips_append_resolved_as_conflicting(tmp_path: Path) -> None:
    rows = [
        _pull_request(30, "attestation/append-older", "2026-10-09T00:01:00Z"),
        _pull_request(31, "attestation/append-newer", "2026-10-09T00:02:00Z", "UNKNOWN"),
    ]
    result, output = _run_candidate_step(
        tmp_path, rows, event="schedule", ref="main", views={31: "CONFLICTING"}
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Selected pull request #30 for attestation/append-older.\n"
    assert output.read_text(encoding="utf-8") == "number=30\n"
    assert (tmp_path / "pr-view.log").read_text(encoding="utf-8") == "31\n"


def test_candidate_step_unresolved_mergeability_stays_unknown(tmp_path: Path) -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    step = next(step for step in workflow["jobs"]["merge"]["steps"] if step.get("id") == "candidate")
    attempts = re.search(r"MERGEABLE_MAX_ATTEMPTS:-([0-9]+)", step["run"])
    seconds = re.search(r"MERGEABLE_RETRY_SECONDS:-([0-9]+)", step["run"])
    assert attempts is not None and seconds is not None
    assert (int(attempts.group(1)) - 1) * int(seconds.group(1)) <= 60

    rows = [
        _pull_request(30, "attestation/append-older", "2026-10-09T00:01:00Z"),
        _pull_request(31, "attestation/append-newer", "2026-10-09T00:02:00Z", "UNKNOWN"),
    ]
    result, output = _run_candidate_step(
        tmp_path, rows, event="schedule", ref="main", views={31: "UNKNOWN"}
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Selected pull request #30 for attestation/append-older.\n"
    assert output.read_text(encoding="utf-8") == "number=30\n"
    assert (tmp_path / "pr-view.log").read_text(encoding="utf-8") == "31\n31\n31\n"
    resolved = json.loads((tmp_path / "append-prs.json").read_text(encoding="utf-8"))
    assert resolved[1]["mergeable"] == "UNKNOWN"


# Measured 2026-12-09 from main and the five open append heads: every one adds a
# successor record for a parent main has already given a different child.
ACCEPTED_SUCCESSORS = {
    "attestations/successors/bde2a5f7b1ec635d6ff92aed30fc92c853ac7442996a909f46b706fae03d6eb1.json":
        "d5fe1058bf69079a530bbe75fda8d2663e8a2cc6",
    "attestations/successors/828179bc04e7b78367e2450a10852c04d371b8c4cec947a8ccf51d2bf9aa550f.json":
        "5a685bc6d458220e2e8a65ee28dc0b38df0e4d23",
    "attestations/successors/56cbd421fddfa9f270d10dfbe85edd6d6a162814ec423fa28d639fc0fe4c6723.json":
        "88007773996a6d1297064a854005e06d4b191db7",
}
MEASURED_OPEN_APPENDS = [
    (4390, "bde2a5f7b1ec635d6ff92aed30fc92c853ac7442996a909f46b706fae03d6eb1", "3c5e1d17d2cb125e3a63fa0ffcc6c1fa66904184"),
    (4898, "828179bc04e7b78367e2450a10852c04d371b8c4cec947a8ccf51d2bf9aa550f", "749cfb919c9dfcbecb8f38f7fd66f2c53107e436"),
    (4906, "828179bc04e7b78367e2450a10852c04d371b8c4cec947a8ccf51d2bf9aa550f", "b2569d945eded32017c4c3a03c8a5672a28ab19c"),
    (5011, "56cbd421fddfa9f270d10dfbe85edd6d6a162814ec423fa28d639fc0fe4c6723", "08c92823d56560b40566547c0208e3b1f5fae3bb"),
    (5040, "56cbd421fddfa9f270d10dfbe85edd6d6a162814ec423fa28d639fc0fe4c6723", "7680174df7a81e250e92203037cd5f5e33b1d7e3"),
]


def _successor_file(parent: str, blob: str, status: str = "added") -> dict[str, str]:
    return {"filename": f"attestations/successors/{parent}.json", "sha": blob, "status": status}


def _stale_row(number: int, parent: str, blob: str, mergeable: str = "CONFLICTING") -> dict[str, object]:
    return {
        **_pull_request(number, f"attestation/append-{number}", "2026-12-09T00:00:00Z", mergeable),
        "state": "OPEN",
        "files": [
            {"filename": f"attestations/2026-12-09/revisions/{'d' * 64}/chain_head.json",
             "sha": "1" * 40, "status": "added"},
            _successor_file(parent, blob),
        ],
    }


def test_measured_backlog_is_entirely_stale() -> None:
    rows = [_stale_row(number, parent, blob) for number, parent, blob in MEASURED_OPEN_APPENDS]
    assert select_stale_appends(rows, ACCEPTED_SUCCESSORS) == [4390, 4898, 4906, 5011, 5040]


def test_stale_requires_positive_conflict_and_a_different_accepted_record() -> None:
    parent, accepted = "a" * 64, "2" * 40
    path = f"attestations/successors/{parent}.json"
    good = _stale_row(1, parent, "3" * 40)
    two_records = {**_stale_row(9, parent, "3" * 40)}
    two_records["files"] = [*good["files"], _successor_file("b" * 64, "4" * 40)]
    rows = [
        good,
        _stale_row(2, parent, "3" * 40, "MERGEABLE"),
        _stale_row(3, parent, "3" * 40, "UNKNOWN"),
        {**_stale_row(4, parent, "3" * 40), "mergeable": None},
        _stale_row(5, parent, accepted),
        _stale_row(6, "c" * 64, "3" * 40),
        {**_stale_row(7, parent, "3" * 40), "files": None},
        {**_stale_row(8, parent, "3" * 40), "files": [_successor_file(parent, "3" * 40, "modified")]},
        two_records,
        {**_stale_row(10, parent, "3" * 40), "state": "CLOSED"},
        {**_stale_row(11, parent, "3" * 40), "headRefName": "session/other"},
    ]
    assert select_stale_appends(rows, {path: accepted}) == [1]
    assert select_stale_appends(rows, {path: "not-a-blob"}) == []
    assert select_stale_appends(rows, {}) == []


def test_live_candidate_and_stale_set_are_disjoint() -> None:
    parent = "e" * 64
    rows = [_stale_row(1, parent, "3" * 40), _stale_row(2, parent, "4" * 40, "MERGEABLE")]
    accepted = {f"attestations/successors/{parent}.json": "3" * 40}
    assert select_stale_appends(rows, accepted) == []
    accepted = {f"attestations/successors/{parent}.json": "5" * 40}
    assert select_stale_appends(rows, accepted) == [1]
    assert _select(rows).stdout == "2\n"


def test_stale_cli_reads_accepted_successors(tmp_path: Path) -> None:
    rows = [_stale_row(number, parent, blob) for number, parent, blob in MEASURED_OPEN_APPENDS]
    rows_path, accepted_path = tmp_path / "rows.json", tmp_path / "accepted.json"
    rows_path.write_text(json.dumps(rows), encoding="utf-8")
    accepted_path.write_text(json.dumps(ACCEPTED_SUCCESSORS), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(SELECTOR), str(rows_path), "--stale-against", str(accepted_path)],
        text=True, capture_output=True, check=False,
    )
    assert (result.returncode, result.stdout, result.stderr) == (0, "4390\n4898\n4906\n5011\n5040\n", "")


def _sweep_step() -> dict[str, object]:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return next(step for step in workflow["jobs"]["merge"]["steps"]
                if step.get("name") == "Supersede appends that lost the successor race")


def test_sweep_is_last_bounded_and_never_deletes_branches() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["merge"]["steps"]
    step = _sweep_step()
    assert steps[-1]["name"] == step["name"]
    assert "!cancelled()" in step["if"]
    run = str(step["run"])
    calls = int(re.search(r"STALE_MAX_CHECKED:-([0-9]+)", run).group(1))
    seconds = int(re.search(r"STALE_CALL_SECONDS:-([0-9]+)", run).group(1))
    # files, accepted record, comment, close: four capped calls per append.
    assert calls * 4 * seconds < int(step["timeout-minutes"]) * 60
    assert len(re.findall(r'timeout "\$call_seconds" gh ', run)) == 4
    assert "--delete-branch" not in run and not re.search(r"gh pr close[^\n]* -d\b", run)
    assert "gh pr merge" not in run and "git push" not in run
    assert "the branch is kept as evidence." in run
    assert "--stale-against" in run


def test_sweep_closes_only_appends_that_lost_the_successor_race(tmp_path: Path) -> None:
    parent = "f" * 64
    path = f"attestations/successors/{parent}.json"
    rows = [
        _pull_request(40, "attestation/append-stale", "2026-12-08T00:00:00Z", "CONFLICTING"),
        _pull_request(41, "attestation/append-unaccepted", "2026-12-08T00:01:00Z", "CONFLICTING"),
        _pull_request(42, "attestation/append-live", "2026-12-08T00:02:00Z"),
        _pull_request(43, "attestation/append-unknown", "2026-12-08T00:03:00Z", "UNKNOWN"),
        _pull_request(44, "attestation/append-unreadable", "2026-12-08T00:04:00Z", "CONFLICTING"),
    ]
    rows = [{**row, "state": "OPEN"} for row in rows]  # gh pr list --json state
    files = {
        "40": [[_successor_file(parent, "3" * 40)]],
        "41": [[_successor_file("0" * 64, "3" * 40)]],
    }
    (tmp_path / "append-prs.json").write_text(json.dumps(rows), encoding="utf-8")
    bin_path = tmp_path / "bin"
    bin_path.mkdir()
    gh = bin_path / "gh"
    gh.write_text(
        f"#!{sys.executable}\n"
        "import json, os, re, sys\n"
        "args = sys.argv[1:]\n"
        "with open(os.environ['GH_LOG'], 'a') as log: log.write(json.dumps(args) + '\\n')\n"
        "if args[:1] == ['api'] and '/pulls/' in ' '.join(args):\n"
        "    number = re.search(r'/pulls/([0-9]+)/files', ' '.join(args)).group(1)\n"
        "    files = json.loads(os.environ['FAKE_FILES'])\n"
        "    if number not in files:\n"
        "        sys.stderr.write('HTTP 502: Bad Gateway\\n'); sys.exit(1)\n"
        "    print(json.dumps(files[number])); sys.exit(0)\n"
        "if args[:1] == ['api'] and '/contents/' in args[1]:\n"
        "    if args[1].split('/contents/')[1].split('?')[0] == os.environ['FAKE_PATH']:\n"
        "        print(os.environ['FAKE_BLOB']); sys.exit(0)\n"
        "    sys.stderr.write('gh: Not Found (HTTP 404)\\n'); sys.exit(1)\n"
        "if args[:2] in (['pr', 'comment'], ['pr', 'close']):\n"
        "    sys.exit(0)\n"
        "sys.exit(3)\n",
        encoding="utf-8",
    )
    gh.chmod(0o755)
    log = tmp_path / "gh.log"
    env = {
        **os.environ,
        "PATH": f"{bin_path}:{os.environ['PATH']}",
        "RUNNER_TEMP": str(tmp_path),
        "GH_REPO": "owner/repo",
        "GH_LOG": str(log),
        "FAKE_FILES": json.dumps(files),
        "FAKE_PATH": path,
        "FAKE_BLOB": "2" * 40,
        "STALE_CALL_SECONDS": "5",
    }
    result = subprocess.run(
        ["bash", "-c", str(_sweep_step()["run"])], cwd=ROOT, env=env,
        text=True, capture_output=True, check=False, timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    pr_calls = [call for call in calls if call[0] == "pr"]
    assert [call[:3] for call in pr_calls] == [["pr", "comment", "40"], ["pr", "close", "40"]]
    assert pr_calls[1] == ["pr", "close", "40"]  # no --delete-branch: evidence stays
    assert path in pr_calls[0][4] and "the branch is kept as evidence." in pr_calls[0][4]
    examined = {re.search(r"/pulls/([0-9]+)/", " ".join(call)).group(1)
                for call in calls if "/pulls/" in " ".join(call)}
    assert examined == {"40", "41", "44"}
    assert "Keeping #44 open" in result.stdout
    assert "Keeping #41 open: main has no successor record" in result.stdout
    assert "Closed stale append #40" in result.stdout


def test_sweep_without_listing_is_a_noop(tmp_path: Path) -> None:
    env = {**os.environ, "RUNNER_TEMP": str(tmp_path), "PATH": f"{tmp_path}:{os.environ['PATH']}"}
    result = subprocess.run(
        ["bash", "-c", str(_sweep_step()["run"])], cwd=ROOT, env=env,
        text=True, capture_output=True, check=False, timeout=10,
    )
    assert (result.returncode, result.stdout) == (
        0, "No append listing from candidate selection; nothing to supersede.\n")
