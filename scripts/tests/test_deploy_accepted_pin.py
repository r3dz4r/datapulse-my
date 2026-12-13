"""Deploy evidence may advance while its verified build stays pinned."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pytest
import yaml

from scripts import gen_attestations as ga
from scripts.select_accepted_health import SelectionError, resolve_evidence_revision, select_report
from scripts.tests.test_append_set_isolation import NOW, accept, git
from scripts.tests.test_attestations import fixture_root, write
from scripts.verify_attestation_append import append_paths

ROOT = Path(__file__).resolve().parents[2]


def _case(tmp_path: Path) -> tuple[Path, str, str, str]:
    root, key = fixture_root(tmp_path / 'repo')
    ga.generate(root, key, NOW)
    pinned = accept(root)
    health = json.loads((root / 'health/latest.json').read_bytes())
    health['checked_at'] = (NOW + timedelta(days=2)).isoformat().replace('+00:00', 'Z')
    health['datasets'][0]['last_checked'] = health['checked_at']
    write(root / 'health/latest.json', health)
    ga.generate(root, key, NOW + timedelta(days=2), force_append=True)
    paths = append_paths(root, pinned)
    git(root, 'restore', '.')
    git(root, 'add', '--', *paths)
    git(root, 'commit', '-m', 'accept newer signed set')
    latest = git(root, 'rev-parse', 'HEAD')
    from scripts.verify_attestation_append import accepted_discovery
    return root, pinned, latest, accepted_discovery(root, latest)['current_head']


def test_later_accepted_set_covers_pinned_manifest(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    root, pinned, latest, head = _case(tmp_path)
    resolved = resolve_evidence_revision(root, pinned, latest)
    with caplog.at_level('INFO'):
        result = select_report(root, resolved, tmp_path / 'out', NOW + timedelta(days=2, hours=1), source_revision=pinned)
    assert resolved == latest
    assert result['accepted_chain_head'] == head
    assert result['accepted_main_commit'] == pinned
    assert result['report_age_status'] == 'current'
    assert any(resolved in record.message and head in record.message for record in caplog.records)


def test_only_expired_evidence_still_refuses(tmp_path: Path) -> None:
    root, pinned, latest, _ = _case(tmp_path)
    resolved = resolve_evidence_revision(root, pinned, latest)
    with pytest.raises(SelectionError, match='accepted report exceeds 36 hours or has future timestamps'):
        select_report(root, resolved, tmp_path / 'out', NOW + timedelta(days=4), source_revision=pinned)


def test_different_manifest_is_refused(tmp_path: Path) -> None:
    root, pinned, latest, _ = _case(tmp_path)
    manifest = json.loads((root / 'datapulse.json').read_bytes())
    manifest['datasets'][0]['url'] = 'https://different.invalid/'
    write(root / 'datapulse.json', manifest)
    git(root, 'add', 'datapulse.json')
    git(root, 'commit', '-m', 'different manifest')
    mismatch = git(root, 'rev-parse', 'HEAD')
    assert resolve_evidence_revision(root, pinned, mismatch) == latest
    with pytest.raises(SelectionError, match='manifest.*differs'):
        select_report(root, mismatch, tmp_path / 'out', NOW + timedelta(days=2, hours=1), source_revision=pinned)


def test_workflow_steps_resolve_and_select_later_head(tmp_path: Path) -> None:
    root, pinned, latest, head = _case(tmp_path)
    (root / 'scripts').mkdir()
    (root / 'scripts/select_accepted_health.py').write_bytes((ROOT / 'scripts/select_accepted_health.py').read_bytes())
    git(root, 'add', 'scripts/select_accepted_health.py')
    git(root, 'commit', '--amend', '--no-edit')
    latest = git(root, 'rev-parse', 'HEAD')
    remote = tmp_path / 'origin.git'
    subprocess.run(['git', 'clone', '--bare', str(root), str(remote)], check=True, capture_output=True)
    git(root, 'remote', 'add', 'origin', str(remote))
    git(root, 'checkout', '--detach', pinned)
    (root / 'scripts').symlink_to(ROOT / 'scripts', target_is_directory=True)
    runner = tmp_path / 'runner'
    runner.mkdir()
    output = tmp_path / 'output'
    env_file = tmp_path / 'environment'
    env = os.environ | {
        'PATH': f'{Path(sys.executable).parent}:{os.environ["PATH"]}',
        'PROMOTION_SOURCE_SHA': pinned, 'RUNNER_TEMP': str(runner),
        'GITHUB_OUTPUT': str(output), 'GITHUB_ENV': str(env_file),
    }
    steps = yaml.safe_load((ROOT / '.github/workflows/deploy-cloudflare-pages.yml').read_text())['jobs']['sign_health']['steps']
    materialise = next(step['run'] for step in steps if step.get('name') == 'Materialise accepted health selector from main')
    result = subprocess.run(['bash', '-c', materialise], cwd=root, env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    selector = runner / 'select_accepted_health.py'
    assert selector.read_bytes() == (ROOT / 'scripts/select_accepted_health.py').read_bytes()
    assert env_file.read_text().strip() == f'SELECT_ACCEPTED_HEALTH={selector}'
    env['SELECT_ACCEPTED_HEALTH'] = str(selector)
    env_file.write_text('')
    resolve = next(step['run'] for step in steps if step.get('id') == 'resolve_accepted_revision')
    result = subprocess.run(['bash', '-c', resolve], cwd=root, env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert env_file.read_text().strip() == f'RESOLVED_ACCEPTED_SHA={latest}'
    env['RESOLVED_ACCEPTED_SHA'] = latest
    select = next(step['run'] for step in steps if step.get('id') == 'select_accepted_health')
    select = select.replace('\"$SELECT_ACCEPTED_HEALTH\" --root .',
                            f'\"$SELECT_ACCEPTED_HEALTH\" --now {(NOW + timedelta(days=2, hours=1)).isoformat()} --root .')
    result = subprocess.run(['bash', '-c', select], cwd=root, env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f'Accepted evidence revision {latest} chain head {head}' in result.stdout
    identity = json.loads((runner / 'sigstore-publication/publication-identity.json').read_bytes())
    assert identity['accepted_main_commit'] == pinned
    assert identity['accepted_chain_head'] == head
    order = tmp_path / 'order'
    git(root, 'worktree', 'add', '--detach', '--no-checkout', str(order), latest)
    git_dir = git(order, 'rev-parse', '--absolute-git-dir')
    from scripts.attestation_sets import first_parent_order
    # The verifier receives the later history while the publication checkout
    # stays pinned, including when it invokes Git from another directory.
    command = ['git', 'rev-parse', 'HEAD']
    result = subprocess.run(command, cwd=root, env=env | {'GIT_DIR': git_dir, 'GIT_WORK_TREE': str(root)},
                            capture_output=True, text=True, check=True)
    assert result.stdout.strip() == latest
    assert git(root, 'rev-parse', 'HEAD') == pinned
    assert first_parent_order(order) == first_parent_order(root, latest)



@pytest.mark.parametrize('missing', ['origin', 'blob'])
def test_materialisation_fails_closed(tmp_path: Path, missing: str) -> None:
    root = tmp_path / 'repo'
    root.mkdir()
    git(root, 'init', '-b', 'main')
    git(root, 'config', 'user.name', 'Fixture')
    git(root, 'config', 'user.email', 'fixture@example.test')
    git(root, 'commit', '--allow-empty', '-m', 'no selector')
    if missing == 'blob':
        remote = tmp_path / 'origin.git'
        subprocess.run(['git', 'clone', '--bare', str(root), str(remote)], check=True, capture_output=True)
        git(root, 'remote', 'add', 'origin', str(remote))
    runner = tmp_path / 'runner'
    runner.mkdir()
    env_file = tmp_path / 'environment'
    steps = yaml.safe_load((ROOT / '.github/workflows/deploy-cloudflare-pages.yml').read_text())['jobs']['sign_health']['steps']
    materialise = next(step['run'] for step in steps if step.get('name') == 'Materialise accepted health selector from main')
    result = subprocess.run(['bash', '-c', materialise], cwd=root, capture_output=True, text=True, timeout=30,
                            env=os.environ | {'RUNNER_TEMP': str(runner), 'GITHUB_ENV': str(env_file)})
    assert result.returncode != 0
    assert ('Selector fetch failed' if missing == 'origin' else 'Selector blob missing') in result.stdout
    assert not env_file.exists()


def test_workflow_resolves_revision_and_preserves_age_gate() -> None:
    workflow = yaml.safe_load((ROOT / '.github/workflows/deploy-cloudflare-pages.yml').read_text())
    steps = workflow['jobs']['sign_health']['steps']
    resolve = next(step for step in steps if step.get('id') == 'resolve_accepted_revision')
    select = next(step for step in steps if step.get('id') == 'select_accepted_health')
    materialise = next(step for step in steps if step.get('name') == 'Materialise accepted health selector from main')
    assert steps.index(materialise) < steps.index(resolve) < steps.index(select)
    assert 'python3 "$SELECT_ACCEPTED_HEALTH" --resolve-revision' in resolve['run']
    assert 'python3 "$SELECT_ACCEPTED_HEALTH" --root .' in select['run']
    assert '--resolve-revision' in resolve['run']
    assert 'RESOLVED_ACCEPTED_SHA' in select['run']
    assert '--revision "$PROMOTION_SOURCE_SHA"' in select['run']
    assert '--source-revision "$SETTLED_SOURCE_SHA"' in select['run']
    source = (ROOT / 'scripts/select_accepted_health.py').read_text()
    assert 'accepted report exceeds 36 hours or has future timestamps' in source
    assert "age['report_age_status'] != 'current'" in source
