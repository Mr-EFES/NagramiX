#!/usr/bin/env python3
"""Check actual V2 avatar wiring, preference gates and preview transition."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from avatar_preview_v2 import ROOT, NODE, ITEM, HOST, ROW, source_contract, previous_sources
from message_drafts import previous_bytes as before_message_drafts
from validate_chat_hot_settings import validate as validate_hot_settings
from validate_quick_format import block
from validate_local_copy_delivery import execute
from validate_temporary_interaction_send import function_block

UI = 'submodules/TelegramUI/Sources/'
CALLBACK = 'nagramiXOpenChatWithoutReadReceipts'


def bodies(source):
    plan = source_contract(source)
    before = previous_sources(source)
    node, item, host, row = [(source / p).read_text() for p in (NODE, ITEM, HOST, ROW)]
    public = '    public var nagramiXOpenChatWithoutReadReceipts: ((ChatListItem) -> Void)?'
    historical_node = before_message_drafts(source, NODE, node.encode()).decode()
    assert public in node and historical_node.replace(public, public.replace('public ', ''), 1).encode() == before[NODE]
    editing = '    public let editing: Bool'
    previous_editing = '    let editing: Bool'
    assert editing in item.splitlines() and previous_editing in before[ITEM].decode().splitlines()
    bridge = block(host, '        nodeInteraction.nagramiXOpenChatWithoutReadReceipts =')
    route = block(row, '        host.nagramiXOpenChatWithoutReadReceipts =')
    editing_guard = '!item.editing'
    assert f'{editing_guard}, let peer = peerData.peer.peer' in route
    legacy = block((source / 'submodules/ChatListUI/Sources/ChatListController.swift').read_text(), '        self.chatListDisplayNode.mainContainerNode.nagramiXOpenChatWithoutReadReceipts =')
    normalized = route.replace('host.nagramiXOpenChatWithoutReadReceipts = { [weak self, weak host]', 'self.chatListDisplayNode.mainContainerNode.nagramiXOpenChatWithoutReadReceipts = { [weak self]')
    normalized = normalized.replace('guard let self, let host,', 'guard let self,').replace('next: { [weak self, weak host]', 'next: { [weak self]')
    normalized = normalized.replace('self.clearRowHighlight()', 'self.chatListDisplayNode.mainContainerNode.currentItemNode.clearHighlightAnimated(true)')
    normalized = normalized.replace('host.chatListFilter?.id', 'self.chatListDisplayNode.mainContainerNode.currentItemNode.chatListFilter?.id')
    assert normalized == legacy, 'V2 and legacy chat list preview routes differ beyond ownership/highlight adaptation'
    historical_row = before_message_drafts(source, ROW, row.encode()).decode()
    assert historical_row.replace(route + '\n\n', '', 1).replace('\nimport NagramiXCore', '', 1).encode() == before[ROW]
    historical_host = before_message_drafts(source, HOST, host.encode()).decode()
    host_previous = historical_host.replace('    var nagramiXOpenChatWithoutReadReceipts: ((ChatListItem) -> Void)?\n', '', 1).replace(bridge + '\n', '', 1)
    assert host_previous.encode() == before[HOST]
    previous_item = before[ITEM].decode()
    assert block(item, 'func avatarStoryTapGesture(') == block(previous_item, 'func avatarStoryTapGesture(')
    # The eligibility guard already reads the preference. Check that removing
    # the duplicate lookup and short-circuiting the hold flag are the only edits.
    activation = 'self.contextContainer.activated ='
    expected = block(previous_item, activation).replace(
        'NagramiXTabSettings.current.previewMessages && strongSelf.nagramiXHoldBeganOnAvatar',
        'strongSelf.nagramiXHoldBeganOnAvatar'
    ).replace('NagramiXTabSettings.current.chatActionsOnHold && !strongSelf.nagramiXHoldBeganOnAvatar',
              '!strongSelf.nagramiXHoldBeganOnAvatar && NagramiXTabSettings.chatActionsOnHoldEnabled')
    assert block(item, activation) == expected
    assert 'guard NagramiXTabSettings.previewMessagesEnabled, let item' in item
    assert 'self.nagramiXNativeAvatarInteractionEnabled = item.peerSelection == nil && (!item.useCommunityViewLayout && ((storyState != nil && !peerIsCommunity) || peerLinkedCommunityId != nil))' in item
    observer = block(item, 'self.nagramiXRevealSettingsObserver =').split('using: ', 1)[1]
    assert 'nagramiXUpdateAvatarInteraction()' in observer
    mask_update = '            if self.nagramiXUsesAvatarMask, let item = self.item {'
    if mask_update in observer:
        # The square-avatars fixture runs the complete observer with its layer adapters.
        observer = observer.replace(block(observer, mask_update) + '\n', '', 1)
    assert '"//submodules/NagramiXCore:NagramiXCore"' in (source / Path(ROW).parent.parent / 'BUILD').read_text()
    assert 'func clearRowHighlight()' in (source / Path(ROW).parent / 'ChatListV2Screen.swift').read_text()
    settings = (source / 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift').read_text()
    assert 'previewMessages: Bool = true' in settings and 'previewMessages: self.previewMessagesEnabled' in settings
    assert 'UserDefaults.standard.object(forKey: Key.previewMessages) as? Bool ?? true' in block(settings, 'static var previewMessagesEnabled:')
    assert 'defaults.set(value.previewMessages, forKey: Key.previewMessages)' in settings
    assert 'case .previewMessages: return 167' in (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    controller = (source / UI / 'ChatController.swift').read_text()
    commit = function_block(controller, '    func nagramiXCommitReadOnlyPreview(')
    stage_reply = block(controller, '    func nagramiXStagePreviewReply(')
    panel = (source / UI / 'ChatControllerNode.swift').read_text()
    assert panel.count('self.controller?.nagramiXReadHistoryDisabled == true ?') == 5
    load = (source / UI / 'Chat/ChatControllerLoadDisplayNode.swift').read_text()
    assert 'nagramiXCommitReadOnlyPreview(reply:' in load and 'nagramiXPendingPreviewReply' in load
    assert 'active.nagramiXKeepFullChatAfterPreview = true' in commit
    return plan, (public, editing, previous_editing, editing_guard), {
        'BRIDGE': bridge,
        'ROUTE': route,
        'ELIGIBILITY': block(item, 'var nagramiXCanOpenAvatarWithoutReadReceipts:'),
        'AVATAR_INTERACTION': block(item, 'func nagramiXUpdateAvatarInteraction('),
        'ACTIVATION': block(item, 'self.contextContainer.activated =').split('=', 1)[1].strip(),
        'OBSERVER': observer,
        'COMMIT': '@discardableResult\n' + commit,
        'STAGE_REPLY': stage_reply,
    }


def public_boundary(declarations, swiftc, work):
    """Check the exact callback and row access across the ChatListUI module boundary."""
    public, editing, previous_editing, editing_guard = declarations
    producer = work / 'ChatListUI.swift'
    module = f'''public final class ChatListItem {{
{editing}
    public init(editing: Bool) {{ self.editing = editing }}
}}
public final class ChatListNodeInteraction {{
{public}
    public init() {{}}
}}
'''
    producer.write_text(module)
    consumer = work / 'ChatListV2Screen.swift'
    consumer.write_text(f'''import ChatListUI
func connect(_ interaction: ChatListNodeInteraction) {{ interaction.{CALLBACK} = {{ _ in }} }}
func canPreview(_ item: ChatListItem) -> Bool {{ {editing_guard} }}
''')
    flags = [str(swiftc), '-swift-version', '5', '-warnings-as-errors', '-module-cache-path', str(work / 'cache')]
    emit = [*flags, '-emit-module', '-module-name', 'ChatListUI', str(producer), '-emit-module-path', str(work / 'ChatListUI.swiftmodule')]
    check = [*flags, '-typecheck', '-module-name', 'ChatListV2Screen', '-I', str(work), str(consumer)]
    subprocess.run(emit, check=True)
    subprocess.run(check, check=True)
    for exposed, internal, member in ((public, public.replace('public ', '', 1), CALLBACK), (editing, previous_editing, 'editing')):
        producer.write_text(module.replace(exposed, internal, 1))
        subprocess.run(emit, check=True)
        result = subprocess.run(check, capture_output=True, text=True)
        assert result.returncode != 0 and f"'{member}' is inaccessible due to 'internal' protection level" in result.stderr, result.stderr


def validate(source, swiftc):
    plan, declarations, parts = bodies(source)
    template = (ROOT / 'scripts/tests/NagramiXAvatarPreviewV2.swift').read_text()
    for marker, body in parts.items():
        assert template.count('// ' + marker) == 1, marker
        template = template.replace('// ' + marker, body)
    with tempfile.TemporaryDirectory(prefix='avatar-preview-v2-') as name:
        work = Path(name)
        runs = execute(swiftc, work, 'AvatarPreviewV2', template)
        runs.extend(validate_hot_settings(source, swiftc, work))
        public_boundary(declarations, swiftc, work)
        mutations = {
            'MissingBridge': template.replace(parts['BRIDGE'], 'nodeInteraction.nagramiXOpenChatWithoutReadReceipts = nil'),
            'SnapshotBeforeBinding': template.replace(parts['BRIDGE'], 'nodeInteraction.nagramiXOpenChatWithoutReadReceipts = self.nagramiXOpenChatWithoutReadReceipts'),
            'IgnorePreference': template.replace('NagramiXTabSettings.previewMessagesEnabled, ', ''),
            'ReadReceiptsEnabled': template.replace('ChatControllerParams(nagramiXReadHistoryDisabled: true)', 'ChatControllerParams(nagramiXReadHistoryDisabled: false)'),
            'ReplyStacks': template.replace('navigationController.viewControllers.filter { $0 !== self }', 'navigationController.viewControllers'),
        }
        negatives = []
        for label, code in mutations.items():
            assert code != template, label
            path = work / (label + '.swift'); path.write_text(code)
            for optimized in (False, True):
                binary = work / (label + ('-O' if optimized else '-debug'))
                command = [str(swiftc), '-swift-version', '5', '-parse-as-library', '-warnings-as-errors', '-module-cache-path', str(work / 'cache')]
                subprocess.run([*command, *(['-O'] if optimized else []), str(path), '-o', str(binary)], check=True)
                result = subprocess.run([str(binary)], capture_output=True, text=True)
                assert result.returncode == 91 and 'FAIL avatar V2:' in result.stderr, (label, result.stdout, result.stderr)
                negatives.append({'name': label, 'mode': 'optimized' if optimized else 'debug', 'rejected': result.stderr.strip()})
        for path in plan['outputs']:
            subprocess.run([str(swiftc), '-frontend', '-parse', str(source / path)], check=True)
    report = {'stage': 'avatar-message-preview-v2', 'native_tree': plan['native_tree'], 'runs': runs, 'semantic_negatives': negatives,
              'public_callback_cross_module': 'passed; internal-only declaration rejected',
              'row_editing_cross_module': 'passed; original internal declaration reproduced the #273 error',
              'current_chat_list_routes_match': True,
              'input_panel_guards': 5, 'swift_parse_files': 4, 'settings_default': 'fresh ON; existing persisted OFF retained',
              'sdk': 'compile_pending', 'device': 'device_pending',
              'boundaries': 'Actual activation, eligibility, V2 bridge/route, preference observer, preview exit and reply staging. UIKit/navigation, peer/Signal/engine and UI state adapters are bounded; full SDK and iPhone remain pending.'}
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    report = validate(args.source, args.swiftc)
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
