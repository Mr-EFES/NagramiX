"""Exercise the committed chat and topic archive index with counted lookups."""
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute
from validate_quick_format import block


def validate(source, swiftc):
    core = (source / 'submodules/TelegramCore/Sources/Utils/NagramiXMessageArchive.swift').read_text()
    chat = (source / 'submodules/TelegramUI/Sources/ChatHistoryListNode.swift').read_text()
    assert '.historyUpdates(peerId: chatLocation.peerId, threadId: chatLocation.threadId)' in chat
    assert 'distinctUntilChanged' in block(core, 'public func historyUpdates(')
    assert 'self.state.with { $0.revision(forKey:' in block(core, 'private func renderDeletedRecord(')
    query = block(core, 'public func deletedMessages(')
    assert 'state.history(' in query and 'records.values' not in query and '.sorted' not in query
    assert 'updated.records[key] =' not in core.replace('updated.records[key] ==', '')
    assert 'updated.records.remove' not in core
    for marker, prepare, swap in (
        ('private func loadPersistedState()', 'loaded.rebuildHistory(', 'self.state.swap(loaded)'),
        ('private func didPersist(', 'updated.commitHistory(', 'self.state.swap(updated)'),
    ):
        method = block(core, marker)
        assert method.index(prepare) < method.index(swap)
    tests = Path(__file__).with_name('tests')
    boundary = (tests / 'NagramiXArchivePostsBoundary.swift').read_text()
    models = [boundary[:boundary.index('protocol MessageAttribute')],
              block(boundary, 'struct MessageIndex:'),
              block(boundary, 'class Peer {'),
              block(boundary, 'struct MessageForwardInfo {'),
              block(boundary, 'struct StoreMessageForwardInfo {'),
              block(core, 'private struct NagramiXMessageArchiveSettings'),
              block(core, 'public struct NagramiXMessageRevision:').replace('public ', ''),
              core[core.index('private struct NagramiXArchivedForwardInfo:'):
                   core.index('private final class NagramiXWeakMessageArchive')],
              'private enum NagramiXMessageArchive {',
              block(core, 'fileprivate static func key('), '}',
              (tests / 'NagramiXArchivePerformance.swift').read_text()]
    code = '\n'.join(models)
    loop = 'for row in rows[lower ..< upper].reversed() {'
    assert code.count(loop) == 1
    code = code.replace(loop, loop + '\n            ArchiveProbe.visited += 1')
    with tempfile.TemporaryDirectory(prefix='archive-index-') as name:
        for result in execute(swiftc, Path(name), 'ArchiveHistoryIndex', code):
            print(result['mode'], result['output'], flush=True)
