#!/usr/bin/env python3
"""Verify the chat settings switch, fill-only rendering and preference reloads."""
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
    plan = stage_plan('message-translucency')
    for path, digest in plan['outputs'].items():
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
    background_module = source / 'submodules/ChatMessageBackground'
    background = (background_module / 'Sources/ChatMessageBackground.swift').read_text()
    assert 'import NagramiXCore' in background.splitlines()
    assert '"//submodules/NagramiXCore:NagramiXCore"' in (background_module / 'BUILD').read_text()
    ui = (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    switch_row = ui.split('case let .translucentMessages(value):', 1)[1].split('\n        case ', 1)[0]
    assert 'ItemListSwitchItem(' in switch_row and 'updated: arguments.updateTranslucentMessages' in switch_row
    assert 'title: presentationData.strings.nagramiXLocalized("NagramiX.Settings.Chats.MessageTranslucency")' in switch_row
    assert '.translucentMessages(settings.translucentMessages)' in ui
    assert 'updateTranslucentMessages: { value in update { $0.translucentMessages = value } }' in ui
    catalog = source / 'submodules/NagramiXCore/Resources/ru.lproj/Localizable.strings'
    assert '"NagramiX.Settings.Chats.MessageTranslucency" = "Полупрозрачность сообщений";' in catalog.read_text()

    chat = source / 'submodules/TelegramUI/Components/Chat'
    bubble = (chat / 'ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift').read_text()
    update = bubble.index('strongSelf.backgroundNode.updateNagramiXFillOpacity(')
    assert 'hasBubbles: item.presentationData.chatBubbleCorners.bubbleMode' in bubble[update:bubble.index('strongSelf.backgroundNode.setType(', update)]
    assert '|| self.backgroundNode.nagramiXFillOpacity < 1.0' in bubble
    item_view = (chat / 'ChatMessageItemView/Sources/ChatMessageItemView.swift').read_text()
    wide_post = block(item_view, 'public func updateNagramiXWidePostContainer(')
    assert wide_post.index('background.updateNagramiXFillOpacity(') < wide_post.index('background.setType(')
    assert 'maskMode = background.nagramiXFillOpacity < 1.0' in wide_post
    controller = (source / 'submodules/TelegramUI/Sources/ChatControllerNode.swift').read_text()
    observer = block(controller, 'for name in [NagramiXTabSettings.wideChannelPostsChangedNotification,')
    assert 'NagramiXTabSettings.translucentMessagesChangedNotification' in observer
    assert 'queue: .main' in observer

    fixture = (Path(__file__).with_name('tests') / 'NagramiXMessageTranslucency.swift').read_text()
    model = preferences_fixture(source).split('func snapshot(', 1)[0].replace('UserDefaults.standard', 'translucencyDefaults')
    opacity_property = next(line.strip() for line in background.splitlines() if 'public private(set) var nagramiXFillOpacity:' in line)
    background_properties = '\n'.join((
        block(background, 'public weak var backdropNode: ChatMessageBubbleBackdrop?'),
        opacity_property,
        block(background, 'public func updateNagramiXFillOpacity('),
    ))
    backdrop_properties = '\n'.join((
        block(background, 'public private(set) var backgroundContent: WallpaperBubbleBackgroundNode?'),
        block(background, 'fileprivate var fillOpacity: CGFloat'),
    ))
    initial_opacity = next(line.strip() for line in background.splitlines() if 'imageView.alpha = self.nagramiXFillOpacity' in line)
    fixture = (fixture.replace('// SETTINGS_MODEL', model)
               .replace('// BACKGROUND_PROPERTIES', background_properties)
               .replace('// BACKDROP_PROPERTIES', backdrop_properties)
               .replace('// INITIAL_IMAGE_OPACITY', initial_opacity)
               .replace('// HISTORY_OBSERVER', observer))

    run([swiftc, '-frontend', '-parse', *(source / path for path in plan['outputs'] if path.endswith('.swift'))])
    with tempfile.TemporaryDirectory(prefix='nagramix-message-translucency-') as name:
        work = Path(name)
        path = work / 'MessageTranslucency.swift'
        path.write_text(fixture)
        env = dict(os.environ, XDG_CONFIG_HOME=str(work / 'prefs'))
        for mode, flags in [('debug', []), ('optimized', ['-O'])]:
            binary = work / mode
            run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                 '-module-cache-path', work / 'cache', *flags, path, '-o', binary])
            suite = 'NagramiXMessageTranslucency-' + uuid.uuid4().hex
            for scenario in ('fresh', 'read-on', 'read-off'):
                run([binary, scenario, suite], env=env, timeout=30)
            print(f'{mode}: fresh OFF, live dark/light fills, bubbleless mode, replaced fills and cold ON/OFF passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
