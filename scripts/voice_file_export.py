"""Verify/peel the voice Files export layer without altering native sources."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from voice_transcription_followup import peel as peel_speech, previous_bytes as before_speech

ROOT = Path(__file__).resolve().parents[1]
STAGE = 'voice-file-export'
UI = 'submodules/TelegramUI/Sources/'
CHAT = UI + 'ChatController.swift'
MENU = UI + 'ChatInterfaceStateContextMenus.swift'
SAVE = UI + 'Chat/NagramiXArchivedMediaSave.swift'
STRINGS = 'submodules/NagramiXCore/Sources/NagramiXPresentationStrings.swift'
KEY = 'NagramiX.Archive.SaveFile'


def checked_plan():
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / (STAGE + '.json')).read_text())
    translations = json.loads((port / (STAGE + '-localization.json')).read_text())
    codes = {x['code'] for x in json.loads((ROOT / 'ios/app_language_localization/languages.json').read_text())['languages']}
    paths = {CHAT, MENU, SAVE, STRINGS} | {f'submodules/NagramiXCore/Resources/{code}.lproj/Localizable.strings' for code in codes}
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert set(plan['inputs']) == set(plan['outputs']) == paths
    assert set(translations) == {KEY} and set(translations[KEY]) == codes
    assert translations[KEY]['ru'] == 'Сохранить файл' and translations[KEY]['en'] == 'Save file'
    assert all(v.strip() for v in translations[KEY].values())
    assert hashlib.sha256((port / (STAGE + '.patch')).read_bytes()).hexdigest() == plan['patch_sha256']
    assert hashlib.sha256((port / (STAGE + '-localization.json')).read_bytes()).hexdigest() == plan['localization_sha256']
    return plan


def source_contract(source):
    plan = checked_plan()
    from interface_settings_v2 import previous_sources
    before_settings = previous_sources(source)
    for path, digest in plan['outputs'].items():
        data = before_settings[path] if path in before_settings else before_speech(source, path)
        assert hashlib.sha256(data).hexdigest() == digest, path
    return plan


def reverse_voice(source, env, paths=None):
    plan = checked_plan()
    selected = set(plan['outputs']) if paths is None else set(paths) & set(plan['outputs'])
    peel_speech(source, env, selected)
    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
    from interface_settings_v2 import peel_current_settings
    peel_current_settings(source, env, selected)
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
    with tempfile.TemporaryDirectory(prefix='voice-file-before-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        def git(*args):
            return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
        git('read-tree', '--empty')
        for path in plan['outputs']:
            blob = git('hash-object', '-w', '--no-filters', '--', path).decode().strip()
            git('update-index', '--add', '--cacheinfo', '100644', blob, path)
        return reverse_voice(source, env)
