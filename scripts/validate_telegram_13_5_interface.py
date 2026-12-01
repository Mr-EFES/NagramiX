#!/usr/bin/env python3
"""Check Telegram 13.5 peer-picker options and the rich clipboard API on the host."""
import argparse
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute
from validate_quick_format import block


def validate(source, swiftc):
    filter_source = source / 'submodules/AccountContext/Sources/PeerSelectionController.swift'
    pasteboard = source / 'submodules/Pasteboard/Sources/Pasteboard.swift'
    fixtures = Path(__file__).with_name('tests') / 'NagramiXInterfaceUpgrade.swift'
    code = fixtures.read_text().replace('// FILTER', block(filter_source.read_text(), 'public struct ChatListNodePeersFilter:'))
    code = code.replace('// CLIPBOARD', block(pasteboard.read_text(), 'public func messageTextPasteboardItem('))
    with tempfile.TemporaryDirectory(prefix='nagramix-13-5-interface-') as name:
        for result in execute(swiftc, Path(name), 'InterfaceUpgrade', code):
            print(result['mode'], result['output'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
