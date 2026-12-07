#!/usr/bin/env python3
"""Exercise the Telegram 13.5 chat editor callback and attachment handoffs."""
import argparse
from pathlib import Path
import tempfile
import subprocess

import validate_attachment_caption_preservation as captions
from validate_attachment_edit_identity import validate_identity
from validate_attachment_edit_roundtrip import STAGE, validate_roundtrip
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_edit_callback_capture import validate_callbacks
from validate_local_copy_delivery import execute
from unified_attachment_replacement import checked_plan


UI = 'submodules/TelegramUI/'


def validate_attachment_replacement(source, swiftc, work):
    def read(path):
        return (source / (UI + path)).read_text()

    panel = read('Sources/ChatInterfaceStateAccessoryPanels.swift')
    expanded = block(read('Sources/ChatControllerNode.swift'), 'func openExpandedInput()')
    menu = read('Sources/ChatControllerOpenAttachmentMenu.swift')
    controller = read('Sources/ChatController.swift')
    edit = read('Sources/Chat/ChatControllerLoadDisplayNode.swift')
    screen = read('Components/RichTextAttachmentScreen/Sources/RichTextAttachmentScreen.swift')
    bubble = read('Components/Chat/ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift')
    card = read('Components/Chat/ChatInputMessageAccessoryPanel/Sources/ChatInputMessageAccessoryPanel.swift')

    # The same action, state and card are used by both supported edit entry points.
    assert 'nagramiXEditAccessoryPanel(' in block(panel, 'func textInputAccessoryPanel(')
    assert 'nagramiXEditAccessoryPanel(' in expanded
    assert 'replacement: editState?.mediaReference' in panel
    assert 'lhs.replacement != rhs.replacement' in card
    assert 'edit?.replacement ?? .message(' in card
    assert 'editAccessoryUpdates: attachmentUpdates' in expanded
    assert 'self.editAccessoryDisposable?.dispose()' in screen
    assert 'action: { _ in replaceEditedAttachment() }' in screen
    assert 'menu.dismiss(completion: { [weak self] in self?.presentImagePicker() })' in screen
    assert 'attachmentOnly: true' in block(controller, 'func nagramiXPresentAttachmentReplacement(')
    cancel = block(controller, 'func nagramiXDiscardAttachmentReplacement(')
    assert 'state.editMessageState === editState' in cancel and 'mediaReference: nil' in cancel
    assert 'pendingUpdateMessageManager.cancel(messageId: messageId)' in cancel
    stage = block(controller, 'func editMessageMediaWithMessages(')
    assert 'submit: Bool = false' in stage and 'if submit,' in stage
    assert '!attachmentOnly && (captionProvided || !text.isEmpty)' in stage
    assert 'updatedEditMessageState(ChatEditInterfaceMessageState(content: editState.content, mediaReference: mediaReference))' in stage
    assert 'caption: attachmentOnly ? nil : caption' in menu
    from_gallery = block(menu, 'private func sendAttachmentPreparedMediaMessages(')
    assert 'editMessageState === editStateAtSelection' in from_gallery
    assert 'self.editMessageMediaWithMessages(prepared.map { $0.message }' in from_gallery

    submit = block(edit, 'let submitEditedMessage: () -> Void')
    assert 'nagramiXRichEditAttachment(message._asMessage())?.id' in submit
    assert 'nagramiXReplacingAttachment(in: draft, originalID: originalID, with: replacement.media)' in submit
    assert 'media = .update(replacement)' in submit
    assert 'pendingUpdateMessageManager.add(messageId: editMessage.messageId' in submit
    assert 'nagramiXSubmittingAttachmentEdits.insert(editMessage.messageId).inserted' in submit
    assert 'case .applied:' in submit and 'case .failed, .unconfirmed, .interrupted:' in submit
    assert 'let messageMedia = nagramiXDisplayedMessageMedia(message.media, pending: itemAttributes.updatingMedia)' in bubble

    # Compile and execute the real pending-media selector, with bounded UIKit-independent media types.
    helper = block(bubble, 'private func nagramiXDisplayedMessageMedia(')
    code = r'''import Foundation
class EngineRawMedia {
    var id: ObjectIdentifier? { ObjectIdentifier(self) }
}
final class TelegramMediaImage: EngineRawMedia {}
final class TelegramMediaFile: EngineRawMedia {
    enum Kind { case music, document, video, audioFile }
    let kind: Kind
    init(_ kind: Kind) { self.kind = kind }
}
final class Webpage: EngineRawMedia {}
struct MediaReference { let media: EngineRawMedia }
enum EditMedia { case keep, update(MediaReference) }
struct RichPage { let media: [ObjectIdentifier: EngineRawMedia] }
struct RichText { let instantPage: RichPage }
struct ChatUpdatingMessageMedia { let media: EditMedia; let richText: RichText? }
''' + helper + r'''
@main struct ReplacementProbe {
    static func main() {
        let photo = TelegramMediaImage()
        let files = [TelegramMediaFile(.music), TelegramMediaFile(.document), TelegramMediaFile(.video), TelegramMediaFile(.audioFile)]
        let page = Webpage()
        func update(_ media: EngineRawMedia, embedded: Bool = false) -> ChatUpdatingMessageMedia {
            ChatUpdatingMessageMedia(media: .update(MediaReference(media: media)),
                                     richText: embedded ? RichText(instantPage: RichPage(media: [ObjectIdentifier(media): media])) : nil)
        }
        for file in files {
            let replacedPhoto = nagramiXDisplayedMessageMedia([photo, page], pending: update(file))
            precondition(replacedPhoto.count == 2 && replacedPhoto[0] === file && replacedPhoto[1] === page)
            let replacedFile = nagramiXDisplayedMessageMedia([file], pending: update(photo))
            precondition(replacedFile.count == 1 && replacedFile[0] === photo)
            let cancelled = nagramiXDisplayedMessageMedia([photo], pending: nil)
            precondition(cancelled.count == 1 && cancelled[0] === photo)
            let rich = nagramiXDisplayedMessageMedia([photo, page], pending: update(file, embedded: true))
            precondition(rich.count == 1 && rich[0] === page)
            precondition(nagramiXDisplayedMessageMedia([], pending: update(file, embedded: true)).isEmpty)
        }
        precondition(nagramiXDisplayedMessageMedia([photo], pending: ChatUpdatingMessageMedia(media: .keep, richText: nil))[0] === photo)
        precondition(nagramiXDisplayedMessageMedia([], pending: update(page))[0] === page)
        precondition(nagramiXDisplayedMessageMedia([photo], pending: update(page))[0] === photo)
        precondition(nagramiXDisplayedMessageMedia([], pending: update(photo))[0] === photo)
        let copiedPhoto = RichText(instantPage: RichPage(media: [ObjectIdentifier(photo): photo]))
        precondition(nagramiXDisplayedMessageMedia([photo], pending: ChatUpdatingMessageMedia(media: .keep, richText: copiedPhoto)).isEmpty)
        print("25 pending attachment checks")
    }
}
'''
    for result in execute(swiftc, work, 'PendingAttachmentReplacement', code):
        print(result['mode'], result['output'], flush=True)
    subprocess.run([str(swiftc), '-frontend', '-parse', *[str(source / path) for path in checked_plan()['outputs']]], check=True)


def validate_expanded_input(source, editor):
    panel = (source / 'submodules/TelegramUI/Components/Chat/ChatTextInputPanelNode/Sources/ChatTextInputPanelNode.swift').read_text()
    # A multiline caption must expose the same button as a multiline text edit.
    # Build 256 rejected every media edit before even creating this control.
    availability = block(panel, 'private var isExpandInputAvailable: Bool')
    assert 'return self.enableRichTextInput && self.isAIEnabled' in availability
    assert 'editMessageState' not in availability
    button = block(panel, 'if self.isExpandInputAvailable {')
    assert '#selector(self.openExpandedInputButtonPressed)' in button
    assert 'self.interfaceInteraction?.openExpandedInput()' in block(panel, 'private func openExpandedInputButtonPressed()')
    assert 'self.chatDisplayNode.openExpandedInput()' in block(editor, 'openExpandedInput: {')
    controller_node = (source / 'submodules/TelegramUI/Sources/ChatControllerNode.swift').read_text()
    expanded = block(controller_node, 'func openExpandedInput()')
    assert 'fromChatInputContent: textInputPanelNode.inputTextState.content' in expanded
    for action in ('sendMessage: {', 'syncContent: {'):
        assert 'withUpdatedEffectiveInputState(ChatTextInputState(content: content,' in block(expanded, action)


def validate(source, swiftc):
    menu = (source / captions.MENU).read_text()
    chat = (source / 'submodules/TelegramUI/Sources/ChatController.swift').read_text()
    editor = (source / captions.EDIT).read_text()
    validate_expanded_input(source, editor)
    assert 'captionProvided: caption != nil' in menu
    assert 'let resolvedCaption = pickedCaption ?? inputText' in menu
    assert 'guard let draft = nagramiXPickerDraft(edit.inputState, caption: caption)' in chat
    assert 'messages.requestFullRichText(id: messageId)' in editor
    assert 'chatComposerEditRoute(content: draft, isMediaCaption: editsNativeCaption)' in editor
    assert 'strongSelf.presentationInterfaceState.editMessageState?.mediaReference == replacement' in editor
    with tempfile.TemporaryDirectory(prefix='nagramix-13-5-editors-') as name:
        work = Path(name)
        validate_attachment_replacement(source, swiftc, work)
        validate_callbacks(source, swiftc, work)
        validate_identity((source / captions.REQUEST).read_text(), swiftc, work)
        # Only the test host uses the historical wire and editor stubs. The functions
        # handling media IDs, albums, captions and replacements come from the 13.5 checkout.
        host = work / 'fixture-source'
        canonical_projection(host, STAGE)
        validate_roundtrip(source, swiftc, work, host)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
