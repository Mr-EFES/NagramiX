#!/usr/bin/env python3
"""Exercise the actual MTProto socket initializer and iOS connect callback in both I/O modes."""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path

from validate_upstream_13_2_release import OVERLAY, checked_plan, digest, guard_checks

STAGE = 'mtproto_socket_streams'
BASE = 'submodules/MtProtoKit/Sources/'
INIT = '- (id)initWithDelegate:(id)aDelegate delegateQueue:(dispatch_queue_t)dq enableCFStreamsOnConnect:(BOOL)enableCFStreams'


def method(text, signature):
    return re.search(r'^' + re.escape(signature) + r'\s*\{.*?^\}', text, re.M | re.S)[0]


def validate(source, clang, work, plan):
    for name, expected in plan['outputs'].items():
        assert digest(source / name) == expected, name
    socket = (source / BASE / 'GCDAsyncSocket.m').read_text()
    header = (source / BASE / 'GCDAsyncSocket.h').read_text()
    transport = (source / BASE / 'MTTcpConnection.m').read_text()
    native = (OVERLAY / plan['previous'][BASE + 'GCDAsyncSocket.m']).read_text()
    for signature in ('- (void)doReadEOF', '- (void)closeWithError:(NSError *)error',
                      '- (void)cf_startTLS', '- (void)setupReadAndWriteSourcesForNewlyConnectedSocket:(int)socketFD'):
        assert method(native, signature) == method(socket, signature), signature
    assert INIT + ';' in header.splitlines()
    fixture = (Path(__file__).parent / 'tests/NagramiXMtprotoSocketStreams.m').read_text()
    fragments = {
        'SOCKET_FLAGS': re.search(r'enum GCDAsyncSocketFlags\s*\{[^}]+\};', socket)[0],
        'READ_EOF': method(socket, '- (void)doReadEOF'),
        'CLOSE_WITH_ERROR': method(socket, '- (void)closeWithError:(NSError *)error'),
        'SOCKET_CONFIG': re.search(r'enum GCDAsyncSocketConfig\s*\{[^}]+\};', socket)[0],
        'STREAM_INIT_DECLARATION': INIT + ';',
        'STREAM_INIT': method(socket, INIT),
        'DID_CONNECT': method(socket, '- (void)didConnect:(int)aConnectIndex'),
        'TRANSPORT_INIT': method(transport.split('@implementation MTGcdAsyncSocketTcpConnectionInterface\n', 1)[1],
                                 '- (instancetype)initWithDelegate:(id<MTTcpConnectionInterfaceDelegate>)delegate delegateQueue:(dispatch_queue_t)delegateQueue'),
    }
    for key, value in fragments.items():
        marker = '/* ' + key + ' */'
        assert fixture.count(marker) == 1
        fixture = fixture.replace(marker, value)
    probe = work / 'SocketStreams.m'
    probe.write_text(fixture)
    for mode in ('-O0', '-O2'):
        executable = work / 'socket-streams'
        subprocess.run([clang, '-fobjc-arc', '-fblocks', '-Wall', '-Werror', mode, probe,
                        '-framework', 'Foundation', '-framework', 'CoreFoundation', '-o', executable], check=True)
        subprocess.run([executable], check=True, timeout=30)
        print(mode, 'six socket lifecycle cases passed', flush=True)
    print('Guard checks:', len(guard_checks(source, STAGE, plan, work / 'guards')), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--canonical', action='store_true')
    mode.add_argument('--source', type=Path)
    parser.add_argument('--clang', required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='mtproto-socket-streams-') as tmp:
        work = Path(tmp)
        plan = checked_plan(STAGE)
        source = args.source
        if args.canonical:
            source = work / 'source'
            for path, template in plan['replacements'].items():
                output = source / path
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes((OVERLAY / template).read_bytes())
        validate(source, args.clang, work, plan)
