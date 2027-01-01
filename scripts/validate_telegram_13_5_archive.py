#!/usr/bin/env python3
"""Exercise ordinary archive ingestion and the 1.0.7 media index upgrade."""
import argparse
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute
from validate_quick_format import block


def validate(source, swiftc):
    utils = source / 'submodules/TelegramCore/Sources/Utils'
    archive = (utils / 'NagramiXMessageArchive.swift').read_text()
    if 'public func temporaryInteractionMessage(' in archive:
        from validate_telegram_13_5_messages import validate_archive
        validate_archive(source, swiftc)
        from validate_archive_performance import validate as validate_archive_performance
        validate_archive_performance(source, swiftc)
        return
    store = (utils / 'NagramiXArchivedMediaStore.swift').read_text()
    processing = (utils.parent / 'TelegramEngine/Messages/NagramiXLocalMessageData.swift').read_text()
    test = (Path(__file__).with_name('tests') / 'NagramiXArchiveUpgrade.swift').read_text()
    markers = {
        '// IDENTIFIER': 'private static func isRegularArchiveIdentifier(',
        '// CONTENT': 'private static func allowsOrdinaryContent(',
        '// MESSAGE': 'private static func accepts(',
        '// PROVENANCE': 'var hasOrdinaryProvenance:',
    }
    for marker, start in markers.items():
        test = test.replace(marker, block(archive, start))
    test = test.replace('// MEDIA_INDEX', block(store, 'func load(owned:'))
    test = test.replace('// PROCESSING', block(processing, 'public func nagramiXCanProcessOrdinaryMessage(')
                        .replace('public func ', 'static func ', 1))
    load = block(archive, 'private func loadPersistedState()')
    validate_record = block(archive, 'private static func makeRecord(message: StoreMessage')
    assert load.index('loaded.records = loaded.records.filter') < load.index('self.state.swap(loaded)')
    assert 'record.hasOrdinaryProvenance' in load and '!peer.isCopyProtectionEnabled' in load
    assert validate_record.index('Self.accepts(message') < validate_record.index('self.encodedRootObject(item)')
    assert 'self.mediaStore.load(owned:' in block(archive, 'private func restoreMediaOwnership()')
    for retired in ('captureTemporaryBeforeViewing(', 'replayCopyForInteraction(', 'shouldSuppressTemporaryContentReceipt(', 'temporaryInteractionMessage('):
        assert retired not in archive
    ui = source / 'submodules/TelegramUI/Sources'
    admin = (ui / 'ChatControllerAdminBanUsers.swift').read_text()
    controller = (ui / 'ChatController.swift').read_text()
    display = (ui / 'Chat/ChatControllerLoadDisplayNode.swift').read_text()
    for name in ('ChatMessageReplyInfoNode', 'ReplyAccessoryPanelNode'):
        reply = (ui.parent / 'Components/Chat' / name / 'Sources' / (name + '.swift')).read_text()
        assert 'nagramiXMessageArchive.interactionMessage(' in reply and 'temporaryInteractionMessage(' not in reply
    panel = (source / 'submodules/ChatPresentationInterfaceState/Sources/ChatPanelInterfaceInteraction.swift').read_text()
    assert 'self.canCopyMessagesWithoutSource = canCopyMessagesWithoutSource' in panel
    assert 'nagramiXCanCopyMessagesAsNew(messages, accountPeerId: self.context.account.peerId)' in block(display, 'canCopyMessagesWithoutSource: { [weak self]')
    assert 'nagramiXPostSelectionIds(ids)' in block(controller, 'toggleMessagesSelection: { [weak self]')
    assert 'nagramiXPostSelectionIds(messageIds)' in block(display, 'beginMessageSelection: { [weak self]')
    assert 'nagramiXDeletionActions(' in block(display, 'deleteSelectedMessages: { [weak self]')
    assert 'nagramiXDeletionActions(' in block(display, 'deleteMessages: { [weak self] messages')
    scope = block(admin, 'private var nagramiXArchivePostScope:')
    assert 'peerId.namespace != Namespaces.Peer.SecretChat' in scope and 'showDeletedMessages' in scope
    confirm = block(admin, 'private func nagramiXDeleteArchivedPostsWithUndo(')
    assert 'nagramiXLocalCopiesDeletionWarning(plan.permanentLocalIds.count)' in confirm
    commit = block(admin, 'private func nagramiXCommitDeletionWithUndo(')
    assert 'then(native)' in commit and 'then(archive.finishLocalDeletion())' in commit
    assert 'if value == .undo { resolved = true; releasePresentation(); return true }' in commit
    with tempfile.TemporaryDirectory(prefix='nagramix-archive-upgrade-') as name:
        for result in execute(swiftc, Path(name), 'ArchiveUpgrade', test):
            print(result['mode'], result['output'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
