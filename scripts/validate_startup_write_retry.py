#!/usr/bin/env python3
"""Exercise the actual startup write gate against failed and partial writes."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from validate_local_copy_delivery import execute
from validate_quick_format import block


def validate(source, swiftc):
    app = source / 'submodules/TelegramUI/Sources/AppDelegate.swift'
    subprocess.run([swiftc, '-frontend', '-parse', app], check=True)
    code = app.read_text()
    initial = block(code, 'func application(_ application: UIApplication, didFinishLaunchingWithOptions')
    resume = block(code, 'private func finishLaunch(')
    assert initial.index('TempBox.initializeShared') < initial.index('self.pendingLaunch = {')
    assert initial.index('BGTaskScheduler.shared.register') < initial.index('self.resumeLaunchIfWritable()')
    assert 'self.presentLaunchWriteFailure()' in block(code, 'func handleDidBecomeActive()')
    for marker, reply in [('didReceiveRemoteNotification userInfo:', '.failed'),
                          ('willPresent notification:', '[]')]:
        callback = block(code, marker)
        guard = callback.index('guard self.pendingLaunch == nil')
        assert guard < callback.index('completionHandler(' + reply + ')') < callback.index('self.sharedContextPromise.get()')
    assert code.count('self?.finishLaunch(') == 1 and 'self?.finishLaunch(' in initial
    for token in ('setupAccountManager(', 'BuildConfig.deviceSpecificEncryptionParameters('):
        assert token not in initial and token in resume
    for token in ('didFinishLaunchingWithOptions', 'TempBox.initializeShared', 'BGTaskScheduler.shared.register'):
        assert token not in resume
    gate = code[code.index('private static func launchWriteFailure()'):code.index('private func finishLaunch(')]
    assert 'preconditionFailure' not in gate and 'didFinishLaunchingWithOptions' not in gate
    fixture = Path(__file__).with_name('tests') / 'NagramiXStartupWriteRetry.swift'
    with tempfile.TemporaryDirectory() as temporary:
        for result in execute(swiftc, Path(temporary), 'StartupWriteRetry',
                              fixture.read_text().replace('// INSERT_GATE', gate)):
            print(result['mode'], result['output'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', default='swiftc')
    args = parser.parse_args()
    validate(args.source, args.swiftc)
