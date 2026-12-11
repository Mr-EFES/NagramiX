"""Verify/reverse the final #244 parity layer without mutating native sources."""
import hashlib
import json
from pathlib import Path
import subprocess
from article_media_delivery import previous_bytes as before_article
from profile_background_effect import previous_bytes as before_profile_background
from pip_background_completion import peel as peel_pip_completion, previous_sources as before_pip_completion
from profile_birthday_format import previous_sources as before_profile_birthday
from retained_audio_on_device import affected_paths as retained_audio_paths
from tab_order_settings import checked_plan as tab_order_plan
from unified_attachment_replacement import checked_plan as replacement_plan, peel as peel_replacement
from video_background_audio_resume import previous_sources as before_video_audio_resume
from voice_transcription_followup import checked_plan as speech_plan, previous_bytes as before_speech, peel as peel_speech

ROOT = Path(__file__).resolve().parents[1]
STAGE = 'full-244-functional-parity'


def checked_plan():
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / (STAGE + '.json')).read_text())
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert plan['reference_source'] == '325957002f33f94213a0117b0462b09fe50d081f'
    assert plan['reference_build'] == 244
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


def reference_coverage(source):
    """Keep the complete reviewed reference scope bound to the real native tree."""
    contract_path = ROOT / 'ios/upstream_13_5/reference-244-source-coverage.json'
    contract = json.loads(contract_path.read_text())
    audit = json.loads((ROOT / 'docs/RELEASE_12_FULL_PORT_AUDIT.json').read_text())
    assert contract['reference_source'] == '325957002f33f94213a0117b0462b09fe50d081f'
    assert contract['reference_build'] == 244 and contract['reference_version'] == '1.0.7'
    assert contract['reference_pipeline_stages'] == 173
    assert hashlib.sha256(contract_path.read_bytes()).hexdigest() == audit['source_contract_sha256']
    assert audit['source_review_complete']
    assert len(contract['controlled_paths']) == 1005
    assert len(contract['generated_icons']) == 106
    assert not contract['unexplained_changes'] and not contract['unexplained_missing_paths']
    assert len(contract['feature_ids']) == len(set(contract['feature_ids'])) == 80
    assert {row['id'] for row in audit['features']} == set(contract['feature_ids'])
    assert all(row['status'] == 'source_reviewed' and row['reference_paths'] and row['target_paths'] and row['checks'] for row in audit['features'])
    from startup_localization import previous_sources
    before_startup = previous_sources(source)
    before_startup.update(before_pip_completion(source))
    before_startup.update(before_video_audio_resume(source))
    before_startup.update(before_profile_birthday(source))
    from avatar_preview_v2 import previous_sources as before_avatar_sources
    before_startup.update(before_avatar_sources(source))
    from voice_file_export import previous_sources as before_voice_sources
    before_startup.update(before_voice_sources(source))
    from deleted_media_interactions import previous_sources as before_deleted_sources
    before_startup.update(before_deleted_sources(source))
    from proxy_button_v2 import previous_sources as before_proxy_sources
    before_startup.update(before_proxy_sources(source))
    from proxy_icon_activation import previous_sources as before_activation_sources
    before_startup.update(before_activation_sources(source))
    from interface_settings_v2 import previous_sources as before_settings_sources
    for path, data in before_settings_sources(source).items():
        before_startup.setdefault(path, data)
    from features_runtime_fixes import previous_sources as before_features_sources
    for path, data in before_features_sources(source).items():
        before_startup.setdefault(path, data)
    from other_runtime_fixes import previous_sources as before_other_sources
    for path, data in before_other_sources(source).items():
        before_startup.setdefault(path, data)
    from postbox_single_value_crash import previous_sources as before_crash_sources
    for path, data in before_crash_sources(source).items():
        before_startup.setdefault(path, data)
    controlled_paths = {row['reference_path'] for row in contract['controlled_paths'] if row['target_sha256'] is not None}
    # before_speech also reverses later layers that touched the historical source.
    recent_paths = (speech_plan()['inputs'].keys() | replacement_plan()['inputs'].keys()
                    | tab_order_plan()['inputs'].keys() | retained_audio_paths())
    for path in sorted((controlled_paths & recent_paths) - before_startup.keys()):
        before_startup[path] = before_speech(source, path)
    # #244 predates ChatListV2: the old path ledger alone cannot prove that the
    # new 13.5 entry point still exposes its separate delete-without-block action.
    from validate_telegram_13_5_bot_delete import source_contract as bot_delete_contract
    bot_delete_contract(source)
    missing = []
    for row in contract['controlled_paths']:
        path = source / row['reference_path']
        if row['target_sha256'] is None:
            assert row['reference_path'] in contract['resolved_missing_paths']
            missing.append(row['reference_path'])
            continue
        reviewed_data = before_startup.get(row['reference_path'])
        if reviewed_data is None:
            reviewed_data = before_profile_background(source, row['reference_path'], before_article(source, row['reference_path'], path.read_bytes()))
        assert hashlib.sha256(reviewed_data).hexdigest() == row['target_sha256'], str(path)
    assert len(missing) == 4
    # Generated PNG compression can differ with the host imaging library.
    # The generator and all original 1.1 patches are frozen independently;
    # canonical local #244/generated bytes are recorded for review.
    for row in contract['generated_icons']:
        assert (source / row['path']).is_file(), row['path']
    inherited = contract['inherited_11']
    assert inherited['reference_11_source'] == '3378ea4573adc5e8b8c30e26750113fb1d27b7d1'
    assert inherited['all_11_bugfix_patches_preserved'] and inherited['original_patch_order_unchanged']
    for row in inherited['rows']:
        assert hashlib.sha256((ROOT / row['path']).read_bytes()).hexdigest() == row['sha256'], row['path']
    return {'controlled_paths': 1005, 'generated_icons': 106, 'reviewed_features': 80,
            'exact_custom_function_bodies': contract['exact_custom_function_bodies'],
            'reviewed_function_changes': len(contract['reviewed_function_changes']),
            'inherited_11_patches_preserved': True,
            'active_v2_bot_delete_without_block': True}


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
