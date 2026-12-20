"""Recover the exact files preceding the settings transfer stage for historical checks."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from album_editor import peel as peel_album, previous_bytes as before_album
from retained_audio_on_device import PORT, peel_stages

PATCH = PORT / 'settings-transfer.patch'
LABELS = PORT / 'settings-transfer-localization.json'
RECOVERY_PATCH = PORT / 'settings-transfer-recovery.patch'
SQUARE_AVATARS_PATCH = PORT / 'square-chat-avatars.patch'


@lru_cache(maxsize=1)
def checked_plan():
    plan = json.loads(PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'blocked-chat-list-previews.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    assert hashlib.sha256(LABELS.read_bytes()).hexdigest() == plan['localization_sha256']
    return plan


@lru_cache(maxsize=1)
def checked_recovery_plan():
    plan = json.loads(RECOVERY_PATCH.with_suffix('.json').read_text())
    previous = checked_plan()
    assert plan['upstream_pin'] == previous['upstream_pin'] and plan['base_tree'] == previous['native_tree']
    assert plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(RECOVERY_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


@lru_cache(maxsize=1)
def checked_square_avatars_plan():
    plan = json.loads(SQUARE_AVATARS_PATCH.with_suffix('.json').read_text())
    assert plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(SQUARE_AVATARS_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def peel(source, env, paths):
    recovery = checked_recovery_plan()
    plan = checked_plan()
    paths = set(paths)
    restore = peel_stages(source, env, paths, [(checked_square_avatars_plan(), SQUARE_AVATARS_PATCH)])
    restore.update(peel_album(source, env, paths))
    restore.update(peel_stages(source, env, paths & {path for path, digest in recovery['inputs'].items() if digest},
                               [(recovery, RECOVERY_PATCH)]))
    restore.update(peel_stages(source, env, paths & {path for path, digest in plan['inputs'].items() if digest},
                              [(plan, PATCH)]))
    return restore


def previous_bytes(source, path, data):
    data = before_album(source, path, data)
    digest = hashlib.sha256(data).hexdigest()
    if not any(plan['inputs'].get(path) and digest == plan['outputs'][path]
               for plan in (checked_square_avatars_plan(), checked_recovery_plan(), checked_plan())):
        return data
    with tempfile.TemporaryDirectory(prefix='before-settings-transfer-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        git = ['git', '-C', str(source)]
        blob = subprocess.check_output([*git, 'hash-object', '-w', '--stdin'], input=data, env=env).decode().strip()
        subprocess.run([*git, 'update-index', '--add', '--cacheinfo', '100644', blob, path], env=env, check=True)
        return peel(source, env, [path])[path]
