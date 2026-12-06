"""Verify/peel the late V2 avatar wiring without rewriting earlier SHA guards."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STAGE = 'avatar-message-preview-v2'
NODE = 'submodules/ChatListUI/Sources/Node/ChatListNode.swift'
ITEM = 'submodules/ChatListUI/Sources/Node/ChatListItem.swift'
HOST = 'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2PageInteractionHost.swift'
ROW = 'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenRowActions.swift'


def checked_plan():
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / (STAGE + '.json')).read_text())
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert plan['reference_build'] == 244 and plan['reference_source'] == '325957002f33f94213a0117b0462b09fe50d081f'
    assert set(plan['inputs']) == set(plan['outputs']) == {NODE, ITEM, HOST, ROW}
    assert hashlib.sha256((port / (STAGE + '.patch')).read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def source_contract(source):
    plan = checked_plan()
    for path, digest in plan['outputs'].items():
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
    return plan


def reverse_avatar(source, env):
    plan = checked_plan()
    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
    for path, digest in plan['outputs'].items():
        assert hashlib.sha256(git('show', ':' + path)).hexdigest() == digest, path
    git('apply', '--cached', '--reverse', '--whitespace=nowarn', ROOT / 'ios/upstream_13_5' / (STAGE + '.patch'))
    previous = {path: git('show', ':' + path) for path in plan['inputs']}
    for path, data in previous.items():
        assert hashlib.sha256(data).hexdigest() == plan['inputs'][path], path
    return previous


def previous_sources(source):
    """Four actual source blobs, private empty index, no intermediate tree needed."""
    plan = source_contract(source)
    with tempfile.TemporaryDirectory(prefix='avatar-v2-before-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        def git(*args):
            return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
        git('read-tree', '--empty')
        for path in plan['outputs']:
            blob = git('hash-object', '-w', '--no-filters', source / path).decode().strip()
            git('update-index', '--add', '--cacheinfo', '100644', blob, path)
        return reverse_avatar(source, env)
