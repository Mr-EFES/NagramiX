"""Verify/peel the Features audit fixes stage."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STAGE = 'features-runtime-fixes'
COMPONENT = 'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenComponent.swift'
STORIES = 'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenStories.swift'
APP = 'submodules/TelegramUI/Sources/ApplicationContext.swift'
GHOST = 'submodules/TelegramCore/Sources/NagramiXGhostReadActions.swift'
CORE = 'submodules/TelegramCore/Sources/State/Core/SyncCoreReadStateExecutors.swift'



def checked_plan():
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / (STAGE + '.json')).read_text())
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert set(plan['inputs']) == set(plan['outputs']) == {COMPONENT, STORIES, APP, GHOST, CORE}
    assert hashlib.sha256((port / (STAGE + '.patch')).read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def source_contract(source):
    plan = checked_plan()
    for path, digest in plan['outputs'].items():
        from other_runtime_fixes import previous_bytes
        assert hashlib.sha256(previous_bytes(source, path)).hexdigest() == digest, path
    return plan


def reverse_features(source, env, paths=None):
    plan = checked_plan()
    selected = set(plan['outputs']) if paths is None else set(paths) & set(plan['outputs'])
    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
    from other_runtime_fixes import peel_current_other
    peel_current_other(source, env, selected)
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


def peel_current_features(source, env, paths):
    """Older validators also accept their already-peeled inputs; keep their guards."""
    plan = checked_plan()
    from other_runtime_fixes import peel_current_other
    peel_current_other(source, env, paths)
    selected = []
    for path in sorted(set(paths) & set(plan['outputs'])):
        data = subprocess.check_output(['git', 'show', ':' + path], cwd=source, env=env)
        if hashlib.sha256(data).hexdigest() == plan['outputs'][path]:
            selected.append(path)
    return reverse_features(source, env, selected)


def previous_sources(source):
    plan = source_contract(source)
    with tempfile.TemporaryDirectory(prefix='features-before-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        def git(*args):
            return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
        git('read-tree', '--empty')
        for path in plan['outputs']:
            from other_runtime_fixes import previous_bytes
            blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=previous_bytes(source, path), cwd=source, env=env).decode().strip()
            git('update-index', '--add', '--cacheinfo', '100644', blob, path)
        return reverse_features(source, env)
