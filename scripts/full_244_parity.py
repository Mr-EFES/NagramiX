"""Verify or reverse the message and media patch within the Telegram 13.5 overlay."""
import hashlib
import json
from pathlib import Path
import subprocess
from pip_background_completion import peel as peel_pip_completion, previous_sources as before_pip_completion
from unified_attachment_replacement import peel as peel_replacement
from voice_transcription_followup import previous_bytes as before_speech, peel as peel_speech

ROOT = Path(__file__).resolve().parents[1]
STAGE = 'full-244-functional-parity'


def checked_plan():
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / (STAGE + '.json')).read_text())
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert plan['inputs'].keys() == plan['outputs'].keys() and plan['inputs']
    assert hashlib.sha256((port / (STAGE + '.patch')).read_bytes()).hexdigest() == plan['patch_sha256']
    for name in plan['inputs']:
        path = Path(name)
        assert not path.is_absolute() and '..' not in path.parts and '.git' not in path.parts and path.as_posix() == name
    return plan


def source_contract(source):
    plan = checked_plan()
    from deleted_media_interactions import previous_sources
    from voice_file_export import previous_sources as before_voice_sources
    before_deleted = before_voice_sources(source)
    before_deleted.update(previous_sources(source))
    before_deleted.update(before_pip_completion(source))
    from interface_settings_v2 import previous_sources as before_settings_sources
    for path, data in before_settings_sources(source).items():
        before_deleted.setdefault(path, data)
    from features_runtime_fixes import previous_sources as before_features_sources
    for path, data in before_features_sources(source).items():
        before_deleted.setdefault(path, data)
    for path, digest in plan['outputs'].items():
        data = before_deleted[path] if path in before_deleted else before_speech(source, path)
        assert hashlib.sha256(data).hexdigest() == digest, path
    return plan


def reverse_parity(source, env, *, paths=None, already_reversed=False):
    """Explicit path subsets allow existing minimal CI indexes to stay minimal."""
    plan = checked_plan()
    selected = list(plan['inputs'] if paths is None else paths)
    assert selected and set(selected) <= plan['inputs'].keys()
    peel_pip_completion(source, env, selected)
    peel_replacement(source, env, selected)
    peel_speech(source, env, selected)
    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
    from features_runtime_fixes import peel_current_features
    peel_current_features(source, env, selected)
    from interface_settings_v2 import peel_current_settings
    peel_current_settings(source, env, selected)
    current = {path: git('show', ':' + path) for path in selected}
    digests = {path: hashlib.sha256(data).hexdigest() for path, data in current.items()}
    if already_reversed and all(digests[path] == plan['inputs'][path] for path in selected):
        return current
    from voice_file_export import reverse_voice, checked_plan as voice_plan
    voice = voice_plan()
    latest = [path for path in selected if path in voice['outputs'] and hashlib.sha256(current[path]).hexdigest() == voice['outputs'][path]]
    reverse_voice(source, env, latest)
    from deleted_media_interactions import reverse_deleted
    reverse_deleted(source, env, selected)
    current = {path: git('show', ':' + path) for path in selected}
    digests = {path: hashlib.sha256(data).hexdigest() for path, data in current.items()}
    for path in selected:
        assert digests[path] == plan['outputs'][path], path
    patch = ROOT / 'ios/upstream_13_5' / (STAGE + '.patch')
    includes = ['--include=' + path for path in selected]
    git('apply', '--cached', '--reverse', '--whitespace=nowarn', *includes, patch)
    previous = {path: git('show', ':' + path) for path in selected}
    for path, data in previous.items():
        assert hashlib.sha256(data).hexdigest() == plan['inputs'][path], path
    return previous
