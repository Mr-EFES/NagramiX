"""Verify the chat wallpaper stage and recover sources used by older checks."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from retained_audio_on_device import PORT, peel_stages
from validate_local_copy_delivery import execute, run
from validate_localization_standard import strings
from validate_quick_format import block

PATCH = PORT / 'chat-wallpaper.patch'
PRESENTATION_PATCH = PORT / 'chat-wallpaper-presentation.patch'
GRADIENT_PATCH = PORT / 'chat-wallpaper-gradient.patch'
LABELS = PORT / 'chat-wallpaper-localization.json'
GRADIENT_LABELS = PORT / 'chat-wallpaper-gradient-localization.json'
CATALOG = 'submodules/NagramiXCore/Resources/'
SETTINGS = 'submodules/NagramiXCore/Sources/NagramiXChatWallpaperSettings.swift'
PAGE = 'submodules/SettingsUI/Sources/NagramiXChatWallpaperController.swift'
UI = 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift'
CHAT = 'submodules/TelegramUI/Sources/ChatController.swift'
CHAT_NODE = 'submodules/TelegramUI/Sources/ChatControllerNode.swift'
WALLPAPER = 'submodules/WallpaperBackgroundNode/'
VIEW = WALLPAPER + 'Sources/NagramiXChatWallpaperView.swift'
BACKGROUND = WALLPAPER + 'Sources/WallpaperBackgroundNode.swift'


@lru_cache(maxsize=1)
def checked_plan():
    plan = json.loads(PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'profile-background-effect.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert set(plan['outputs']) == set(plan['inputs']) == {
        SETTINGS, PAGE, UI, CHAT, CHAT_NODE, VIEW, BACKGROUND, WALLPAPER + 'BUILD',
    }
    assert {path for path, digest in plan['inputs'].items() if digest is None} == {SETTINGS, PAGE, VIEW}
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    assert hashlib.sha256(LABELS.read_bytes()).hexdigest() == plan['localization_sha256']
    return plan


@lru_cache(maxsize=1)
def checked_presentation_plan():
    plan = json.loads(PRESENTATION_PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'picker-caption-draft.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'] == {path: checked_plan()['outputs'][path] for path in (CHAT, PAGE, VIEW, BACKGROUND)}
    assert plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(PRESENTATION_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


@lru_cache(maxsize=1)
def checked_gradient_plan():
    plan = json.loads(GRADIENT_PATCH.with_suffix('.json').read_text())
    base = checked_presentation_plan()
    previous = checked_plan()['outputs'] | base['outputs']
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'] == {path: previous[path] for path in (SETTINGS, PAGE, VIEW)}
    assert plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(GRADIENT_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    assert hashlib.sha256(GRADIENT_LABELS.read_bytes()).hexdigest() == plan['localization_sha256']
    return plan


@lru_cache(maxsize=2)
def catalog_lines(labels_path):
    labels = json.loads(labels_path.read_text())
    return {
        f'{CATALOG}{language}.lproj/Localizable.strings': ''.join(
            f'{json.dumps(key, ensure_ascii=False)} = {json.dumps(translations[language], ensure_ascii=False)};\n'
            for key, translations in labels.items()
        ).encode()
        for language in next(iter(labels.values()))
    }


def peel(source, env, paths):
    plan = checked_plan()
    paths = set(paths)
    peel_stages(source, env, paths, [(checked_gradient_plan(), GRADIENT_PATCH),
                                     (checked_presentation_plan(), PRESENTATION_PATCH)])
    previous = peel_stages(source, env, paths & {path for path, digest in plan['inputs'].items() if digest}, [(plan, PATCH)])
    entries = bytearray()
    for path in sorted(paths & catalog_lines(LABELS).keys()):
        indexed = subprocess.run(['git', 'show', ':' + path], cwd=source, env=env, capture_output=True)
        if indexed.returncode == 0:
            data = previous_catalog(path, indexed.stdout)
            if data == indexed.stdout:
                continue
            blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=data, cwd=source, env=env).decode().strip()
            entries.extend(f'100644 {blob}\t{path}\0'.encode())
            previous[path] = data
    if entries:
        subprocess.run(['git', 'update-index', '-z', '--index-info'], input=entries, cwd=source, env=env, check=True)
    return previous


def previous_catalog(path, data):
    return data.removesuffix(catalog_lines(GRADIENT_LABELS)[path]).removesuffix(catalog_lines(LABELS)[path])


def previous_bytes(source, path, data):
    if path in catalog_lines(LABELS):
        return previous_catalog(path, data)
    plan = checked_plan()
    if not plan['inputs'].get(path):
        return data
    digests = {stage['outputs'].get(path) for stage in (plan, checked_presentation_plan(), checked_gradient_plan())}
    if hashlib.sha256(data).hexdigest() not in digests:
        return data
    with tempfile.TemporaryDirectory(prefix='before-chat-wallpaper-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=data, cwd=source, env=env).decode().strip()
        run(['git', 'update-index', '--add', '--cacheinfo', '100644', blob, path], cwd=source, env=env)
        return peel(source, env, [path])[path]


def validate(source, swiftc, work):
    plan = checked_plan()
    for path, digest in (plan['outputs'] | checked_presentation_plan()['outputs'] | checked_gradient_plan()['outputs']).items():
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
        if path.endswith('.swift'):
            run([swiftc, '-frontend', '-parse', source / path])

    labels = json.loads(LABELS.read_text()) | json.loads(GRADIENT_LABELS.read_text())
    languages = set(labels['NagramiX.ChatWallpaper.Title'])
    assert len(labels) == 15 and len(languages) == 71
    for language in languages:
        catalog = strings(source / f'{CATALOG}{language}.lproj/Localizable.strings')
        assert all(catalog[key] == values[language] for key, values in labels.items()), language

    controller = (source / PAGE).read_text()
    ui = (source / UI).read_text()
    view = (source / VIEW).read_text()
    background = (source / BACKGROUND).read_text()
    chat = (source / CHAT).read_text()
    chat_node = (source / CHAT_NODE).read_text()
    apply = block(controller, '@objc private func applyTapped(')
    assert 'NagramiXChatWallpaperSettings.apply(' in apply
    assert 'gradient: self.draft.gradient' in apply
    for name in ('gradientPaletteCell', 'gradientSpeedCell'):
        cell = block(controller, f'private func {name}(')
        assert 'self.draft.mode == .gradient' in cell and 'self.updateGradientPreview()' in cell
        assert 'NagramiXChatWallpaperSettings.apply(' not in cell
    assert 'self.preview.gradientColors(for: palette)' in controller
    assert 'self.preview.show(self.draft)' in block(controller, 'private func updateGradientPreview(')
    assert 'self.draft.gradient != self.applied.gradient' in block(controller, 'private var canApply:')
    assert 'Theme_Context_Apply, style: .plain' in controller
    assert 'applyItem.staysInRow = true' in controller and 'applyItem.isEnabled = self.canApply' in controller
    assert 'loadFileRepresentation(' in controller and 'self.importRequest == request, self.draft.mode == mode' in controller
    assert 'addMutableTrack(withMediaType: .video' in controller and 'addMutableTrack(withMediaType: .audio' not in controller
    assert 'self.preview.show(self.draft' in controller
    assert 'if wallpaper.enabled {\n        wallpaperEntries.append(.chatWallpaperMode' in ui
    assert 'updateAnimatedChatWallpaper: { NagramiXChatWallpaperSettings.setEnabled($0) }' in ui
    assert 'NagramiXChatWallpaperController(context: context)' in ui
    assert 'NotificationCenter.default.addObserver(forName: NagramiXChatWallpaperSettings.changedNotification' in ui
    assert 'self.chatDisplayNode.setNagramiXChatWallpaperVisible(true)' in block(chat, 'override public func viewWillAppear(')
    assert 'self.chatDisplayNode.setNagramiXChatWallpaperVisible(false)' in block(chat, 'override public func viewDidDisappear(')
    assert 'setNagramiXChatWallpaperVisible' not in block(chat, 'override public func viewWillDisappear(')
    assert 'self.preview.setVisible(true)' in block(controller, 'override func viewWillAppear(')
    assert 'self.ownsBackgroundNode' in block(chat_node, 'func setNagramiXChatWallpaperVisible(')
    assert 'self.layer.insertSublayer(wallpaperView.layer, below: self.dimLayer)' in background
    assert 'self.bindToChatSettings' not in controller and 'wallpaperView.bindToChatSettings()' in background
    assert 'isUserInteractionEnabled = false' in view and 'configuration().visibleSelection' in view
    assert 'motion.repeatCount = .infinity' in view and 'UIInterpolatingMotionEffect' not in view
    assert 'self.gradientMotionSize != self.bounds.size' in block(view, 'private func startGradientMotion(')
    assert 'self.startParallaxMotion()' in block(view, 'private func updateMotion(')
    assert 'SharedDisplayLinkDriver.shared.add(framesPerSecond: .max)' in block(view, 'private func startParallaxMotion(')
    assert 'self.parallax.update(tilt: tilt, elapsed: elapsed)' in block(view, 'private func updateParallax(')
    assert 'self.displayedMode == .parallax ? NagramiXWallpaperParallax.maximumOffset + 2.0 : 0.0' in block(view, 'override func layoutSubviews(')
    assert 'AVPlayerLooper' in view and 'player.isMuted = true' in view
    assert 'isLowPowerModeEnabled' in view and 'UIAccessibility.isReduceMotionEnabled' in view
    preview_button = block(controller, '@objc private func togglePreviewPlayback(')
    assert 'self.updatePreviewPlayback()' in preview_button and 'self.refresh()' not in preview_button
    assert 'self.preview.setVideoPaused(self.previewPaused)' in block(controller, 'private func updatePreviewPlayback(')
    stop_motion = block(view, 'private func stopMotion(')
    assert 'self.movieLayer.player = nil' in stop_motion and 'self.player?.removeAllItems()' in stop_motion
    assert 'self.motionManager?.stopDeviceMotionUpdates()' in stop_motion and 'self.parallaxLink?.invalidate()' in stop_motion
    start_video = block(view, 'private func startVideo(')
    assert 'self.player === player' in start_video and start_video.count('self.updateVideoPlayback()') == 2

    production = (source / SETTINGS).read_text()
    original_root = block(production, 'private static func root(')
    isolated_root = original_root.split('{', 1)[0] + '{ return wallpaperTestDirectory }'
    fixture = (Path(__file__).with_name('tests') / 'NagramiXChatWallpaper.swift').read_text()
    fixture = fixture.replace('/* SETTINGS */', production.replace(original_root, isolated_root))
    fixture = fixture.replace('/* PARALLAX */', block(view, 'private struct NagramiXWallpaperParallax'))
    fixture = fixture.replace('/* PRESENTATION */', '\n\n'.join(block(view, marker) for marker in (
        'public func setVisible(', 'public func show(', 'private func refreshDisplay(',
    )))
    fixture = fixture.replace('/* GRADIENT TIMING */', block(view, 'private func updateGradientSpeed('))
    fixture = fixture.replace('/* PLAYBACK */', '\n\n'.join(block(view, marker) for marker in (
        'public func setVideoPaused(', 'private func updateVideoPlayback(',
    )))
    for result in execute(swiftc, work, 'ChatWallpaper', fixture):
        print(result['mode'], result['output'], flush=True)
