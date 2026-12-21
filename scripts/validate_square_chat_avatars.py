#!/usr/bin/env python3
"""Verify the settings row, live mask updates, and cold preference reloads."""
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
    plan = stage_plan('square-chat-avatars')
    follow_ups = [stage_plan(name) for name in (
        'message-translucency', 'glass-messages', 'photo-metadata', 'message-background-materials', 'settings-import-preview',
    )]
    for path, digest in plan['outputs'].items():
        for follow_up in follow_ups:
            if path in follow_up['inputs']:
                assert follow_up['inputs'][path] == digest, path
                digest = follow_up['outputs'][path]
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
    row_path = source / 'submodules/ChatListUI/Sources/Node/ChatListItem.swift'
    row = row_path.read_text()
    ui_path = source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift'
    ui = ui_path.read_text()
    assert 'case .squareAvatars: return 173' in ui
    assert 'case .squareAvatars: return 1005' in ui
    assert ui.count('.unreadChatsFirst, .squareAvatars, .translucentMessages, .glassMessages, .compactChatList') == 2
    assert '.squareAvatars(settings.squareAvatars)' in ui
    assert 'updateSquareAvatars: { value in update { $0.squareAvatars = value } }' in ui
    switch_row = ui.split('case let .squareAvatars(value):', 1)[1].split('case let .translucentMessages(value):', 1)[0]
    assert 'ItemListSwitchItem(' in switch_row and 'updated: arguments.updateSquareAvatars' in switch_row
    page = source / 'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2PageView.swift'
    assert 'as? ChatListItemNode' in page.read_text()

    setup = block(row, 'func setupItem(item:')
    assert 'self.nagramiXSetAvatarMaskEnabled(!isForumAvatar && overrideImage == nil && !displayAsMessage' in setup
    assert 'item.peerSelection == nil && !item.useCommunityViewLayout' in setup
    assert 'avatarClipStyle = .none' in setup
    assert 'avatarClipStyle = .bubble' in setup and 'avatarClipStyle = .roundedRect' in setup
    assert 'self.nagramiXUsesAvatarMask ? 0.0 : size.width / 2.0' in block(row, 'private func updateVideoVisibility()')
    assert 'strongSelf.nagramiXUpdateAvatarMask(square: NagramiXTabSettings.squareAvatarsEnabled, transition: .immediate)' in row
    observer = block(row, 'self.nagramiXRevealSettingsObserver = NotificationCenter.default.addObserver(') + ')'
    assert 'queue: .main' in observer and 'setPeer' not in observer
    assert observer.index('self.nagramiXUpdateAvatarMask') < observer.index('guard actionsOnHold')
    assert 'NotificationCenter.default.removeObserver(observer)' in row
    methods = '\n\n'.join(block(row, 'private func ' + name + '(') for name in (
        'nagramiXSetAvatarMaskEnabled', 'nagramiXUpdateAvatarMask', 'nagramiXUpdateAvatarStories',
    ))
    model = preferences_fixture(source).split('func snapshot(', 1)[0].replace('UserDefaults.standard', 'squareAvatarDefaults')
    fixture = (Path(__file__).with_name('tests') / 'NagramiXSquareChatAvatars.swift').read_text()
    fixture = fixture.replace('// SETTINGS_MODEL', model).replace('// SETTINGS_OBSERVER', observer)
    fixture = fixture.replace('// AVATAR_METHODS', methods)

    run([swiftc, '-frontend', '-parse', row_path, ui_path])
    with tempfile.TemporaryDirectory(prefix='nagramix-square-avatars-') as name:
        work = Path(name)
        path = work / 'SquareChatAvatars.swift'
        path.write_text(fixture)
        env = dict(os.environ, XDG_CONFIG_HOME=str(work / 'prefs'))
        for mode, flags in [('debug', []), ('optimized', ['-O'])]:
            binary = work / mode
            run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                 '-module-cache-path', work / 'cache', *flags, path, '-o', binary])
            suite = 'NagramiXSquareAvatars-' + uuid.uuid4().hex
            for scenario in ('fresh', 'read-on', 'read-off'):
                run([binary, scenario, suite], env=env, timeout=30)
            print(f'{mode}: fresh OFF, live ON/OFF, reduced motion, compact/reused rows and cold ON/OFF passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
