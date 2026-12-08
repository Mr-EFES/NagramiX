"""Read the verified №281 inputs of the retained transcription follow-up."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1] / 'ios/upstream_13_5'
PATCH = PORT / 'retained-audio-on-device.patch'


def checked_plan():
    plan = json.loads(PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'attachment-replacement-controller-api.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'] and plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def peel(source, env, paths):
    plan = checked_plan()

    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)

    selected = [path for path in sorted(set(paths) & plan['outputs'].keys())
                if git('ls-files', '--', path)
                and hashlib.sha256(git('show', ':' + path)).hexdigest() == plan['outputs'][path]]
    if selected:
        git('apply', '--cached', '--reverse', '--whitespace=nowarn',
            *['--include=' + path for path in selected], PATCH)
    previous = {path: git('show', ':' + path) for path in selected}
    for path, data in previous.items():
        assert hashlib.sha256(data).hexdigest() == plan['inputs'][path], path
    return previous


def previous_bytes(source, path):
    data = (source / path).read_bytes()
    plan = checked_plan()
    if hashlib.sha256(data).hexdigest() != plan['outputs'].get(path):
        return data
    with tempfile.TemporaryDirectory(prefix='before-retained-audio-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        command = ['git', '-C', str(source)]
        blob = subprocess.check_output([*command, 'hash-object', '-w', '--stdin'], input=data, env=env).decode().strip()
        subprocess.run([*command, 'update-index', '--add', '--cacheinfo', '100644', blob, path], env=env, check=True)
        return peel(source, env, [path])[path]
