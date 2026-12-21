#!/usr/bin/env python3
"""Check outgoing JPEG metadata, settings persistence, and enqueue snapshots."""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile
import uuid

from album_editor import stage_plan
from validate_local_copy_delivery import run
from validate_quick_format import block


def validate(source, swiftc):
    plan = stage_plan('photo-metadata')
    preview = stage_plan('settings-import-preview')
    for path, digest in plan['outputs'].items():
        if path in preview['inputs']:
            assert preview['inputs'][path] == digest, path
            digest = preview['outputs'][path]
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path

    subs = source / 'submodules'
    media_settings = (subs / 'NagramiXMediaSettings/Sources/NagramiXMediaSettings.swift').read_text()
    jpeg = (subs / 'ImageCompression/Sources/NagramiXPhotoMetadata.swift').read_text()
    resource = (subs / 'LocalMediaResources/Sources/MediaResources.swift').read_text()
    photo_fetch = (subs / 'LocalMediaResources/Sources/FetchPhotoLibraryImageResource.swift').read_text()
    encoding = block(photo_fetch, 'private func fetchEncodedPhotoLibraryResource(')
    assert 'photoMetadataPolicy == true ? nagramiXStripJPEGMetadata(encoded) : encoded' in encoding
    assert 'putError(.generic)' in encoding and 'scaleImageToPixelSize(image: image, size: scaledSize)' in encoding
    dispatch = block(photo_fetch, 'public func fetchPhotoLibraryResource(')
    assert dispatch.index('guard removePhotoMetadata == false else { return image }') < dispatch.index('fetchPhotoCaptureMetadata(')
    assert 'nagramiXJPEGWithPhotoCaptureMetadata(data, metadata: metadata)' in dispatch
    aux = (subs / 'TelegramUI/Components/TelegramAccountAuxiliaryMethods/Sources/TelegramAccountAuxiliaryMethods.swift').read_text()
    assert 'removePhotoMetadata: photoLibraryResource.removePhotoMetadata' in aux

    send = subs / 'TelegramUI/Components/ChatMediaSend/Sources'
    plan_source = (send / 'ChatMediaSendPlan.swift').read_text()
    render = (send / 'ChatMediaSendRender.swift').read_text()
    messages = (send / 'ChatMediaSendMessages.swift').read_text()
    rendered = block(messages, 'func chatMediaSendRenderedImageMedia(')
    assert rendered.index('nagramiXStripJPEGMetadata(encodedData)') < rendered.index('try scaledImageData.write(')
    assert 'let shouldRemove = removePhotoMetadata ?? NagramiXMediaSettings.current.removePhotoMetadata' in rendered
    assert 'removePhotoMetadata: removePhotoMetadata' in block(messages, 'func chatMediaSendLibraryPhotoMedia(')
    assert 'removePhotoMetadata: item.options.nagramiXRemovePhotoMetadata' in block(render, 'func chatMediaSendPreparedRenderedImage(')
    assert 'removePhotoMetadata: settings.removePhotoMetadata' in (send / 'ChatMediaSendSingleItem.swift').read_text()
    assert 'removePhotoMetadata: item.options.nagramiXRemovePhotoMetadata' in (send / 'ChatMediaSendLivePhoto.swift').read_text()
    legacy = (subs / 'LegacyMediaPickerUI/Sources/LegacyMediaPickers.swift').read_text()
    assert 'mediaSettings.removePhotoMetadata ? nagramiXStripJPEGMetadata(encoded) : encoded' in legacy
    assert 'removePhotoMetadata: mediaSettings.removePhotoMetadata' in legacy

    ui = (subs / 'SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    assert '.highQualityPhotos(settings.media.highQualityPhotos), .removePhotoMetadata(settings.media.removePhotoMetadata)' in ui
    assert 'case .highQualityPhotos: return 901\n            case .removePhotoMetadata: return 902' in ui
    assert 'updateRemovePhotoMetadata: { value in update { $0.media.removePhotoMetadata = value } }' in ui
    assert 'title: presentationData.strings.nagramiXLocalized("NagramiX.Settings.Photos.RemoveMetadata")' in ui
    catalog = subs / 'NagramiXCore/Resources/ru.lproj/Localizable.strings'
    assert '"NagramiX.Settings.Photos.RemoveMetadata" = "Очищать метаданные";' in catalog.read_text()

    harness = (Path(__file__).with_name('tests') / 'NagramiXPhotoMetadata.swift').read_text()
    parts = [harness, jpeg, media_settings.replace('UserDefaults.standard', 'photoDefaults')]
    parts.extend(block(resource, marker).replace('public ', '') for marker in (
        'public struct PhotoLibraryMediaResourceId {', 'public enum MediaImageFormat:', 'public class PhotoLibraryMediaResource:',
    ))
    parts.extend(block(plan_source, marker) for marker in (
        'public struct ChatMediaSendItemOptions:', 'public struct ChatMediaSendGlobalOptions:',
    ))
    parts.append(block(render, 'func nagramiXPhotoSendOptions('))

    run([swiftc, '-frontend', '-parse', *(source / path for path in plan['outputs'])])
    with tempfile.TemporaryDirectory(prefix='nagramix-photo-metadata-') as name:
        work = Path(name)
        path = work / 'PhotoMetadata.swift'
        path.write_text('\n'.join(parts))
        env = dict(os.environ, XDG_CONFIG_HOME=str(work / 'prefs'))
        for mode, flags in [('debug', []), ('optimized', ['-O'])]:
            binary = work / mode
            run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                 '-module-cache-path', work / 'cache', *flags, path, '-o', binary])
            suite = 'NagramiXPhotoMetadata-' + uuid.uuid4().hex
            for scenario in ('fresh', 'read-off', 'read-on'):
                result = run([binary, scenario, suite], env=env, timeout=30)
                if result.stdout:
                    print(result.stdout.strip(), flush=True)
            print(f'{mode}: default ON, cold OFF/ON, both photo modes, queued/legacy resources and lossless JPEG cleanup passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
