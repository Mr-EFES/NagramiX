#!/usr/bin/env python3
"""Verify the upstream view-once viewer, screenshot reporting, and settings upgrades."""
import argparse
import base64
import json
from pathlib import Path
import re
import subprocess
import tempfile

from validate_original_video_delivery import check_delivery
from pip_background_completion import validate as check_pip_background_completion
from validate_quick_format import block
from validate_local_copy_delivery import execute
from validate_telegram_13_5_free_content import check_free_content
from video_background_audio_resume import validate as check_video_audio_resume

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
    statements = re.findall(r'(?m)^\s*(.*(?:setLayerDisableScreenshots\(|nagramiXSetLayerDisableScreenshots\(|nagramiXSetVideoCaptureProtection\(|\.preventsCapture\s*=|\.captureProtected\s*=).*)$', source)
    arguments = re.findall(r'\bcaptureProtected:\s*([\w.]+)(?=[,)])', source)
    conditions = re.findall(r'(?m)^\s*(if .*\bcaptureProtected\b.*)\s*\{', source)
    return statements, arguments, conditions


def expected_capture_source(native, path):
    plan = json.loads((ROOT / 'ios/screenshot_bypass_patches.json').read_text())
    for changed, before, after, count in plan['patches']:
        if changed == path:
            native = native.replace(before, after, count)
    if path.endswith('/HLSVideoNativeContentNode.swift'):
        native = native.replace('setLayerDisableScreenshots(self.imageNode.layer, true)',
            'nagramiXSetLayerDisableScreenshots(self.imageNode.layer, true, allowsBypass: nagramiXAllowsScreenshotBypass)')
    if path.endswith('/ChatImageGalleryItem.swift'):
        native = native.replace('message.nagramiXAllowsScreenshotBypass && !isSecret',
            'message.nagramiXAllowsScreenshotBypass')
    return native


def check_original_videos(source, swiftc, work):
    share = (source / 'submodules/ShareItems/Sources/ShareItems.swift').read_text()
    extension = (source / 'submodules/TelegramUI/Components/ShareExtensionContext/Sources/ShareExtensionContext.swift').read_text()
    settings = (source / 'submodules/NagramiXMediaSettings/Sources/NagramiXMediaSettings.swift').read_text()
    assert 'originalVideos: NagramiXMediaSettings.sharedOriginalVideos(appGroupIdentifier: strongSelf.initializationData.appGroupIdentifier)' in extension
    assert 'to: peerId, value: $0, originalVideos: originalVideos)' in share
    branch = share[share.index('if originalVideos &&'):share.index('return upload\n')]
    original, stock = branch.split('} else {', 1)
    assert 'originalShareVideoUpload(' in original and 'LocalFileVideoMediaResource(' in stock
    assert '!sendAsInstantRoundVideo' in original and 'value["isAnimation"] as? Bool != true' in original
    assert 'if previous.originalVideos != value.originalVideos' in settings
    assert 'NagramiXMediaSettings.publishOriginalVideosForSharing()' in (source / 'submodules/TelegramUI/Sources/AppDelegate.swift').read_text()
    native_file_size = (source / 'submodules/Postbox/Sources/FileSize.swift').read_text()
    assert 'S_IFLNK' in native_file_size and 'return 0' in native_file_size
    capture = (source / 'submodules/LegacyComponents/Sources/TGCameraCapturedVideo.m').read_text()
    assert 'createSymbolicLinkAtPath:updatedUrl.path withDestinationPath:url.path' in capture

    def add_share_cases(code):
        side_effects = (source / 'submodules/SSignalKit/SwiftSignalKit/Source/Signal_SideEffects.swift').read_text()
        code += '\n' + block(side_effects, 'public func afterDisposed<T, E, R>(')
        code += '\n' + block(share, 'private func originalShareVideoUpload(')
        code += '\nprivate ' + block(share, 'func loadValues(_ avAsset:')
        condition = original.splitlines()[0].removeprefix('if ').removesuffix(' {')
        cases = (ROOT / 'scripts/tests/NagramiXOriginalVideoShare.swift').read_text()
        code += '\n' + cases.replace('SHARE_ORIGINAL_CONDITION', condition)
        marker = '// CAPTURE_AND_SHARE_CASES'
        assert code.count(marker) == 1
        return code.replace(marker, 'try checkOriginalCaptureAndShare(folder: folder, mp4: mp4, mov: mov, check: check, wait: wait, verify: verify)')

    check_delivery(source, swiftc, work, extra_tests=add_share_cases)


def check_story_download(source, swiftc, work):
    view = (source / 'submodules/TelegramUI/Components/Stories/StoryContainerScreen/Sources/StoryItemSetContainerComponent.swift').read_text()
    save = (source / 'submodules/SaveToCameraRoll/Sources/NagramiXStorySave.swift').read_text()
    access = (source / 'submodules/DeviceAccess/Sources/DeviceAccess.swift').read_text()
    settings = (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    assert 'NagramiXStoryDownloadSettings.setEnabled(value)' in settings
    gate = block(view, 'private var nagramiXCanDownloadStory:')
    assert 'NagramiXStoryDownloadSettings.enabled' in gate and 'isForwardingDisabled' not in gate
    assert '} else if !component.slice.item.storyItem.isForwardingDisabled || self.nagramiXCanDownloadStory {' in view
    assert 'if self.nagramiXCanDownloadStory {' in view and '#selector(self.nagramiXDownloadStoryPressed)' in view
    assert 'if self.nagramiXCanDownloadStory {\n                self.nagramiXDownloadStoryPressed()' in block(view, 'private func requestSave()')
    assert 'self.updateIsProgressPaused()' in block(view, 'private var nagramiXStorySaveActive = false')
    assert 'if self.nagramiXStorySaveActive || component.pinchState != nil {\n                return .pause' in block(view, 'private func itemProgressMode()')
    engine = (source / 'submodules/TelegramCore/Sources/TelegramEngine/Resources/TelegramEngineResources.swift').read_text()
    assert 'return self.mediaResourceData.export(to: destinationPath)' in block(engine, 'public func export(to destinationPath:')
    permission = block(access, 'if case .addOnly = mediaLibrarySubject, #available')
    assert permission + ' else if let value = cachedMediaLibraryAccessStatus' in access

    kit = source / 'submodules/SSignalKit/SwiftSignalKit/Source'
    parts = [(kit / name).read_text() for name in ('Atomic.swift', 'Disposable.swift', 'Subscriber.swift')]
    parts.extend(((kit / 'Signal.swift').read_text().split('@available(iOS 13.0', 1)[0],
                  block((kit / 'Signal_Take.swift').read_text(), 'public func take<T, E>(_ count:'),
                  block((kit / 'Signal_Mapping.swift').read_text(), 'public func filter<T, E>(')))
    fixtures = ROOT / 'scripts/tests'
    boundary = (fixtures / 'NagramiXStoryProfileBoundary.swift').read_text().split('struct UIImage {}')[0]
    tests = (fixtures / 'NagramiXStoryDownload135.swift').read_text().replace('// PHOTO_ACCESS_BRANCH', permission)
    tests = tests.replace('// DOWNLOAD_ELIGIBILITY', gate)
    sample = (fixtures / 'fixtures/original-video-media/video.mp4').read_bytes()
    parts.extend((boundary, (source / 'submodules/NagramiXCore/Sources/NagramiXStoryDownloadSettings.swift').read_text(),
                  block(save, 'public enum NagramiXStorySaveError:'),
                  block(save, 'private func nagramiXPerformStorySave('),
                  tests.replace('MP4_FIXTURE', base64.b64encode(sample).decode())))
    for result in execute(swiftc, work, 'StoryDownload', '\n'.join(parts)):
        print(result['mode'], result['output'])


def validate(source, swiftc):
    from validate_snapshot_audio_wallpaper import validate as validate_snapshot_audio_wallpaper
    validate_snapshot_audio_wallpaper(source, swiftc)
    pin = json.loads((ROOT / 'ios/upstream_13_5/dependencies.json').read_text())['target_pin']
    policy = (source / 'submodules/TelegramCore/Sources/Utils/NagramiXCaptureProtectionPolicy.swift').read_text()
    restored_messages = 'public func nagramiXTemporaryMessagesEnabled()' in policy
    previous = {}
    if restored_messages:
        from validate_telegram_13_5_messages import previous_message_sources
        previous = previous_message_sources(source)
    for path in (*NATIVE_FILES, *NATIVE_METHODS):
        native = subprocess.check_output(['git', '-C', source, 'show', f'{pin}:{path}'])
        candidate = (source / path).read_bytes()
        if path in NATIVE_METHODS:
            method = NATIVE_METHODS[path]
            expected = block(native.decode(), method)
            if path == ENGINE:
                expected = expected.replace('return _internal_addSecretChatMessageScreenshot',
                    'if NagramiXPrivacySettings.current.bypassScreenshots { return .complete() }\n            return _internal_addSecretChatMessageScreenshot')
            elif path == CHAT:
                expected = expected.replace('                        let _ = strongSelf.context.engine.messages.addSecretChatMessageScreenshot',
                    '                        if !nagramiXShouldNotifyScreenCapture() { return true }\n                        let _ = strongSelf.context.engine.messages.addSecretChatMessageScreenshot')
                expected = expected.replace('                    let _ = (self.context.sharedContext.mediaManager.globalMediaPlayerState',
                    '                    guard nagramiXShouldNotifyScreenCapture() else { return true }\n                    let _ = (self.context.sharedContext.mediaManager.globalMediaPlayerState')
            assert block(candidate.decode(), method) == expected, path
        elif path.endswith('/SecretMediaPreviewController.swift'):
            expected = native.decode().replace('if let strongSelf = self, strongSelf.traceVisibility() {',
                'if let strongSelf = self, strongSelf.traceVisibility(), nagramiXShouldNotifyScreenCapture() {')
            assert candidate.decode() == expected, path
        else:
            # The 1.2 patch adds explicit temporary-message branches. Its exact
            # checked 1.1 input must still equal the native 13.5 implementation.
            assert previous.get(path, candidate) == native, path

    for path in NATIVE_PLAYERS:
        native = subprocess.check_output(['git', '-C', source, 'show', f'{pin}:{path}'], text=True)
        candidate = (source / path).read_text()
        checks = capture_checks(candidate)
        if path.endswith('/UniversalVideoGalleryItem.swift'):
            # The custom PiP poster uses the native TransformImageNode protection.
            checks[0].remove('self.imageNode.captureProtected = item.isSecret || item.peerIsCopyProtected')
            eligibility = block(candidate, 'private func nagramiXCanOfferPictureInPicture(')
            assert 'let item, !item.isSecret else' in eligibility
            assert 'message.paidContent != nil || message.adAttribute != nil' in eligibility
            assert 'nagramiXCanProcessOrdinaryMessage(message)' not in eligibility
            assert 'nagramiXCanOfferPictureInPicture(self.item)' in block(candidate, 'private var hasPictureInPicture:')
        assert checks == capture_checks(expected_capture_source(native, path)), (path, checks, capture_checks(expected_capture_source(native, path)))

    settings = source / 'submodules/NagramiXMediaSettings/Sources'
    suite = ROOT / 'scripts/tests/NagramiXNativeCaptureSettings.swift'
    tab_settings = (source / 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift').read_text()
    for key in ('nagramix.messages.replayViewOnce', 'nagramix.messages.saveTemporaryMessages'):
        if restored_messages:
            assert key in tab_settings, key
        else:
            assert key not in tab_settings, key
    test_source = '\n'.join(path.read_text() for path in
                            (settings / 'NagramiXPrivacySettings.swift', settings / 'NagramiXReadModeSettings.swift', suite))
    with tempfile.TemporaryDirectory(prefix='nagramix-native-capture-') as tmp:
        for result in execute(swiftc, Path(tmp), 'NativeCaptureSettings', test_source):
            print(result['mode'], result['output'])
        check_original_videos(source, swiftc, Path(tmp))
        check_story_download(source, swiftc, Path(tmp))
        check_free_content(source, swiftc, Path(tmp))
        if restored_messages:
            check_pip_background_completion(source, swiftc, Path(tmp))
            check_video_audio_resume(source, swiftc, Path(tmp))
    print('Verified story downloads, Free Content ON/OFF and capture policies')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
