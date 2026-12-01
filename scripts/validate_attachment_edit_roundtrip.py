#!/usr/bin/env python3
"""Check attachment handoffs and run caption, replacement and mixed-post regressions."""
import argparse
from pathlib import Path
import tempfile

import validate_attachment_caption_preservation as captions
from validate_local_copy_delivery import execute, run
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_upstream_13_2_release import checked_plan, digest, guard_checks

STAGE = 'attachment_edit_roundtrip'


def validate(source, swiftc, work):
    plan = checked_plan(STAGE)
    for name, expected in {**plan['guards'], **plan['outputs']}.items():
        assert digest(source / name) == expected, name
    print('Guard checks:', len(guard_checks(source, STAGE, plan, work / 'guards')), flush=True)
    for name in plan['outputs']:
        run([swiftc, '-frontend', '-parse', source / name])

    menu = (source / captions.MENU).read_text()
    edit = (source / captions.EDIT).read_text()
    request = (source / captions.REQUEST).read_text()
    controller = (source / 'submodules/TelegramUI/Sources/ChatController.swift').read_text()
    api = (source / 'submodules/TelegramCore/Sources/ApiUtils/InstantPage.swift').read_text()
    before = captions.PreviousFiles(source, plan)
    assert 'pickerCaption == nil ? nil' in (before / captions.MENU).read_text()
    assert 'let resolvedCaption = pickedCaption ?? inputText' in menu
    assert menu.count('if self.nagramiXPickedFiles(mediaReferences, editing: editingMessageId') == 2
    assert menu.count('self.sendAttachmentPreparedMediaMessages(') == 5
    assert 'self?.sendPickedContent(items, draft: draftAtSelection' in menu
    assert 'self.presentationInterfaceState.interfaceState.editMessage?.messageId == messageId' in menu
    assert 'guard let draft = nagramiXPickerDraft(edit.inputState, caption: caption)' in controller
    assert 'messages.requestFullRichText(id: messageId)' in edit
    assert 'fromInstantPage: richTextAttribute.fullInstantPage ?? richTextAttribute.instantPage' in edit
    assert 'if case .done(false) = outcome, richText != nil { return confirmFullEdit() }' in request
    assert 'let target = editedMessage(in: result.messages)' in request
    assert 'guard received.isComplete' in request and 'actual == sent' in request
    assert 'getRichMessage(peer: inputPeer, id: messageId.id)' in request
    assert api.count('blocks.compactMap { $0.apiInputBlock(mediaIdRemap: mediaIdRemap) }') >= 4
    for name in ('apiInputPageListItem', 'apiInputPageOrderedListItem'):
        assert '$0.' + name + '(mediaIdRemap: mediaIdRemap)' in api

    validate_roundtrip(source, swiftc, work, source)
    host = (Path(__file__).with_name('tests') / 'NagramiXAttachmentConfirmation.swift').read_text()
    functions = [block(request, marker) for marker in ('                func confirmsNative(', '                func confirms(')]
    code = host.replace('// PRODUCTION_CONFIRMATIONS', '\n'.join(functions))
    for result in execute(swiftc, work, 'EditConfirmation', code):
        print(result['mode'], result['output'], flush=True)


def validate_roundtrip(source, swiftc, work, fixture_source):
    # Keep historical gates runnable on their exact snapshots. Exercise the new helpers
    # with the same real document model, attributed text conversion and wire-caption host.
    menu = (source / captions.MENU).read_text()
    edit = (source / captions.EDIT).read_text()
    before = captions.PreviousFiles(fixture_source, checked_plan(STAGE))
    originals = captions.PreviousFiles(before, checked_plan(captions.STAGE))
    code = captions.fixture(before, originals, False)
    model = (source / captions.MODEL).read_text()
    helpers = [
        block(model, 'public func nagramiXCompatibleCaptionAlbum('),
        block(menu, 'func nagramiXAttachmentItem('),
        block(menu, 'func nagramiXPickerDraft('),
        block(menu, 'private func nagramiXDraftWithPickedMedia('),
        block(edit, 'private func nagramiXReplacingAttachment('),
    ]
    for name, text in [('func nagramiXComposerCaptionMedia(', model),
                       ('func nagramiXComposerMediaMessages(', menu),
                       ('func nagramiXComposerCaptionMessages(', menu),
                       ('private func nagramiXContentIncludingAttachment(', edit),
                       ('private func nagramiXEditableCaptionMedia(', edit),
                       ('func nagramiXComposerFileDraft(', menu)]:
        code = code.replace(block(code, name), block(text, name), 1)
    code = code.replace('@main struct AttachmentCaptionChecks', 'struct AttachmentCaptionChecks')
    host = '''
typealias EngineRawMedia = Media
struct InvertMediaMessageAttribute: MessageAttribute {}
extension EnqueueMessage {
 func withUpdatedAttributes(_ update: ([MessageAttribute]) -> [MessageAttribute]) -> EnqueueMessage {
    switch self {
    case let .message(text, attributes, stickers, media, thread, reply, story, group, id, packs):
        return .message(text: text, attributes: update(attributes), inlineStickers: stickers, mediaReference: media,
                        threadId: thread, replyToMessageId: reply, replyToStoryId: story, localGroupingKey: group, correlationId: id, bubbleUpEmojiOrStickersets: packs)
    }
 }
}
extension EngineMedia { typealias Id = MediaId }
extension TelegramMediaImage {
 var partialReference: Int64? { nil }
 func withUpdatedPartialReference(_ reference: Int64?) -> TelegramMediaImage { self }
}
'''
    tests = Path(__file__).with_name('tests') / 'NagramiXAttachmentRoundtripTests.swift'
    for result in execute(swiftc, work, 'AttachmentRoundtrip', '\n'.join([host, code, *helpers, tests.read_text()])):
        print(result['mode'], result['output'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--canonical', action='store_true')
    mode.add_argument('--source', type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='attachment-edit-roundtrip-') as tmp:
        work = Path(tmp)
        source = args.source
        if args.canonical:
            source = work / 'source'
            canonical_projection(source, STAGE)
        validate(source, args.swiftc, work)
