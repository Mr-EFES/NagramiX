#!/usr/bin/env python3
"""Verify the upstream view-once viewer, screenshot reporting, and settings upgrades."""
import argparse
import json
from pathlib import Path
import re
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
    'submodules/TelegramCore/Sources/State/ManagedAutoremoveMessageOperations.swift',
    'submodules/TelegramCore/Sources/State/ManagedSynchronizeConsumeMessageContentsOperations.swift',
    'submodules/TelegramCore/Sources/TelegramEngine/Messages/MarkMessageContentAsConsumedInteractively.swift',
)
ENGINE = 'submodules/TelegramCore/Sources/TelegramEngine/Messages/TelegramEngineMessages.swift'
CHAT = 'submodules/TelegramUI/Sources/ChatController.swift'
NATIVE_METHODS = {
    ENGINE: 'public func addSecretChatMessageScreenshot(',
    CHAT: 'private func setupScreenCaptureDetectionIfNeeded()',
}
NATIVE_PLAYERS = (
    'submodules/MediaPlayer/Sources/MediaPlayerNode.swift',
    'submodules/TelegramUniversalVideoContent/Sources/NativeVideoContent.swift',
    'submodules/TelegramUniversalVideoContent/Sources/HLSVideoNativeContentNode.swift',
    'submodules/TelegramUI/Components/Chat/ChatMessageInteractiveMediaNode/Sources/ChatMessageInteractiveMediaNode.swift',
    'submodules/TelegramUI/Sources/ChatPinnedMessageTitlePanelNode.swift',
    'submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreen.swift',
    'submodules/GalleryUI/Sources/GalleryController.swift',
    'submodules/GalleryUI/Sources/Items/ChatImageGalleryItem.swift',
    'submodules/GalleryUI/Sources/Items/UniversalVideoGalleryItem.swift',
    'submodules/TelegramUI/Components/Chat/ChatMessageInteractiveInstantVideoNode/Sources/ChatMessageInteractiveInstantVideoNode.swift',
)


def capture_checks(source):
    statements = re.findall(r'(?m)^\s*(.*(?:setLayerDisableScreenshots\(|\.preventsCapture\s*=|\.captureProtected\s*=).*)$', source)
    arguments = re.findall(r'\bcaptureProtected:\s*([\w.]+)(?=[,)])', source)
    conditions = re.findall(r'(?m)^\s*(if .*\bcaptureProtected\b.*)\s*\{', source)
    return statements, arguments, conditions


def validate(source, swiftc):
    pin = json.loads((ROOT / 'ios/upstream_13_5/dependencies.json').read_text())['target_pin']
    for path in (*NATIVE_FILES, *NATIVE_METHODS):
        native = subprocess.check_output(['git', '-C', source, 'show', f'{pin}:{path}'])
        candidate = (source / path).read_bytes()
        if path in NATIVE_METHODS:
            method = NATIVE_METHODS[path]
            assert block(candidate.decode(), method) == block(native.decode(), method), path
        else:
            assert candidate == native, path

    for path in NATIVE_PLAYERS:
        native = subprocess.check_output(['git', '-C', source, 'show', f'{pin}:{path}'], text=True)
        candidate = (source / path).read_text()
        checks = capture_checks(candidate)
        if path.endswith('/UniversalVideoGalleryItem.swift'):
            # The custom PiP poster uses the native TransformImageNode protection.
            checks[0].remove('self.imageNode.captureProtected = item.isSecret || item.peerIsCopyProtected')
            eligibility = block(candidate, 'private func nagramiXCanOfferPictureInPicture(')
            assert '!item.isSecret, !item.peerIsCopyProtected' in eligibility
            assert '!nagramiXCanProcessOrdinaryMessage(message)' in eligibility
            assert 'nagramiXCanOfferPictureInPicture(self.item)' in block(candidate, 'private var hasPictureInPicture:')
        assert checks == capture_checks(native), path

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
    print('Verified the native view-once viewer, screenshot reporting and playback capture protection')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
