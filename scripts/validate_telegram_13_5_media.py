#!/usr/bin/env python3
"""Verify the upstream view-once viewer, screenshot reporting, and settings upgrades."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from validate_quick_format import block
from validate_local_copy_delivery import execute

ROOT = Path(__file__).resolve().parents[1]
NATIVE_FILES = (
    'submodules/TelegramUI/Sources/Chat/ChatControllerOpenViewOnceMediaMessage.swift',
    'submodules/GalleryUI/Sources/SecretMediaPreviewController.swift',
    'submodules/TelegramCore/Sources/SecretChats/SetSecretChatMessageAutoremoveTimeoutInteractively.swift',
    'submodules/TelegramCore/Sources/State/ManagedSecretChatOutgoingOperations.swift',
)
ENGINE = 'submodules/TelegramCore/Sources/TelegramEngine/Messages/TelegramEngineMessages.swift'


def validate(source, swiftc):
    pin = json.loads((ROOT / 'ios/upstream_13_5/dependencies.json').read_text())['target_pin']
    for path in (*NATIVE_FILES, ENGINE):
        native = subprocess.check_output(['git', '-C', source, 'show', f'{pin}:{path}'])
        candidate = (source / path).read_bytes()
        if path == ENGINE:
            method = 'public func addSecretChatMessageScreenshot('
            assert block(candidate.decode(), method) == block(native.decode(), method), path
        else:
            assert candidate == native, path

    settings = source / 'submodules/NagramiXMediaSettings/Sources'
    suite = ROOT / 'scripts/tests/NagramiXNativeCaptureSettings.swift'
    tab_settings = (source / 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift').read_text()
    for key in ('nagramix.messages.replayViewOnce', 'nagramix.messages.saveTemporaryMessages'):
        assert key not in tab_settings, key
    test_source = '\n'.join(path.read_text() for path in
                            (settings / 'NagramiXPrivacySettings.swift', settings / 'NagramiXReadModeSettings.swift', suite))
    with tempfile.TemporaryDirectory(prefix='nagramix-native-capture-') as tmp:
        for result in execute(swiftc, Path(tmp), 'NativeCaptureSettings', test_source):
            print(result['mode'], result['output'])
    print('Verified the native view-once viewer and screenshot producer, queue and engine paths')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
