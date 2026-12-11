"""Verify the live profile effect and recover the exact pre-effect sources for older checks."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from retained_audio_on_device import PORT, peel_stages
from chat_wallpaper import peel as peel_chat_wallpaper, previous_bytes as before_chat_wallpaper
from validate_local_copy_delivery import execute, run
from validate_localization_standard import strings
from validate_quick_format import block

PATCH = PORT / 'profile-background-effect.patch'
LABELS = PORT / 'profile-background-localization.json'
TITLE = 'NagramiX.Settings.Profiles.BackgroundEffect'
CATALOGS = 'submodules/NagramiXCore/Resources/'
SETTINGS = 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift'
UI = 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift'
PROFILE = 'submodules/TelegramUI/Components/PeerInfo/'
COVER = PROFILE + 'PeerInfoCoverComponent/'
VIEW = COVER + 'Sources/NagramiXProfileBackgroundEffectView.swift'
LEGACY = PROFILE + 'PeerInfoScreen/Sources/PeerInfoHeaderNode.swift'
V2 = PROFILE + 'ProfileScreen/'
V2_CORE = V2 + 'Sources/PageCore/ProfilePageCore.swift'
V2_PASS = V2 + 'Sources/PageCore/ProfilePageCore+Pass.swift'


@lru_cache(maxsize=1)
def checked_plan():
    plan = json.loads(PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'article-media-delivery.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert set(plan['outputs']) == set(plan['inputs']) == {
        SETTINGS, UI, VIEW, LEGACY, V2_CORE, V2_PASS, COVER + 'BUILD', V2 + 'BUILD'
    }
    assert plan['inputs'][VIEW] is None
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    assert hashlib.sha256(LABELS.read_bytes()).hexdigest() == plan['localization_sha256']
    return plan


@lru_cache(maxsize=1)
def catalog_lines():
    translations = json.loads(LABELS.read_text())[TITLE]
    return {
        f'{CATALOGS}{language}.lproj/Localizable.strings':
        f'"{TITLE}" = {json.dumps(value, ensure_ascii=False)};\n'.encode()
        for language, value in translations.items()
    }


def peel(source, env, paths):
    plan = checked_plan()
    requested = set(paths)
    peel_chat_wallpaper(source, env, requested)
    previous = peel_stages(source, env, requested & {path for path, digest in plan['inputs'].items() if digest}, [(plan, PATCH)])
    entries = bytearray()
    for path in sorted(requested & catalog_lines().keys()):
        indexed = subprocess.run(['git', 'show', ':' + path], cwd=source, env=env, capture_output=True)
        line = catalog_lines()[path]
        if indexed.returncode == 0 and indexed.stdout.endswith(line):
            data = indexed.stdout.removesuffix(line)
            blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=data, cwd=source, env=env).decode().strip()
            entries.extend(f'100644 {blob}\t{path}\0'.encode())
            previous[path] = data
    if entries:
        subprocess.run(['git', 'update-index', '-z', '--index-info'], input=entries, cwd=source, env=env, check=True)
    return previous


def previous_bytes(source, path, data):
    data = before_chat_wallpaper(source, path, data)
    if path in catalog_lines():
        return data.removesuffix(catalog_lines()[path])
    plan = checked_plan()
    if not plan['inputs'].get(path) or hashlib.sha256(data).hexdigest() != plan['outputs'][path]:
        return data
    with tempfile.TemporaryDirectory(prefix='before-profile-background-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=data, cwd=source, env=env).decode().strip()
        run(['git', 'update-index', '--add', '--cacheinfo', '100644', blob, path], cwd=source, env=env)
        return peel(source, env, [path])[path]


def validate(source, swiftc, work):
    for path, digest in checked_plan()['outputs'].items():
        data = before_chat_wallpaper(source, path, (source / path).read_bytes())
        assert hashlib.sha256(data).hexdigest() == digest, path
        if path.endswith('.swift'):
            run([swiftc, '-frontend', '-parse', source / path])

    labels = json.loads(LABELS.read_text())[TITLE]
    assert len(labels) == 71 and labels['ru'] == 'Эффект фона профиля'
    for code, label in labels.items():
        assert strings(source / f'{CATALOGS}{code}.lproj/Localizable.strings')[TITLE] == label, code

    view = (source / VIEW).read_text()
    legacy = (source / LEGACY).read_text()
    profile = (source / V2_PASS).read_text()
    assert 'effect.update(context: self.context, peer: peer, theme: presentationData.theme)' in legacy
    assert 'self.backgroundBannerView.addSubview(effect)' in legacy
    assert 'self.isAvatarExpanded || state.isEditing ? 0.0' in legacy
    assert 'self.applyProfileBackgroundEffect(' in block(profile, 'func applyHeaderMotion(')
    assert 'insertSubview(effect, belowSubview: anchor)' in profile
    assert 'writer.frame(effect,' in profile and 'writer.alpha(effect,' in profile
    assert 'isMediaOnly != true' in profile and '!self.isEditing && !self.isSearching && !self.isSelecting' in profile
    assert 'ProfileBackgroundEffect' in (source / V2_CORE).read_text()
    assert 'import PeerInfoCoverComponent' in profile and 'PeerInfo/PeerInfoCoverComponent' in (source / V2 / 'BUILD').read_text()
    assert 'import NagramiXCore' in view and 'NagramiXCore:NagramiXCore' in (source / COVER / 'BUILD').read_text()
    assert 'glow.type = .radial' in view and 'animation.duration = 0.28' in view
    assert 'UIAccessibility.isReduceMotionEnabled' in view and 'reduceMotionStatusDidChangeNotification' in view
    refresh = block(view, 'private func refreshColor(')
    assert refresh.index('profileBackgroundEffectEnabled') < refresh.index('effectiveProfileColor') < refresh.index('smallProfileImage')
    assert 'self.avatarColor ?? theme.list.itemAccentColor' in refresh
    assert 'context.engine.resources' in refresh and '.postbox' not in refresh
    assert 'resources.data(resource: EngineMediaResource(representation.resource))' in refresh
    assert 'if initial.isComplete' in refresh and 'resources.fetch(reference: reference' in refresh
    assert 'value.read().flatMap(nagramiXProfileAvatarColor)' in refresh
    assert 'decodeUntrustedImage(data, fittingPixelSize: size)' in view
    assert 'self.avatarKey == key' in refresh and 'self.avatarDisposable.set(nil)' in view
    assert 'glow.colors = tint.map' in view and '$0.withAlphaComponent(0).cgColor' in view
    ui = (source / UI).read_text()
    assert 'case .profileBackgroundEffect: return 170' in ui
    assert '.profilesHeader, .profileBackgroundEffect(settings.profileBackgroundEffect)' in ui
    assert 'updateProfileBackgroundEffect: { value in update { $0.profileBackgroundEffect = value } }' in ui
    assert ui.count(f'nagramiXLocalized("{TITLE}")') == 2

    settings = (source / SETTINGS).read_text()
    assert 'profileBackgroundEffect: self.profileBackgroundEffectEnabled' in settings
    fragments = {
        'KEY': next(line.strip() for line in settings.splitlines() if 'static let profileBackgroundEffect =' in line),
        'GETTER': block(settings, 'public static var profileBackgroundEffectEnabled:').replace('UserDefaults.standard', 'defaults'),
        'SAVE': next(line.strip() for line in settings.splitlines() if 'defaults.set(value.profileBackgroundEffect,' in line)
                    .replace('value.profileBackgroundEffect', 'enabled'),
        'DOMINANT': block(view, 'private func nagramiXProfileDominantColor('),
    }
    fixture = (Path(__file__).with_name('tests') / 'NagramiXProfileBackgroundEffect.swift').read_text()
    for key, value in fragments.items():
        fixture = fixture.replace('/* ' + key + ' */', value)
    for result in execute(swiftc, work, 'ProfileBackgroundEffect', fixture):
        print(result['mode'], result['output'], flush=True)
