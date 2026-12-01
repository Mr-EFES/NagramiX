#!/usr/bin/env python3
"""Exercise the resolved cloud ID, edit acknowledgement and cache destination together."""
import argparse
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute, run
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_upstream_13_2_release import OVERLAY, checked_plan, digest, guard_checks

STAGE = 'attachment_edit_identity'
REQUEST = 'submodules/TelegramCore/Sources/PendingMessages/RequestEditMessage.swift'
UPLOAD = 'submodules/TelegramCore/Sources/PendingMessages/PendingMessageUploadedContent.swift'


def validate(source, swiftc, work):
    plan = checked_plan(STAGE)
    for name, sha in {**plan['guards'], **plan['outputs']}.items():
        assert digest(source / name) == sha, name
    print('Guard checks:', len(guard_checks(source, STAGE, plan, work / 'guards')), flush=True)
    run([swiftc, '-frontend', '-parse', source / REQUEST])
    request = (source / REQUEST).read_text()
    upload = (source / UPLOAD).read_text()
    # The uploader already implements the pre-resolved path. In an edit the TTL arguments are nil.
    assert 'isGrouped: resolveAttachmentId' in request
    assert 'autoremoveMessageAttribute: nil, autoclearMessageAttribute: nil' in request
    assert 'if autoclearMessageAttribute != nil || (photoVideo != nil && !isGrouped)' in upload
    assert 'if !isGrouped {' in upload and 'Api.functions.messages.uploadMedia(' in upload
    assert 'guard let id = nagramiXEditAttachmentId(inputMedia)' in request
    assert request.index('guard let id = nagramiXEditAttachmentId(inputMedia)') < request.index('request = network.request')
    assert request.index('toMedia = nagramiXConfirmedAttachment') < request.index('applyMediaResourceChanges(from: fromMedia.media, to: toMedia')
    assert 'toRichText.instantPage.isComplete, richEditApplied' in request
    assert 'return (expectedAttachmentId == nil || toMedia != nil, richEditApplied)' in request
    assert request.index('guard confirmation.native') < request.index('if !confirmation.rich')
    assert 'let saved = nagramiXConfirmedAttachment(id, caption: text, savedText: message.text, media: message.media)' in request

    validate_identity(request, swiftc, work)


def validate_identity(request, swiftc, work):
    previous = (OVERLAY / checked_plan(STAGE)['previous'][REQUEST]).read_text()
    fixture = (Path(__file__).with_name('tests') / 'NagramiXEditAttachmentIdentity.swift').read_text()
    code = fixture.replace('// RESOLVED_ID', block(request, 'private func nagramiXEditAttachmentId('))
    code = code.replace('// CONFIRMED_ATTACHMENT', block(request, 'private func nagramiXConfirmedAttachment('))
    code = code.replace('// PRIOR_CONFIRMATION', block(previous, '                func confirmsNative('))
    for result in execute(swiftc, work, 'EditIdentity', code):
        print(result['mode'], result['output'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--canonical', action='store_true')
    mode.add_argument('--source', type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='attachment-edit-identity-') as tmp:
        work = Path(tmp)
        source = args.source
        if args.canonical:
            source = work / 'source'
            canonical_projection(source, STAGE)
        validate(source, args.swiftc, work)
