"""Read the voice transcription checkpoint without changing the original index."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from unified_attachment_replacement import peel as peel_attachment_replacement, previous_bytes as before_attachment_replacement

ROOT = Path(__file__).resolve().parents[1]
STAGE = 'voice-transcription-followup'
PORT = ROOT / 'ios/upstream_13_5'
PATCH = PORT / (STAGE + '.patch')


def checked_plan():
    plan = json.loads((PORT / (STAGE + '.json')).read_text())
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def peel(source, env, paths):
    peel_attachment_replacement(source, env, paths)
    plan = checked_plan()

    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)

    selected = [path for path in sorted(set(paths) & plan['outputs'].keys())
                if hashlib.sha256(git('show', ':' + path)).hexdigest() == plan['outputs'][path]]
    if selected:
        git('apply', '--cached', '--reverse', '--whitespace=nowarn',
            *['--include=' + path for path in selected], PATCH)
    previous = {path: git('show', ':' + path) for path in selected}
    for path, data in previous.items():
        assert hashlib.sha256(data).hexdigest() == plan['inputs'][path], path
    return previous


def previous_bytes(source, path):
    data = before_attachment_replacement(source, path)
    plan = checked_plan()
    if path not in plan['outputs']:
        return data
    digest = hashlib.sha256(data).hexdigest()
    if digest == plan['inputs'][path]:
        return data
    assert digest == plan['outputs'][path], path
    with tempfile.TemporaryDirectory(prefix='voice-transcription-before-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        def git(*args, **kwargs):
            return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env, **kwargs)
        blob = git('hash-object', '-w', '--stdin', input=data).decode().strip()
        git('update-index', '--add', '--cacheinfo', '100644', blob, path)
        return peel(source, env, [path])[path]
