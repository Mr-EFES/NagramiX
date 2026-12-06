"""Verify/peel the Postbox scalar crash fix stage."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STAGE = 'postbox-single-value-crash'
ENCODER = 'submodules/Postbox/Sources/Utils/Encoder/AdaptedPostboxEncoder.swift'
SCALAR_ENCODER = 'submodules/Postbox/Sources/Utils/Encoder/AdaptedPostboxSingleValueEncodingContainer.swift'
DECODER = 'submodules/Postbox/Sources/Utils/Decoder/AdaptedPostboxDecoder.swift'
SCALAR_DECODER = 'submodules/Postbox/Sources/Utils/Decoder/AdaptedPostboxSingleValueDecodingContainer.swift'


def checked_plan():
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / (STAGE + '.json')).read_text())
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert set(plan['inputs']) == set(plan['outputs']) == {ENCODER, SCALAR_ENCODER, DECODER, SCALAR_DECODER}
    assert hashlib.sha256((port / (STAGE + '.patch')).read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def source_contract(source):
    plan = checked_plan()
    for path, digest in plan['outputs'].items():
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
    return plan


def reverse_crash(source, env, paths=None):
    plan = checked_plan()
    selected = set(plan['outputs']) if paths is None else set(paths) & set(plan['outputs'])
    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
    changed = []
    for path in sorted(selected):
        digest = hashlib.sha256(git('show', ':' + path)).hexdigest()
        if digest == plan['inputs'][path]:
            continue
        assert digest == plan['outputs'][path], path
        changed.append(path)
    if changed:
        git('apply', '--cached', '--reverse', '--whitespace=nowarn', *['--include=' + p for p in changed], ROOT / 'ios/upstream_13_5' / (STAGE + '.patch'))
    previous = {path: git('show', ':' + path) for path in selected}
    for path, data in previous.items():
        assert hashlib.sha256(data).hexdigest() == plan['inputs'][path], path
    return previous


def peel_current_crash(source, env, paths):
    plan = checked_plan()
    selected = []
    for path in sorted(set(paths) & set(plan['outputs'])):
        data = subprocess.check_output(['git', 'show', ':' + path], cwd=source, env=env)
        if hashlib.sha256(data).hexdigest() == plan['outputs'][path]:
            selected.append(path)
    return reverse_crash(source, env, selected)


def previous_bytes(source, path):
    plan = checked_plan()
    data = (source / path).read_bytes()
    if path not in plan['outputs']:
        return data
    digest = hashlib.sha256(data).hexdigest()
    if digest == plan['inputs'][path]:
        return data
    assert digest == plan['outputs'][path], path
    return previous_sources(source)[path]


def previous_sources(source):
    plan = source_contract(source)
    with tempfile.TemporaryDirectory(prefix='postbox-before-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        def git(*args):
            return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
        git('read-tree', '--empty')
        for path in plan['outputs']:
            blob = git('hash-object', '-w', '--no-filters', source / path).decode().strip()
            git('update-index', '--add', '--cacheinfo', '100644', blob, path)
        return reverse_crash(source, env)
