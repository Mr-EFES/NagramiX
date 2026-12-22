#!/usr/bin/env python3
"""Exercise the native WebProxy connection callbacks and delegate reset."""

import argparse
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute
from validate_quick_format import block


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    args = parser.parse_args()
    source = (args.source / 'submodules/WebProxyTransport/Sources/WebProxyTransport.swift').read_text()
    connection = block(source, 'public final class WebProxyConnectionInterface:')
    fixture = (Path(__file__).with_name('tests') / 'NagramiXWebProxyDelegateLifecycle.swift').read_text()
    program = fixture.replace('// NATIVE_CONNECTION', connection.replace('@objc public func', 'public func'))
    with tempfile.TemporaryDirectory(prefix='nagramix-web-proxy-delegate-') as name:
        for result in execute(args.swiftc, Path(name), 'WebProxyDelegateLifecycle', program):
            print(result['mode'], result['output'])


if __name__ == '__main__':
    main()
