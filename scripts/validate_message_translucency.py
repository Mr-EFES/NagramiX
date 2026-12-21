#!/usr/bin/env python3
"""Verify both message effects, their shared mask, and live and cold transitions."""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile
import uuid

from album_editor import stage_plan
from full_244_parity_runtime import preferences_fixture
from validate_local_copy_delivery import run
from validate_quick_format import block


def validate(source, swiftc):
    prior = stage_plan('message-translucency')
    plan = stage_plan('glass-messages')
    materials = stage_plan('message-background-materials')
    follow_ups = (stage_plan('photo-metadata'), materials, stage_plan('message-glass-refinement'))
    assert plan['inputs'] == {path: prior['outputs'][path] for path in plan['outputs']}
    for path, digest in (prior['outputs'] | plan['outputs']).items():
        for follow_up in follow_ups:
            if path in follow_up['inputs']:
                assert follow_up['inputs'][path] == digest, path
                digest = follow_up['outputs'][path]
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
    background_module = source / 'submodules/ChatMessageBackground'
    background = (background_module / 'Sources/ChatMessageBackground.swift').read_text()
    assert 'import NagramiXCore' in background.splitlines()
    assert '"//submodules/NagramiXCore:NagramiXCore"' in (background_module / 'BUILD').read_text()
    ui = (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    for setting, title in [('translucentMessages', 'MessageTranslucency'), ('glassMessages', 'GlassMessages')]:
        updater = 'update' + setting[0].upper() + setting[1:]
        switch_row = ui.split(f'case let .{setting}(value):', 1)[1].split('\n        case ', 1)[0]
        assert 'ItemListSwitchItem(' in switch_row and f'updated: arguments.{updater}' in switch_row
        assert f'title: presentationData.strings.nagramiXLocalized("NagramiX.Settings.Chats.{title}")' in switch_row
        assert f'.{setting}(settings.{setting})' in ui
        assert f'{updater}: {{ value in update {{ $0.{setting} = value }} }}' in ui
    assert 'case .translucentMessages: return 1006\n            case .glassMessages: return 1007' in ui
    catalog = source / 'submodules/NagramiXCore/Resources/ru.lproj/Localizable.strings'
    assert '"NagramiX.Settings.Chats.MessageTranslucency" = "Полупрозрачные сообщения";' in catalog.read_text()
    assert '"NagramiX.Settings.Chats.GlassMessages" = "Стеклянные сообщения";' in catalog.read_text()

    chat = source / 'submodules/TelegramUI/Components/Chat'
    bubble = (chat / 'ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift').read_text()
    update = bubble.index('strongSelf.backgroundNode.updateNagramiXAppearance(')
    style_inputs = bubble[update:bubble.index('strongSelf.backgroundNode.setType(', update)]
    assert 'bubbleCorners: item.presentationData.chatBubbleCorners' in style_inputs
    assert 'allowsGlass: !usesCircularMask' in style_inputs
    assert 'strongSelf.backgroundWallpaperNode.setType(type: backgroundType' in bubble[update:]
    assert 'let usesCircularMask = item.message.media.contains { ($0 as? TelegramMediaFile)?.isInstantVideo == true }' in bubble
    assert '|| self.backgroundNode.nagramiXFillOpacity < 1.0' in bubble
    item_view = (chat / 'ChatMessageItemView/Sources/ChatMessageItemView.swift').read_text()
    wide_post = block(item_view, 'public func updateNagramiXWidePostContainer(')
    assert wide_post.index('background.updateNagramiXAppearance(') < wide_post.index('background.setType(')
    assert 'background.backdropNode = backdrop' in wide_post
    assert 'backdrop.setType(type: type' in wide_post
    assert 'maskMode = background.nagramiXFillOpacity < 1.0' in wide_post
    controller = (source / 'submodules/TelegramUI/Sources/ChatControllerNode.swift').read_text()
    observer = block(controller, 'for name in [NagramiXTabSettings.wideChannelPostsChangedNotification,')
    assert 'NagramiXTabSettings.translucentMessagesChangedNotification' in observer
    assert 'queue: .main' in observer

    fixture = (Path(__file__).with_name('tests') / 'NagramiXMessageTranslucency.swift').read_text()
    model = preferences_fixture(source).split('func snapshot(', 1)[0].replace('UserDefaults.standard', 'translucencyDefaults')
    render_background = block(background, 'public func setType(type: ChatMessageBackgroundType, highlighted:')
    assert 'hasWallpaper && !self.nagramiXUsesTranslucentFill && self.nagramiXGlassCorners == nil' in render_background
    assert render_background.count('if maskMode && !highlighted && (self.nagramiXUsesTranslucentFill ||') == 2
    properties = (
        'public private(set) var nagramiXFillOpacity:', 'private var nagramiXUsesTranslucentFill',
        'private var nagramiXGlassCorners:',
    )
    background_properties = '\n'.join((
        block(background, 'public weak var backdropNode: ChatMessageBubbleBackdrop?'),
        *(next(line.strip() for line in background.splitlines() if line.strip().startswith(marker)) for marker in properties),
        block(background, 'public func updateNagramiXAppearance('),
    ))
    backdrop_properties = '\n'.join((
        block(background, 'public private(set) var backgroundContent: WallpaperBubbleBackgroundNode?'),
        *(next(line.strip() for line in background.splitlines() if line.strip().startswith(marker)) for marker in (
            'fileprivate var usesTranslucentFill', 'fileprivate var glassCorners:', 'private var glassView:',
        )),
        block(background, 'fileprivate var fillOpacity: CGFloat'),
    ))
    backdrop = block(background, 'public final class ChatMessageBubbleBackdrop: ASDisplayNode')
    render_backdrop = block(backdrop, 'public func setType(')
    assert 'self.updateGlass(type: type, theme: theme)' in render_backdrop
    assert 'self.updateContent(type: type, backgroundNode: backgroundNode, typeUpdated: typeUpdated)' in render_backdrop
    assert backdrop.count('if let glassView = self.glassView {') == 4
    glass_view = '\n'.join(block(background, marker) for marker in (
        'public enum ChatMessageBackgroundMergeType:', 'public enum ChatMessageBackgroundType:',
        'private final class NagramiXGlassBubbleView:',
    ))
    assert 'UIViewPropertyAnimator' not in glass_view and 'didMoveToWindow' not in glass_view
    assert 'UIGlassEffect(style: .clear)' in glass_view and 'if #available(iOS 26.0, *)' in glass_view
    glass_view = glass_view.replace('if #available(iOS 26.0, *)', 'if supportsNativeGlass')
    initial_opacity = next(line.strip() for line in background.splitlines() if 'imageView.alpha = self.nagramiXFillOpacity' in line)
    fixture = (fixture.replace('// SETTINGS_MODEL', model)
               .replace('// BACKGROUND_PROPERTIES', background_properties)
               .replace('// BACKDROP_PROPERTIES', backdrop_properties)
               .replace('// INITIAL_IMAGE_OPACITY', initial_opacity)
               .replace('// GLASS_VIEW', glass_view)
               .replace('// UPDATE_GLASS', block(backdrop, 'private func updateGlass('))
               .replace('// UPDATE_CONTENT', block(backdrop, 'func updateContent('))
               .replace('// HISTORY_OBSERVER', observer))

    run([swiftc, '-frontend', '-parse', *(source / path for path in plan['outputs'])])
    with tempfile.TemporaryDirectory(prefix='nagramix-message-translucency-') as name:
        work = Path(name)
        path = work / 'MessageTranslucency.swift'
        path.write_text(fixture)
        env = dict(os.environ, XDG_CONFIG_HOME=str(work / 'prefs'))
        for mode, flags in [('debug', []), ('optimized', ['-O'])]:
            binary = work / mode
            run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                 '-module-cache-path', work / 'cache', *flags, path, '-o', binary])
            for renderer in ('native', 'legacy'):
                suite = 'NagramiXMessageTranslucency-' + uuid.uuid4().hex
                for scenario in ('fresh', 'read-glass', 'read-translucent', 'read-off'):
                    run([binary, scenario, suite, renderer], env=env, timeout=30)
                print(f'{mode}/{renderer}: chats, wide posts, material reuse, corner merges, theme updates and cold settings passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
