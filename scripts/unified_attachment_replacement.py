"""Reconstruct the native source before the unified attachment replacement."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from tab_order_settings import peel as peel_tab_order, previous_bytes as before_tab_order

ROOT = Path(__file__).resolve().parents[1]
STAGE = 'unified-attachment-replacement'
PORT = ROOT / 'ios/upstream_13_5'
PATCH = PORT / (STAGE + '.patch')


def checked_plan():
    plan = json.loads((PORT / (STAGE + '.json')).read_text())
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert plan['inputs'] and plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def peel(source, env, paths=None):
    plan = checked_plan()
    paths = plan['outputs'].keys() if paths is None else paths
    peel_tab_order(source, env, paths)
    selected = set(paths) & plan['outputs'].keys()

    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)

    current = {path: git('show', ':' + path) for path in sorted(selected)}
    changed = []
    for path, data in current.items():
        digest = hashlib.sha256(data).hexdigest()
        if digest == plan['outputs'][path]:
            changed.append(path)
    if changed:
        git('apply', '--cached', '--reverse', '--whitespace=nowarn',
            *['--include=' + path for path in changed], PATCH)
    for path in changed:
        current[path] = git('show', ':' + path)
        assert hashlib.sha256(current[path]).hexdigest() == plan['inputs'][path], path
    return current


def previous_bytes(source, path):
    data = before_tab_order(source, path)
    plan = checked_plan()
    if path not in plan['outputs'] or hashlib.sha256(data).hexdigest() == plan['inputs'][path]:
        return data
    assert hashlib.sha256(data).hexdigest() == plan['outputs'][path], path
    with tempfile.TemporaryDirectory(prefix='before-attachment-replacement-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=data, cwd=source, env=env).decode().strip()
        subprocess.run(['git', 'update-index', '--add', '--cacheinfo', '100644', blob, path], cwd=source, env=env, check=True)
        return peel(source, env, [path])[path]
