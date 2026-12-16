"""Verify the storage-management stage and restore paths for historical checks."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from retained_audio_on_device import PORT, peel_stages
from settings_transfer import peel as peel_settings_transfer, previous_bytes as before_settings_transfer

PATCH = PORT / 'storage-management.patch'
SIZE_PATCH = PORT / 'storage-file-size-metadata.patch'
LABELS = PORT / 'storage-management-localization.json'
SETTINGS = 'submodules/SettingsUI/Sources/Data and Storage/'
MANAGER = SETTINGS + 'NagramiXStorageManager.swift'
WALLPAPER = 'submodules/NagramiXCore/Sources/NagramiXChatWallpaperSettings.swift'
FILES = 'submodules/NagramiXMediaSettings/Sources/NagramiXStorageFileSize.swift'


@lru_cache(maxsize=1)
def checked_plan():
    plan = json.loads(PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'message-drafts.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    assert hashlib.sha256(LABELS.read_bytes()).hexdigest() == plan['localization_sha256']
    return plan


def peel(source, env, paths):
    plan = checked_plan()
    previous = peel_settings_transfer(source, env, paths)
    previous.update(peel_stages(source, env, set(paths) & {path for path, digest in plan['inputs'].items() if digest},
                                [(plan, PATCH)]))
    return previous


def previous_bytes(source, path, data):
    data = before_settings_transfer(source, path, data)
    plan = checked_plan()
    if not plan['inputs'].get(path) or hashlib.sha256(data).hexdigest() != plan['outputs'][path]:
        return data
    with tempfile.TemporaryDirectory(prefix='before-storage-management-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=data, cwd=source, env=env).decode().strip()
        subprocess.run(['git', 'update-index', '--add', '--cacheinfo', '100644', blob, path], cwd=source, env=env, check=True)
        return peel(source, env, [path])[path]


def validate(source, swiftc, work):
    from original_video_mode_runtime import SIGNALS, signal_library
    from validate_local_copy_delivery import execute, run
    from validate_localization_standard import strings
    from validate_quick_format import block

    plan = checked_plan()
    size_plan = json.loads(SIZE_PATCH.with_suffix('.json').read_text())
    assert size_plan['upstream_pin'] == plan['upstream_pin']
    assert size_plan['inputs'] == {FILES: plan['outputs'][FILES]}
    assert set(size_plan['outputs']) == {FILES}
    assert hashlib.sha256(SIZE_PATCH.read_bytes()).hexdigest() == size_plan['patch_sha256']
    for path, digest in (plan['outputs'] | size_plan['outputs']).items():
        assert hashlib.sha256(before_settings_transfer(source, path, (source / path).read_bytes())).hexdigest() == digest, path
    run([swiftc, '-frontend', '-parse', *[source / path for path in plan['outputs'] if path.endswith('.swift')]])

    labels = json.loads(LABELS.read_text())
    languages = set(labels['NagramiX.Storage.Title'])
    assert len(languages) == 71 and all(set(values) == languages for values in labels.values())
    for language in languages:
        catalog = strings(source / f'submodules/NagramiXCore/Resources/{language}.lproj/Localizable.strings')
        assert all(catalog[key] == values[language] for key, values in labels.items()), language
        assert 'NagramiX.ChatWallpaper.Video' in catalog, language

    parent = (source / (SETTINGS + 'DataAndStorageSettingsController.swift')).read_text()
    assert parent.index('entries.append(.storageUsage(') < parent.index('entries.append(.nagramiXStorage(') < parent.index('entries.append(.networkUsage(')
    assert 'NagramiXStorageController(context: context, manager: storageManager)' in parent
    assert 'controller.didAppear = { _ in storageManager.reload() }' in parent
    ui = (source / (SETTINGS + 'NagramiXStorageController.swift')).read_text()
    assert 'select.staysInRow = true' in ui
    assert 'if selection.contains(.archive)' in block(ui, 'private func requestCleanup()')
    assert 'text: strings.nagramiXClearMessageArchiveConfirm' in ui
    for model, active_key in (('Models.swift', 'self.tasks[model] == nil'), ('VoskModels.swift', 'self.active[model.name] == nil')):
        text = (source / ('submodules/NagramiXTranscription/Sources/' + model)).read_text()
        assert 'self.remove(model)' in block(text, '    func removeStoredModels()')
        assert active_key in block(text, 'func remove(_ model:')
        assert 'self.leases[' in block(text, 'func remove(_ model:')

    signal_sources = source / SIGNALS
    signals = [signal_library(source), (signal_sources / 'Bag.swift').read_text()]
    signals.extend(block((signal_sources / filename).read_text(), marker) for filename, marker in [
        ('Promise.swift', 'public final class ValuePromise<'),
        ('Signal_Combine.swift', 'public func combineLatest<T1, T2, E>(queue: Queue? = nil, _ s1: Signal<T1, E>, _ s2:'),
        ('Signal_Combine.swift', 'public func combineLatest<T1, T2, T3, E>(queue:'),
        ('Signal_Mapping.swift', 'private class DistinctUntilChangedContext<'),
        ('Signal_Mapping.swift', 'public func distinctUntilChanged<T: Equatable, E>'),
    ])
    wallpaper = (source / WALLPAPER).read_text()
    live_root = block(wallpaper, 'private static func root(')
    wallpaper = wallpaper.replace(live_root, live_root.split('{', 1)[0] + '{ return wallpaperFolder }')
    manager = '\n'.join(line for line in (source / MANAGER).read_text().splitlines() if not line.startswith('import '))
    template = (Path(__file__).with_name('tests') / 'NagramiXStorageManagement.swift').read_text()
    code = '\n'.join(['import Foundation', *signals, (source / FILES).read_text(), wallpaper, manager, template])
    for result in execute(swiftc, work, 'StorageManagement', code):
        print(result['mode'], result['output'], flush=True)
