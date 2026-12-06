#!/usr/bin/env python3
"""Exercise the #244 bot actions at the active Telegram 13.5 V2 entry point."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from validate_bot_delete_without_block import run_swift
from validate_quick_format import block

ROOT = Path(__file__).resolve().parents[1]
STAGE = 'bot-delete-without-block-v2'
PATH = 'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2ScreenActionFlows.swift'
LEGACY_PATH = 'submodules/ChatListUI/Sources/ChatListController.swift'
ADDITION = '''                        actions.append(AlertScreen.Action(title: strongSelf.presentationData.strings.Common_Delete, type: .destructive, action: {
                            self?.maybeAskForPeerChatRemoval(peer: peer, completion: { _ in
                            }, removed: {})
                        }))
'''


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_contract(source):
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / (STAGE + '.json')).read_text())
    patch = port / (STAGE + '.patch')
    assert plan['upstream_pin'] == '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert plan['reference_build'] == 244
    assert plan['reference_source'] == '325957002f33f94213a0117b0462b09fe50d081f'
    assert set(plan['inputs']) == set(plan['outputs']) == {PATH}
    assert sha(patch.read_bytes()) == plan['patch_sha256']
    data = (source / PATH).read_bytes()
    assert sha(data) == plan['outputs'][PATH], 'V2 bot action missing or changed'
    # Reverse only this new path in a private index; CI needs no intermediate tree.
    with tempfile.TemporaryDirectory(prefix='bot-delete-v2-source-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        def git(*args):
            return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
        git('read-tree', '--empty')
        blob = git('hash-object', '-w', '--no-filters', source / PATH).decode().strip()
        git('update-index', '--add', '--cacheinfo', '100644', blob, PATH)
        git('apply', '--cached', '--reverse', '--whitespace=nowarn', patch)
        before = git('show', ':' + PATH)
        assert sha(before) == plan['inputs'][PATH]
        assert before == git('show', plan['upstream_pin'] + ':' + PATH)
    text = data.decode()
    menu = block(text, '    public func deletePeerChat(peerId:')
    actions = block(menu, '                    if canStop {')
    assert actions.count(ADDITION) == 1
    old_actions = actions.replace(ADDITION, '')
    assert text.replace(actions, old_actions, 1).encode() == before, 'Unrelated native behavior changed'

    # This is the actual frozen #244 replacement, not a new hand-written model.
    legacy_plan = json.loads((ROOT / 'ios/bot_delete_without_block_patches.json').read_text())
    reference = ROOT / 'ios' / legacy_plan['replacements'][LEGACY_PATH]
    assert sha(reference.read_bytes()) == legacy_plan['templates'][str(reference.relative_to(ROOT / 'ios'))]
    reference_actions = block(block(reference.read_text(), '    func deletePeerChat(peerId:'), '                    if canStop {')
    assert actions == reference_actions
    assert sha(actions.encode()) == plan['reference_bot_actions_sha256']
    assert actions == block(block((source / LEGACY_PATH).read_text(), '    public func deletePeerChat(peerId:'), '                    if canStop {')

    # V2 routing, native removal/Undo and existing other-peer branches stay intact.
    screen = source / Path(PATH).parent
    route = block((screen / 'ChatListV2ScreenRowActions.swift').read_text(), '        host.deletePeerChat =')
    assert 'self?.deletePeerChat(peerId: peerId, joined: joined)' in route
    assert 'canStop = !user.flags.contains(.isSupport)' in menu
    assert 'else if case let .user(user) = chatPeer, user.botInfo != nil' in menu
    assert 'DialogList_DeleteBotClearHistory' in block(menu, '                    if canClear {')
    assert 'actions.append(AlertScreen.Action(title: strongSelf.presentationData.strings.Common_Cancel))' in menu
    removal = block(text, '    public func maybeAskForPeerChatRemoval(')
    schedule = block(text, '    func schedulePeerChatRemoval(')
    for marker, body in [('    public func maybeAskForPeerChatRemoval(', removal), ('    func schedulePeerChatRemoval(', schedule)]:
        assert body == block(before.decode(), marker)
    assert 'joined: Bool = false, deleteGloballyIfPossible: Bool = false' in removal
    assert 'if case let .user(user) = chatPeer, user.botInfo != nil {\n            canRemoveGlobally = false' in removal
    assert 'self.schedulePeerChatRemoval(peer: peer, type: .forLocalPeer' in removal
    assert 'if value == .commit {' in schedule and '} else if value == .undo {' in schedule
    assert 'removePeerChat(peerId: peerId, reportChatSpam: false, deleteGloballyIfPossible: deleteGloballyIfPossible)' in schedule
    assert 'requestUpdatePeerIsBlocked' not in removal + schedule
    core = source / 'submodules/TelegramCore/Sources/TelegramEngine'
    assert 'public func requestUpdatePeerIsBlocked(peerId: PeerId, isBlocked: Bool, sourceMessageId: MessageId? = nil)' in (core / 'Privacy/TelegramEnginePrivacy.swift').read_text()
    assert 'public func removePeerChat(peerId: PeerId, reportChatSpam: Bool, deleteGloballyIfPossible: Bool = false)' in (core / 'Peers/TelegramEnginePeers.swift').read_text()
    assert 'public func clearHistoryInteractively(peerId: PeerId, threadId: Int64?, type: InteractiveHistoryClearingType)' in (core / 'Messages/TelegramEngineMessages.swift').read_text()
    alert = (source / 'submodules/DeleteChatPeerActionSheetItem/Sources/DeleteChatPeerAlertScreen.swift').read_text()
    assert 'actions: [AlertScreen.Action]) -> AlertScreen' in alert and 'actions: actions' in alert
    for code, label in [('ru', 'Удалить'), ('en', 'Delete')]:
        assert f'"Common.Delete" = "{label}";' in (source / f'Telegram/Telegram-iOS/{code}.lproj/Localizable.strings').read_text()
    return plan, actions, old_actions


def validate(source, swiftc):
    plan, actions, old_actions = source_contract(source)
    with tempfile.TemporaryDirectory(prefix='bot-delete-v2-runtime-') as name:
        folder = Path(name)
        runs, negatives = run_swift(actions, old_actions, swiftc, folder)
        subprocess.run([swiftc, '-frontend', '-parse', str(source / PATH)], check=True)
    report = {
        'stage': STAGE, 'native_tree': plan['native_tree'],
        'production_runs': runs, 'semantic_negative_runs': negatives,
        'reference_244_bot_actions': 'byte-identical',
        'native_removal_undo_clear_cancel_other_peers': 'unchanged outside the four-line addition',
        'active_v2_route_and_public_engine_signatures': 'checked',
        'private_reverse_to_official_13_5': True, 'new_visible_keys': 0,
        'boundaries': 'Actual production action closures run with bounded AlertScreen/privacy/removal adapters. Native scheduling and Undo bodies are unchanged; full Apple SDK and physical iPhone remain pending.',
        'sdk': 'compile_pending', 'device': 'device_pending',
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    report = validate(args.source, args.swiftc)
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
