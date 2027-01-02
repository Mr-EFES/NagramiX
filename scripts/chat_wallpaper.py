"""Verify the chat wallpaper stage and recover sources used by older checks."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from message_drafts import LABELS as DRAFT_LABELS, previous_bytes as before_message_drafts, peel as peel_message_drafts
from retained_audio_on_device import PORT, peel_stages
from settings_transfer import LABELS as TRANSFER_LABELS
from storage_management import LABELS as STORAGE_LABELS
from validate_local_copy_delivery import execute, run
from validate_localization_standard import strings
from validate_quick_format import block

PATCH = PORT / 'chat-wallpaper.patch'
PRESENTATION_PATCH = PORT / 'chat-wallpaper-presentation.patch'
GRADIENT_PATCH = PORT / 'chat-wallpaper-gradient.patch'
VIDEO_PATCH = PORT / 'chat-video-wallpaper.patch'
VIDEO_SDK_PATCH = PORT / 'chat-video-wallpaper-sdk-api.patch'
LABELS = PORT / 'chat-wallpaper-localization.json'
GRADIENT_LABELS = PORT / 'chat-wallpaper-gradient-localization.json'
VIDEO_LABELS = PORT / 'chat-video-wallpaper-localization.json'
CATALOG = 'submodules/NagramiXCore/Resources/'
SETTINGS = 'submodules/NagramiXCore/Sources/NagramiXChatWallpaperSettings.swift'
PAGE = 'submodules/SettingsUI/Sources/NagramiXChatWallpaperController.swift'
UI = 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift'
CHAT = 'submodules/TelegramUI/Sources/ChatController.swift'
CHAT_NODE = 'submodules/TelegramUI/Sources/ChatControllerNode.swift'
WALLPAPER = 'submodules/WallpaperBackgroundNode/'
VIEW = WALLPAPER + 'Sources/NagramiXChatWallpaperView.swift'
BACKGROUND = WALLPAPER + 'Sources/WallpaperBackgroundNode.swift'
GRID = 'submodules/TelegramUI/Components/Settings/WallpaperGridScreen/Sources/'
GALLERY = 'submodules/TelegramUI/Components/Settings/WallpaperGalleryScreen/Sources/WallpaperGalleryController.swift'
PICKER = 'submodules/MediaPickerUI/Sources/MediaPickerScreen.swift'
VIDEO_PAGE = GRID + 'NagramiXVideoWallpaperController.swift'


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


@lru_cache(maxsize=1)
def checked_video_plan():
    plan = json.loads(VIDEO_PATCH.with_suffix('.json').read_text())
    before = checked_gradient_plan()
    assert plan['upstream_pin'] == before['upstream_pin'] and plan['base_tree'] == before['native_tree']
    assert plan['inputs'].keys() == plan['outputs'].keys()
    assert {path for path, digest in plan['inputs'].items() if digest is None} == {VIDEO_PAGE}
    assert {path for path, digest in plan['outputs'].items() if digest is None} == {PAGE}
    assert hashlib.sha256(VIDEO_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    assert hashlib.sha256(VIDEO_LABELS.read_bytes()).hexdigest() == plan['localization_sha256']
    return plan


@lru_cache(maxsize=6)
def catalog_lines(labels_path, *, apply_alert_edits=False):
    labels = json.loads(labels_path.read_text())
    if apply_alert_edits:
        for key, translations in json.loads((PORT / 'native-alert-layout-localization.json').read_text()).items():
            labels[key].update(translations)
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
    video_plan = checked_video_plan()
    previous = peel_message_drafts(source, env, paths)
    previous.update(peel_stages(source, env, paths & {path for path, digest in video_plan['inputs'].items() if digest},
                               [(video_plan, VIDEO_PATCH)]))
    previous.update(peel_stages(source, env, paths, [(checked_gradient_plan(), GRADIENT_PATCH),
                                                    (checked_presentation_plan(), PRESENTATION_PATCH)]))
    previous.update(peel_stages(source, env, paths & {path for path, digest in plan['inputs'].items() if digest}, [(plan, PATCH)]))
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
    for labels in (PORT / 'recording-controls-localization.json',
                   PORT / 'long-screenshot-tabs-localization.json', PORT / 'long-screenshot-precision-localization.json',
                   PORT / 'browser-bookmarks-localization.json', PORT / 'browser-compact-localization.json',
                   PORT / 'recording-editor-localization.json', PORT / 'browser-protection-localization.json', PORT / 'browser-tab-localization.json', PORT / 'attachment-recording-localization.json',
                   PORT / 'browser-start-localization.json', PORT / 'browser-localization.json',
                   PORT / 'recording-recovery-localization.json', PORT / 'screen-recording-localization.json', PORT / 'settings-transfer-home-localization.json',
                   PORT / 'long-screenshot-capture-localization.json', PORT / 'long-screenshot-localization.json', PORT / 'settings-import-undo-localization.json', PORT / 'settings-transfer-review-localization.json', PORT / 'appearance-reset-localization.json',
                   PORT / 'settings-import-preview-localization.json',
                   PORT / 'settings-transfer-typography-localization.json',
                   PORT / 'photo-metadata-localization.json', PORT / 'glass-messages-localization.json',
                   PORT / 'message-translucency-localization.json',
                   PORT / 'square-chat-avatars-localization.json',
                   PORT / 'hidden-chat-search-submit-localization.json',
                   PORT / 'hidden-chat-form-localization.json', PORT / 'hidden-chats-localization.json',
                   PORT / 'settings-transfer-layout-localization.json',
                   PORT / 'published-album-batch-localization.json',
                   PORT / 'published-album-preview-localization.json',
                   PORT / 'album-inline-preview-localization.json',
                   PORT / 'settings-transfer-presentation-localization.json',
                   PORT / 'album-editor-localization.json', TRANSFER_LABELS,
                   PORT / 'app-icon-materials-localization.json', STORAGE_LABELS,
                   DRAFT_LABELS, VIDEO_LABELS, GRADIENT_LABELS, LABELS):
        if labels.name == 'appearance-reset-localization.json':
            data = data.removesuffix(catalog_lines(labels, apply_alert_edits=True)[path])
        data = data.removesuffix(catalog_lines(labels)[path])
    return data


def previous_bytes(source, path, data):
    if path in catalog_lines(LABELS):
        return previous_catalog(path, data)
    data = before_message_drafts(source, path, data)
    plan = checked_plan()
    video_plan = checked_video_plan()
    if not plan['inputs'].get(path) and not video_plan['inputs'].get(path):
        return data
    digests = {stage['outputs'].get(path) for stage in (plan, checked_presentation_plan(), checked_gradient_plan(), video_plan)}
    if hashlib.sha256(data).hexdigest() not in digests:
        return data
    with tempfile.TemporaryDirectory(prefix='before-chat-wallpaper-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=data, cwd=source, env=env).decode().strip()
        run(['git', 'update-index', '--add', '--cacheinfo', '100644', blob, path], cwd=source, env=env)
        return peel(source, env, [path]).get(path, data)


def validate_video_controller_api(source, swiftc, work, controller):
    imports = set(controller.splitlines())
    assert 'import PresentationDataUtils' in imports
    grid_build = (source / Path(GRID).parent / 'BUILD').read_text()
    assert '"//submodules/PresentationDataUtils"' in grid_build
    view_controller = (source / 'submodules/Display/Source/ViewController.swift').read_text()
    toolbar = next(line for line in view_controller.splitlines() if 'public private(set) var toolbar:' in line)
    alerts = (source / 'submodules/PresentationDataUtils/Sources/AlertTheme.swift').read_text()
    alert_api = block(alerts, 'public func textAlertController(\n    context: AccountContext,').split('{', 1)[0]
    api = work / 'VideoWallpaperSDK.swift'
    api.write_text('''import Foundation
public struct Toolbar {}
public enum Window { case root }
public enum PresentationLocation { case window(Window) }
open class ViewController: NSObject {
TOOLBAR
    public func present(_ controller: ViewController, in location: PresentationLocation) {}
}
public struct AccountContext { public init() {} }
public struct PresentationTheme {}
public struct WallpaperStrings {
    public let Story_Editor_MediaUnavailable = ""
    public let Common_OK = ""
}
public struct PresentationData {
    public let strings = WallpaperStrings()
    public init() {}
}
public struct Signal<Value, Failure> {}
public enum NoError {}
public enum TextAlertContentActionLayout { case horizontal }
public struct TextAlertAction {
    public enum Style { case defaultAction }
    public init(type: Style, title: String, action: () -> Void) {}
}
'''.replace('TOOLBAR', toolbar) + alert_api + '{ ViewController() }\n')
    playback = next(line.strip() for line in controller.splitlines() if 'self.playback.addTarget(' in line)
    toolbar_declaration = next(line.strip() for line in controller.splitlines() if ': WallpaperGalleryToolbarNode' in line)
    args = [swiftc, '-swift-version', '5', '-warnings-as-errors', '-module-cache-path', work / 'cache']
    if sys.platform == 'darwin':
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path']).stdout.strip()
        args += ['-sdk', sdk, '-target', 'arm64-apple-ios15.0']
        controls = '''import UIKit
typealias LoadingControl = UIActivityIndicatorView
'''
        toggle = '@objc private func togglePlayback() {}'
    else:
        controls = '''struct UIButton {
    enum ButtonType { case system }
    enum Event { case touchUpInside }
    init(type: ButtonType) {}
    func addTarget(_ target: AnyObject?, action: String, for event: Event) {}
}
struct LoadingControl {
    enum Style { case large }
    init(style: Style) {}
    func stopAnimating() {}
}
'''
        playback = playback.replace('#selector(self.togglePlayback)', '"togglePlayback"')
        toggle = ''
    probe = work / 'VideoWallpaperCalls.swift'
    probe.write_text('import VideoWallpaperSDK\n' + controls + '''
struct WallpaperGalleryToolbarNode {}
@MainActor
final class VideoWallpaperCalls: ViewController {
    private let context = AccountContext()
    private let presentation = PresentationData()
    private let playback = UIButton(type: .system)
    private let loading = LoadingControl(style: .large)
    TOOLBAR = WallpaperGalleryToolbarNode()
    func wirePlayback() { PLAYBACK }
    TOGGLE
ERROR
}
'''.replace('TOOLBAR', toolbar_declaration).replace('PLAYBACK', playback).replace('TOGGLE', toggle)
                    .replace('ERROR', block(controller, 'private func showError()')))
    run([*args, '-parse-as-library', '-emit-module', '-module-name', 'VideoWallpaperSDK',
         api, '-emit-module-path', work / 'VideoWallpaperSDK.swiftmodule'])
    run([*args, '-typecheck', '-I', work, probe])


def validate(source, swiftc, work):
    video_plan = checked_video_plan()
    sdk_plan = json.loads(VIDEO_SDK_PATCH.with_suffix('.json').read_text())
    assert sdk_plan['inputs'] == {VIDEO_PAGE: video_plan['outputs'][VIDEO_PAGE]}
    assert set(sdk_plan['outputs']) == {VIDEO_PAGE}
    assert hashlib.sha256(VIDEO_SDK_PATCH.read_bytes()).hexdigest() == sdk_plan['patch_sha256']
    outputs = checked_plan()['outputs'] | checked_presentation_plan()['outputs'] | checked_gradient_plan()['outputs'] | video_plan['outputs'] | sdk_plan['outputs']
    for path, digest in outputs.items():
        if digest is None:
            assert not (source / path).exists(), path
            continue
        assert hashlib.sha256(before_message_drafts(source, path, (source / path).read_bytes())).hexdigest() == digest, path
        if path.endswith('.swift'):
            run([swiftc, '-frontend', '-parse', source / path])

    labels = {}
    for file in (LABELS, GRADIENT_LABELS, VIDEO_LABELS):
        labels.update(json.loads(file.read_text()))
    languages = set(labels['NagramiX.ChatWallpaper.Title'])
    assert len(labels) == 16 and len(languages) == 71
    for language in languages:
        catalog = strings(source / f'{CATALOG}{language}.lproj/Localizable.strings')
        assert all(catalog[key] == values[language] for key, values in labels.items()), language

    ui = (source / UI).read_text()
    grid = (source / (GRID + 'ThemeGridController.swift')).read_text()
    custom_picker = (source / (GRID + 'CustomWallpaperMediaPicker.swift')).read_text()
    picker = (source / PICKER).read_text()
    controller = (source / VIDEO_PAGE).read_text()
    view = (source / VIEW).read_text()
    background = (source / BACKGROUND).read_text()
    chat = (source / CHAT).read_text()
    chat_node = (source / CHAT_NODE).read_text()
    assert 'NagramiX.ChatWallpaper.Title' in ui and '.animatedChatWallpaper(wallpaper.enabled)' in ui
    assert 'chatWallpaperMode' not in ui and 'NagramiXChatWallpaperSettings.setEnabled($0)' in ui
    assert 'if case .generic = strongSelf.mode {' in grid and 'videoApplied: videoApplied' in grid
    assert '.assets(nil, .wallpaper)' in custom_picker and 'allowsWallpaperVideos: allowsVideo' in custom_picker
    assert 'videoApplied != nil && NagramiXChatWallpaperSettings.configuration().enabled' in custom_picker
    assert '(mode == .wallpaper && !controller.allowsWallpaperVideos)' in picker
    assert 'NagramiXVideoWallpaperController(context: context, asset: asset, applied: videoApplied)' in custom_picker
    assert 'WallpaperGalleryController(context: context, source: .asset(asset), mode: mode)' in custom_picker
    for path in (GALLERY, GRID + 'WallpaperUtils.swift', GRID + 'ThemeGridController.swift'):
        assert 'NagramiXChatWallpaperSettings.clearVideo(ifCurrent: videoId)' in (source / path).read_text()
    assert 'chatWallpaper == nil && (chatTheme?.isEmpty ?? true)' in chat
    assert 'self.nagramiXWallpaperScreenVisible = true' in block(chat, 'override public func viewWillAppear(')
    assert 'self.nagramiXWallpaperScreenVisible = false' in block(chat, 'override public func viewDidDisappear(')
    assert 'self.ownsBackgroundNode' in block(chat_node, 'func setNagramiXChatWallpaperVisible(')
    assert 'self.layer.insertSublayer(wallpaperView.layer, above: self.dimLayer)' in background
    assert 'NagramiXChatWallpaperSettings.configuration().visibleVideo' in view
    assert 'self.blurView.isHidden = video?.blurred != true' in view and 'video?.dimming' in view
    assert 'AVPlayerLooper' in view and 'player.isMuted = true' in view
    assert 'isLowPowerModeEnabled' in view and 'UIAccessibility.isReduceMotionEnabled' in view
    assert 'requestAVAsset(forVideo:' in controller and 'addMutableTrack(withMediaType: .video' in controller
    assert 'addMutableTrack(withMediaType: .audio' not in controller
    assert 'NagramiXChatWallpaperSettings.apply(video: self.video, staging: staging)' in block(controller, 'private func applyPressed(')
    assert 'self.preview.setVideoPaused(self.paused)' in block(controller, 'private func togglePlayback(')
    assert 'doneButtonType: .set' in controller and 'self.wallpaperToolbar.updateLayout(' in controller
    validate_video_controller_api(source, swiftc, work, controller)
    assert 'self.movieLayer.player = nil' in block(view, 'private func stopVideo(')
    assert 'self.player === player' in block(view, 'private func startVideo(')

    production = (source / SETTINGS).read_text()
    original_root = block(production, 'private static func root(')
    isolated_root = original_root.split('{', 1)[0] + '{ return wallpaperTestDirectory }'
    fixture = (Path(__file__).with_name('tests') / 'NagramiXChatWallpaper.swift').read_text()
    fixture = fixture.replace('/* SETTINGS */', production.replace(original_root, isolated_root))
    fixture = fixture.replace('/* PLAYBACK */', '\n\n'.join(block(view, marker) for marker in (
        'public func setVideoPaused(', 'private func updateVideoPlayback(',
    )))
    for result in execute(swiftc, work, 'ChatWallpaper', fixture):
        print(result['mode'], result['output'], flush=True)
