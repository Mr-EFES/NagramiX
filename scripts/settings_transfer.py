"""Recover the exact files preceding the settings transfer stage for historical checks."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from retained_audio_on_device import PORT, peel_stages

PATCH = PORT / 'settings-transfer.patch'
LABELS = PORT / 'settings-transfer-localization.json'


@lru_cache(maxsize=1)
def checked_plan():
    plan = json.loads(PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'blocked-chat-list-previews.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    assert hashlib.sha256(LABELS.read_bytes()).hexdigest() == plan['localization_sha256']
    return plan


def peel(source, env, paths):
    plan = checked_plan()
    existing = {path for path, digest in plan['inputs'].items() if digest}
    return peel_stages(source, env, set(paths) & existing, [(plan, PATCH)])


def previous_bytes(source, path, data):
    plan = checked_plan()
    if not plan['inputs'].get(path) or hashlib.sha256(data).hexdigest() != plan['outputs'][path]:
        return data
    with tempfile.TemporaryDirectory(prefix='before-settings-transfer-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        git = ['git', '-C', str(source)]
        blob = subprocess.check_output([*git, 'hash-object', '-w', '--stdin'], input=data, env=env).decode().strip()
        subprocess.run([*git, 'update-index', '--add', '--cacheinfo', '100644', blob, path], env=env, check=True)
        return peel(source, env, [path])[path]
