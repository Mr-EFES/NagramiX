#!/usr/bin/env python3
"""Exercise bulk-read capture against the pinned Postbox binary preference codec."""
import argparse
import sys
import tempfile
from pathlib import Path

from validate_bulk_read_reconciliation import ACTIONS, MEMBERSHIP, TESTS, standalone
from validate_local_copy_delivery import execute
from validate_quick_format import block
from validate_upstream_13_2_release import OVERLAY, checked_plan, digest, guard_checks

STAGE = 'bulk_read_marker_storage'
POSTBOX = 'submodules/Postbox/Sources/'


def fixture(source, actions, plan):
    # Reuse the transaction/RPC doubles, replacing their JSON preference store with Postbox.
    boundary = (TESTS / 'NagramiXReadModeActionTests.swift').read_text().split('@main struct ReadModeActionTests')[0]
    entry = (source / POSTBOX / 'PreferencesEntry.swift').read_text()
    boundary = boundary.replace(block(boundary, 'struct PreferencesEntry {'), block(entry, 'public final class PreferencesEntry:'))
    boundary = boundary.replace('    init?(_ data: MessageHistoryThreadData) { self.data = PreferencesEntry(data) }', """
    init?(_ data: MessageHistoryThreadData) {
        guard let entry = PreferencesEntry(data) else { return nil }
        self.data = entry
    }""")
    members_plan = checked_plan('bulk_read_reconciliation')
    members = (OVERLAY / members_plan['guard_sources'][MEMBERSHIP]).read_text()
    coding = standalone(source / POSTBOX / 'Coding.swift')
    # The Linux Foundation description formatter differs. The probe never formats a buffer.
    if sys.platform != 'darwin':
        coding = coding.replace(block(coding, '    public var description: String {'),
                                '    public var description: String { fatalError("unexpected description") }')
    # Typed Codable preference reads skip the type hash. No LMDB comparison or error logging is expected.
    parts = ['import Foundation', 'func murMurHashString32(_ string: String) -> Int32 { 0 }',
             'func mdb_cmp_memn(_ a: UnsafeRawPointer, _ n: Int, _ b: UnsafeRawPointer, _ m: Int) -> Int32 { fatalError() }',
             'func postboxLog(_ message: String) { fatalError(message) }', coding]
    parts += [standalone(source / name) for name in sorted(plan['native_guards']) if '/Utils/' in name]
    parts += [boundary, (TESTS / 'NagramiXBulkReadTests.swift').read_text().split('@main struct BulkReadTests')[0],
              block(members, 'func peerKeepsReadState('),
              next(line for line in members.splitlines() if line.startswith('let nonMemberChannelReadState:'))]
    models = OVERLAY / 'Sources/NagramiXMediaSettings/Sources'
    parts += [standalone(models / ('NagramiX' + name + 'Settings.swift')) for name in ('ReadMode', 'Privacy', 'Ghost', 'Story')]
    parts += [standalone(actions), standalone(source / ACTIONS[1])]
    return '\n'.join(parts)


def validate(source, work, swiftc):
    plan = checked_plan(STAGE)
    if source is None:
        source = work / 'canonical'
        for name, template in {**plan['guard_sources'], **plan['replacements']}.items():
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((OVERLAY / template).read_bytes())
    for name, expected in {**plan['outputs'], **plan['guards']}.items():
        assert digest(source / name) == expected, name
    print('Guard checks:', len(guard_checks(source, STAGE, plan, work / 'guards')), flush=True)
    tests = (TESTS / 'NagramiXBulkReadMarkerStorageTests.swift').read_text()
    for result in execute(swiftc, work, 'BulkReadStorage', fixture(source, source / ACTIONS[0], plan) + '\n' + tests):
        print(result['mode'], result['output'], flush=True)
    old = fixture(source, OVERLAY / plan['previous'][ACTIONS[0]], plan)
    # Check the earlier trap at the adapter entry. Optimized Apple binaries can omit a backtrace.
    failure = 'build240: Postbox requested a single-value encoding container'
    signature = 'func singleValueContainer() -> SingleValueEncodingContainer {'
    assert old.count(signature) == 1
    old = old.replace(signature, signature + '\nFileHandle.standardError.write(Data("' + failure + '\\n".utf8))')
    for result in execute(swiftc, work, 'Build240BulkReadStorage', old + '\n' + tests, failure,
                          failure_code=-5 if sys.platform == 'darwin' else -4):
        print(result['mode'], 'original bulk-read storage trap confirmed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--canonical', action='store_true')
    mode.add_argument('--source', type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='bulk-read-marker-') as tmp:
        validate(args.source, Path(tmp), args.swiftc)
