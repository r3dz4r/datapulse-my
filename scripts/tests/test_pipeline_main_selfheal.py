#!/usr/bin/env python3
from __future__ import annotations

import os
from pathlib import Path
import subprocess

import pytest

PIPELINE = Path(__file__).resolve().parents[1] / 'datapulse-pipeline.sh'


@pytest.fixture
def repository(tmp_path: Path):
    repo = tmp_path / 'repo'
    repo.mkdir()
    env = {**os.environ, 'TMPDIR': str(tmp_path), 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null'}

    def git(*args: str, check: bool = True):
        return subprocess.run(['git', '-C', str(repo), *args], env=env, text=True, capture_output=True, check=check)

    git('init', '-q', '--initial-branch=main')
    git('config', 'user.name', 'Test')
    git('config', 'user.email', 'test@example.invalid')
    (repo / 'health').mkdir()
    (repo / 'health/latest.json').write_text('base\n')
    (repo / 'operator.txt').write_text('base\n')
    git('add', '.')
    git('commit', '-qm', 'base')
    git('update-ref', 'refs/remotes/origin/main', 'HEAD')
    return repo, env, git


def run_heal(repo: Path, env: dict[str, str], wrapper: str = '') -> subprocess.CompletedProcess[str]:
    return subprocess.run(['bash', '-c', 'source "$1"; repo="$2"\n' + wrapper + '\nensure_main_merged', 'bash', str(PIPELINE), str(repo)], env=env, text=True, capture_output=True)


def diverge(repository, path: str = 'health/latest.json', delete: bool = False):
    repo, env, git = repository
    git('checkout', '-qb', 'publish')
    (repo / path).write_text('producer\n')
    git('commit', '-qam', 'producer')
    producer = git('rev-parse', 'HEAD').stdout.strip()
    git('checkout', '-q', 'main')
    if delete:
        git('rm', '-q', path)
    else:
        (repo / path).write_text('main\n')
        git('add', path)
    git('commit', '-qm', 'main advance')
    main = git('rev-parse', 'HEAD').stdout.strip()
    git('update-ref', 'refs/remotes/origin/main', main)
    git('checkout', '-q', 'publish')
    return repo, env, git, producer, main


def test_ancestor_is_silent_noop(repository):
    repo, env, git = repository
    before = git('rev-parse', 'HEAD').stdout
    result = run_heal(repo, env)
    assert (result.returncode, result.stdout, result.stderr) == (0, '', '')
    assert git('rev-parse', 'HEAD').stdout == before


def test_stale_tip_merges_and_logs(repository):
    repo, env, git, producer, main = diverge(repository)
    result = run_heal(repo, env)
    assert result.returncode == 0, result.stderr
    assert git('merge-base', '--is-ancestor', main, 'HEAD', check=False).returncode == 0
    assert len(git('rev-list', '--parents', '-n', '1', 'HEAD').stdout.split()) == 3
    assert len(result.stdout.splitlines()) == 1
    assert 'self-heal' in result.stdout and producer in result.stdout and main in result.stdout
    assert 'paths' in result.stdout


def test_unresolved_conflict_aborts_without_retry(repository):
    repo, env, git, producer, _ = diverge(repository, 'operator.txt', delete=True)
    before = git('status', '--porcelain=v1').stdout
    wrapper = '''git_repo() {
  if [[ "$1" == merge && "${2-}" == --no-edit ]]; then printf 'attempt\\n' >> "$TMPDIR/attempts"; fi
  git -C "$repo" "$@"
}'''
    result = run_heal(repo, env, wrapper)
    assert result.returncode == 2
    assert 'operator.txt' in result.stderr
    assert git('status', '--porcelain=v1').stdout == before
    assert git('rev-parse', 'HEAD').stdout.strip() == producer
    assert (Path(env['TMPDIR']) / 'attempts').read_text().splitlines() == ['attempt']
    assert not (repo / '.git/MERGE_HEAD').exists()


def test_owned_conflict_prefers_producer(repository):
    repo, env, git, _, _ = diverge(repository)
    result = run_heal(repo, env)
    assert result.returncode == 0, result.stderr
    assert (repo / 'health/latest.json').read_text() == 'producer\n'


def test_gate_accepts_snapshot_forward_of_both_refs(repository):
    repo, env, git, producer, main = diverge(repository)
    git('update-ref', 'refs/remotes/origin/health-automation', producer)
    result = run_heal(repo, env)
    assert result.returncode == 0, result.stderr
    result = subprocess.run(['bash', '-c', 'source "$1"; repo="$2"; head=$(git_repo rev-parse HEAD); publish_base_current "$head" "$3" "$head"', 'bash', str(PIPELINE), str(repo), main], env=env, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_gate_rejects_unrelated_local_tip(repository):
    repo, env, git, _, main = diverge(repository)
    git('update-ref', 'refs/remotes/origin/health-automation', main)
    result = subprocess.run(['bash', '-c', 'source "$1"; repo="$2"; head=$(git_repo rev-parse HEAD); publish_base_current "$head" "$3" "$head"', 'bash', str(PIPELINE), str(repo), main], env=env, text=True, capture_output=True)
    assert result.returncode == 1


def test_dirty_checkout_refuses_without_mutation(repository):
    repo, env, git, producer, _ = diverge(repository)
    (repo / 'operator.txt').write_text('uncommitted\n')
    before = git('status', '--porcelain=v1').stdout
    result = run_heal(repo, env)
    assert result.returncode == 2
    assert 'working tree is not clean' in result.stderr
    assert git('status', '--porcelain=v1').stdout == before
    assert git('rev-parse', 'HEAD').stdout.strip() == producer
    assert (repo / 'operator.txt').read_text() == 'uncommitted\n'


def test_publisher_calls_once_before_source_gate():
    script = PIPELINE.read_text()
    publisher = script[script.index('run_publisher() {'):]
    assert publisher.count('  ensure_main_merged\n') == 1
    assert publisher.index('  fetch_origin\n', publisher.index('  recover_spool_transaction\n')) < publisher.index('  ensure_main_merged\n') < publisher.index('  if ! publish_base_current ')
