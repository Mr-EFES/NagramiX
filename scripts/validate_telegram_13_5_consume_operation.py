#!/usr/bin/env python3
"""Execute the real 13.5 consume queue and its two restored call expressions.

The privacy settings and grouping body are production source. Postbox storage is
a bounded IO adapter; this does not replace the full Apple SDK/device checks.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

from validate_local_copy_delivery import capture_negative, execute
from validate_quick_format import block

ROOT = Path(__file__).resolve().parents[1]
CORE = 'submodules/TelegramCore/Sources/'
QUEUE = CORE + 'State/SynchronizeConsumeMessageContentsOperation.swift'
MARK = CORE + 'TelegramEngine/Messages/MarkMessageContentAsConsumedInteractively.swift'


def fixture(source):
    queue = (source / QUEUE).read_text()
    assert 'import NagramiXMediaSettings' in queue
    assert '//submodules/NagramiXMediaSettings' in (source / 'submodules/TelegramCore/BUILD').read_text()
    producer = block(queue, 'func addSynchronizeConsumeMessageContentsOperation(')
    mark = (source / MARK).read_text()
    automatic = block(mark, 'func _internal_markMessageContentAsConsumedInteractively(')
    explicit = block(mark, 'func _internal_markTemporaryMediaOpened(')
    native_call, = [line.strip() for line in automatic.splitlines() if 'addSynchronizeConsumeMessageContentsOperation(' in line]
    selected_call, = [line.strip() for line in explicit.splitlines() if 'addSynchronizeConsumeMessageContentsOperation(' in line]
    assert 'explicitMediaOpen:' not in native_call and 'explicitMediaOpen: true' in selected_call
    postbox = (source / 'submodules/Postbox/Sources/Postbox.swift').read_text()
    signatures = [next(line.strip().removeprefix('public ') for line in postbox.splitlines() if 'public func ' + name + '(' in line)
                  for name in ('operationLogAddEntry', 'operationLogRemoveEntry')]
    tags = (source / 'submodules/Postbox/Sources/PeerOperationLogTable.swift').read_text()
    types = '\n'.join(block(tags, marker) for marker in (
        'public enum StorePeerOperationLogEntryTagLocalIndex',
        'public enum StorePeerOperationLogEntryTagMergedIndex', 'public struct PeerOperationLogTag:'))
    namespace = (source / (CORE + 'SyncCore/SyncCore_Namespaces.swift')).read_text()
    tag = next(line.strip() for line in namespace.splitlines() if 'static let SynchronizeConsumeMessageContents =' in line)
    operation = (source / (CORE + 'SyncCore/SyncCore_SynchronizeConsumeMessageContentsOperation.swift')).read_text()
    ids = next(line.strip().removeprefix('public ') for line in operation.splitlines() if 'public let messageIds:' in line)
    initializer = block(operation, '    public init(messageIds:').replace('public ', '', 1)
    grouping = block((source / (CORE + 'Utils/MessageUtils.swift')).read_text(),
                     'func messagesIdsGroupedByPeerId(_ ids: Set<MessageId>)')
    settings_root = source / 'submodules/NagramiXMediaSettings/Sources'
    settings = '\n'.join((settings_root / name).read_text() for name in (
        'NagramiXReadModeSettings.swift', 'NagramiXPrivacySettings.swift', 'NagramiXGhostSettings.swift'))
    adapter = ADAPTER.replace('// LOG_TYPES', types).replace('// LOG_TAG', tag)
    adapter = adapter.replace('// OP_IDS', ids).replace('// OP_INIT', initializer)
    adapter = adapter.replace('// LOG_ADD', signatures[0]).replace('// LOG_REMOVE', signatures[1])
    callers = ('func nativeAutomaticCaller(transaction: Transaction, message: Message) {\n' + native_call
               + '\n}\nfunc nativeSelectedCaller(transaction: Transaction, messageId: MessageId) {\n' + selected_call + '\n}\n')
    return settings + '\n' + adapter + '\n' + grouping + '\n' + producer + '\n' + callers + '\n' + TESTS, producer


ADAPTER = r'''
public struct PeerId: Hashable { let value: Int64 }
public struct MessageId: Hashable { let peerId: PeerId; let namespace: Int32; let id: Int32 }
struct Message { let id: MessageId }
protocol PostboxCoding {}
// LOG_TYPES
enum OperationLogTags { // LOG_TAG
}
final class SynchronizeConsumeMessageContentsOperation: PostboxCoding {
    // OP_IDS
    // OP_INIT
}
final class Transaction {
    var batches: [(PeerId, [MessageId])] = []
    var removals = 0
    // LOG_ADD
        precondition(tag == OperationLogTags.SynchronizeConsumeMessageContents)
        guard case .automatic = tagLocalIndex, case .automatic = tagMergedIndex,
              let operation = contents as? SynchronizeConsumeMessageContentsOperation else { fatalError("native queue types") }
        batches.append((peerId, operation.messageIds))
    }
    // LOG_REMOVE
        removals += 1
        return true
    }
}
'''

TESTS = r'''
var checks = 0
func check(_ value: @autoclosure () -> Bool, _ label: String) {
    checks += 1
    if !value() { print("FAIL " + label); exit(91) }
}
@main struct ConsumeOperationTests {
    static func main() {
        let a = MessageId(peerId: PeerId(value: 1), namespace: 0, id: 1)
        let b = MessageId(peerId: PeerId(value: 1), namespace: 0, id: 2)
        let c = MessageId(peerId: PeerId(value: 2), namespace: 0, id: 1)
        for mode in NagramiXReadMode.allCases { for onAction in [false, true] {
            NagramiXPrivacySettings.update { $0.readMode = mode; $0[.readOnAction] = onAction }
            let hidden = mode == .local || onAction
            check(NagramiXGhostSettings.current.hidesMessageReads == hidden, "actual privacy getter")
            for kind in ["default", "false", "true"] { for ids in [[], [a], [a,a], [a,b], [c,a,b,c]] {
                let transaction = Transaction()
                switch kind {
                case "default": addSynchronizeConsumeMessageContentsOperation(transaction: transaction, messageIds: ids)
                case "false": addSynchronizeConsumeMessageContentsOperation(transaction: transaction, messageIds: ids, explicitMediaOpen: false)
                default: addSynchronizeConsumeMessageContentsOperation(transaction: transaction, messageIds: ids, explicitMediaOpen: true)
                }
                let allowed = !hidden || kind == "true"
                let expected = allowed ? Set(ids) : []
                check(Set(transaction.batches.flatMap { $0.1 }) == expected, "queue privacy and explicit override")
                check(transaction.batches.count == Set(expected.map { $0.peerId }).count, "one native batch per peer")
                for batch in transaction.batches {
                    check(!batch.1.isEmpty && batch.1.allSatisfy { $0.peerId == batch.0 }, "native peer isolation")
                    check(batch.1.count == Set(batch.1).count, "native ID deduplication")
                }
                check(transaction.removals == 0, "native append keeps previous queue entries")
            }}
            let automatic = Transaction()
            nativeAutomaticCaller(transaction: automatic, message: Message(id: a))
            check(automatic.batches.flatMap { $0.1 } == (hidden ? [] : [a]), "actual automatic caller and default")
            let selected = Transaction()
            nativeSelectedCaller(transaction: selected, messageId: b)
            check(selected.batches.flatMap { $0.1 } == [b], "actual selected caller preserves explicit open")
        }}
        UserDefaults.standard.removeObject(forKey: "nagramix.privacy.individual.v2")
        print("temporary consume operation checks: \(checks)")
    }
}
'''


def validate(source, swiftc):
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / 'sdk-temporary-consume-operation.json').read_text())
    assert hashlib.sha256((port / 'sdk-temporary-consume-operation.patch').read_bytes()).hexdigest() == plan['patch_sha256']
    assert set(plan['inputs']) == set(plan['outputs']) == {QUEUE}
    assert hashlib.sha256((source / QUEUE).read_bytes()).hexdigest() == plan['outputs'][QUEUE]
    assert (source / QUEUE).read_bytes() == (ROOT / 'ios/content_interaction_consent/After79.inc').read_bytes()
    code, producer = fixture(source)
    with tempfile.TemporaryDirectory(prefix='consume-operation-13-5-') as tmp:
        folder = Path(tmp)
        previous = os.environ.get('XDG_CONFIG_HOME')
        os.environ['XDG_CONFIG_HOME'] = str(folder / 'settings')
        try:
            runs = execute(swiftc, folder, 'ConsumeOperation', code)
            original = block((source / QUEUE).read_text().replace(', explicitMediaOpen: Bool = false', '')
                             .replace('    guard !NagramiXGhostSettings.current.hidesMessageReads || explicitMediaOpen else { return }\n', ''),
                             'func addSynchronizeConsumeMessageContentsOperation(')
            rejected = capture_negative(swiftc, folder, 'Original261', code.replace(producer, original), 'extra argument')
            for name, changed in [
                ('LostOverride', producer.replace(' || explicitMediaOpen', '')),
                ('WrongDefault', producer.replace('explicitMediaOpen: Bool = false', 'explicitMediaOpen: Bool = true')),
                ('MissingPrivacy', producer.replace('    guard !NagramiXGhostSettings.current.hidesMessageReads || explicitMediaOpen else { return }\n', '')),
            ]:
                assert changed != producer
                runs += execute(swiftc, folder, name, code.replace(producer, changed), 'queue privacy and explicit override')
        finally:
            if previous is None: os.environ.pop('XDG_CONFIG_HOME', None)
            else: os.environ['XDG_CONFIG_HOME'] = previous
    report = {'runs': runs, 'original_sdk_error_rejected': rejected, 'production_callers': 2,
              'settings': 'actual 13.5 source', 'postbox': 'bounded IO adapter'}
    print('temporary consume operation', json.dumps(report, ensure_ascii=False), flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
