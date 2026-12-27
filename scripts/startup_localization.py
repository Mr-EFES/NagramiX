"""Validate the post-267 startup layer and recover its previous source privately."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from album_editor import peel, verify_stage_outputs

ROOT = Path(__file__).resolve().parents[1]
PATHS = {
    'submodules/RMIntro/PublicHeaders/RMIntro/RMIntroViewController.h',
    'submodules/RMIntro/Sources/platform/ios/RMIntroViewController.m',
    'submodules/AuthorizationUI/Sources/AuthorizationSequenceSplashController.swift',
    'submodules/AuthorizationUI/Sources/AuthorizationSequenceController.swift',
}


def checked_plan():
    folder = ROOT / 'ios/upstream_13_5'
    plan = json.loads((folder / 'startup-localization.json').read_text())
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert plan['reference_package'] == 267
    assert set(plan['inputs']) == set(plan['outputs']) == PATHS
    assert hashlib.sha256((folder / 'startup-localization.patch').read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def source_contract(source):
    plan = checked_plan()
    logo = verify_stage_outputs(source, 'onboarding-transition-logo')
    assert logo['inputs'] == {path: plan['outputs'][path] for path in logo['outputs']}
    for path, digest in plan['outputs'].items():
        if path not in logo['outputs']:
            assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
    return plan


def previous_sources(source):
    """No old tree object or writes to the checkout/index are needed in CI."""
    plan = source_contract(source)
    with tempfile.TemporaryDirectory(prefix='startup-source-proof-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        def git(*args):
            return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
        git('read-tree', '--empty')
        for path in sorted(PATHS):
            blob = git('hash-object', '-w', '--no-filters', '--', path).decode().strip()
            git('update-index', '--add', '--cacheinfo', '100644', blob, path)
        peel(source, env, PATHS)
        for path, digest in plan['outputs'].items():
            assert hashlib.sha256(git('show', ':' + path)).hexdigest() == digest, path
        git('apply', '--cached', '--reverse', '--whitespace=nowarn', ROOT / 'ios/upstream_13_5/startup-localization.patch')
        previous = {path: git('show', ':' + path) for path in PATHS}
        for path, data in previous.items():
            assert hashlib.sha256(data).hexdigest() == plan['inputs'][path], path
        return previous
