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
    for retired in ('captureTemporaryBeforeViewing(', 'replayCopyForInteraction(', 'shouldSuppressTemporaryContentReceipt('):
        assert retired not in archive
    with tempfile.TemporaryDirectory(prefix='nagramix-archive-upgrade-') as name:
        for result in execute(swiftc, Path(name), 'ArchiveUpgrade', test):
            print(result['mode'], result['output'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
