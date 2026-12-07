"""Verify/peel late deleted-media fixes, including in minimal private indexes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from voice_transcription_followup import peel as peel_speech, previous_bytes as before_speech

ROOT = Path(__file__).resolve().parents[1]
STAGE = 'deleted-media-interactions'
CHAT = 'submodules/TelegramUI/Sources/ChatController.swift'
RUNTIME = 'submodules/NagramiXTranscription/Sources/Runtime.swift'
SETTINGS = 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift'
MENU = 'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift'


def checked_plan():
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / (STAGE + '.json')).read_text())
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert plan['reference_build'] == 244 and plan['reference_source'] == '325957002f33f94213a0117b0462b09fe50d081f'
    assert set(plan['inputs']) == set(plan['outputs']) == {CHAT, RUNTIME, SETTINGS, MENU}
    assert hashlib.sha256((port / (STAGE + '.patch')).read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def source_contract(source):
    plan = checked_plan()
    from voice_file_export import previous_sources
    before_voice = previous_sources(source)
    for path, digest in plan['outputs'].items():
        data = before_voice[path] if path in before_voice else before_speech(source, path)
        assert hashlib.sha256(data).hexdigest() == digest, path
    return plan


def reverse_deleted(source, env, paths=None):
    plan = checked_plan()
    selected = set(plan['outputs']) if paths is None else set(paths) & set(plan['outputs'])
    peel_speech(source, env, selected)
    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
    from voice_file_export import reverse_voice
    pending = [path for path in selected if hashlib.sha256(git('show', ':' + path)).hexdigest() != plan['inputs'][path]]
    reverse_voice(source, env, pending)
    changed = []
    for path in sorted(selected):
        digest = hashlib.sha256(git('show', ':' + path)).hexdigest()
        if digest == plan['inputs'][path]:
            continue
        assert digest == plan['outputs'][path], path
        changed.append(path)
    if changed:
        git('apply', '--cached', '--reverse', '--whitespace=nowarn', *['--include=' + path for path in changed], ROOT / 'ios/upstream_13_5' / (STAGE + '.patch'))
    previous = {path: git('show', ':' + path) for path in selected}
    for path, data in previous.items():
        assert hashlib.sha256(data).hexdigest() == plan['inputs'][path], path
    return previous


def previous_sources(source):
    plan = source_contract(source)
    with tempfile.TemporaryDirectory(prefix='deleted-media-before-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        def git(*args):
            return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
        git('read-tree', '--empty')
        for path in plan['outputs']:
            blob = git('hash-object', '-w', '--no-filters', '--', path).decode().strip()
            git('update-index', '--add', '--cacheinfo', '100644', blob, path)
        return reverse_deleted(source, env)
