#!/usr/bin/env python3
"""Exercise the Telegram 13.5 chat editor callback and attachment handoffs."""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile
import subprocess

from article_media_delivery import validate as validate_article
from album_editor import previous_bytes as before_album, verify_stage_outputs
import validate_attachment_caption_preservation as captions
from validate_attachment_edit_identity import validate_identity
from validate_attachment_edit_roundtrip import STAGE, validate_roundtrip
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_edit_callback_capture import validate_callbacks
from validate_local_copy_delivery import execute
from retained_audio_on_device import peel_stages
from unified_attachment_replacement import (ACCESSORY_PANEL, PICKER_DRAFT_PATCH, PICKER_MENU,
                                            checked_controller_plan, checked_picker_draft_plan, checked_plan)


UI = 'submodules/TelegramUI/'


def check_accessory_controller_api(source, swiftc, work, panel, expanded, controller):
    plan = checked_controller_plan(checked_plan())
    assert hashlib.sha256((source / ACCESSORY_PANEL).read_bytes()).hexdigest() == plan['outputs'][ACCESSORY_PANEL]
    contract = (source / 'submodules/AccountContext/Sources/ChatController.swift').read_text()
    interface = (source / 'submodules/ChatPresentationInterfaceState/Sources/ChatPanelInterfaceInteraction.swift').read_text()
    node = (source / (UI + 'Sources/ChatControllerNode.swift')).read_text()
    assert 'private weak var controller: ChatControllerImpl?' in node
    assert 'var presentationInterfaceState: ChatPresentationInterfaceState' in controller
    assert 'public final class ChatControllerImpl: TelegramBaseController, ChatController,' in controller
    declaration = next(line.strip() for line in contract.splitlines() if line.startswith('public protocol ChatController:'))
    assert all(member not in block(contract, declaration) for member in ('nagramiXPresentAttachmentReplacement', 'nagramiXDiscardAttachmentReplacement', 'var presentationInterfaceState:'))
    composer_call, = (line.strip().removeprefix('if let panel = ').removesuffix(' {') for line in panel.splitlines()
                      if 'if let panel = nagramiXEditAccessoryPanel(' in line)
    expanded_call, = (line.strip().removeprefix('guard let panel = ').removesuffix(' else { return nil }')
                      for line in expanded.splitlines() if 'guard let panel = nagramiXEditAccessoryPanel(' in line)
    members = [next(line.strip() for line in interface.splitlines() if f'public let {name}:' in line)
               for name in ('chatController', 'navigateToMessage', 'setupEditMessage')]
    replacements = {
        'CHAT_PROTOCOL': declaration + '}',
        'INTERACTION_MEMBERS': '\n    '.join(line.removeprefix('public ') for line in members),
        'PRESENT_HEADER': block(controller, 'func nagramiXPresentAttachmentReplacement(').split(' {', 1)[0],
        'DISCARD_HEADER': block(controller, 'func nagramiXDiscardAttachmentReplacement(').split(' {', 1)[0],
        'ACCESSORY': block(panel, 'func nagramiXEditAccessoryPanel('),
        'COMPOSER_CALL': 'return ' + composer_call,
        'EXPANDED_CALL': 'return ' + expanded_call,
    }
    code = (Path(__file__).with_name('tests') / 'NagramiXEditAccessoryController.swift').read_text()
    for key, value in replacements.items():
        code = code.replace('// ' + key, value)
    for result in execute(swiftc, work, 'EditAccessoryController', code):
        print(result['mode'], result['output'], flush=True)
    old = work / 'EditAccessoryController279.swift'
    old.write_text(code.replace('controller: ChatControllerImpl?, interfaceInteraction:', 'controller: ChatController?, interfaceInteraction:')
                   .replace('chatController() as? ChatControllerImpl', 'chatController() as? ChatController'))
    rejected = subprocess.run([str(swiftc), '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                               '-module-cache-path', str(work / 'cache'), '-typecheck', str(old)], capture_output=True, text=True)
    assert rejected.returncode != 0, 'The original №279 protocol boundary unexpectedly compiled'
    assert all(f"has no member '{member}'" in rejected.stderr for member in ('nagramiXPresentAttachmentReplacement', 'presentationInterfaceState')), rejected.stderr
    print('Original №279 diagnostics reproduced for both members of ChatController', flush=True)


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

    check_accessory_controller_api(source, swiftc, work, panel, expanded, controller)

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


def validate_picker_caption_draft(source, swiftc, work):
    plan = checked_picker_draft_plan()
    verify_stage_outputs(source, 'screen-recording')
    final = (source / PICKER_MENU).read_bytes()
    current = before_album(source, PICKER_MENU, final)
    assert hashlib.sha256(current).hexdigest() == plan['outputs'][PICKER_MENU]
    node = (source / (UI + 'Sources/ChatControllerNode.swift')).read_text()
    panel = (source / (UI + 'Components/Chat/ChatTextInputPanelNode/Sources/ChatTextInputPanelNode.swift')).read_text()
    assert 'private(set) var textInputPanelNode: ChatTextInputPanelNode?' in node
    assert 'public var inputTextState: ChatTextInputState' in panel
    env = dict(os.environ, GIT_INDEX_FILE=str(work / 'picker-draft-index'))
    blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=current, cwd=source).decode().strip()
    subprocess.run(['git', 'update-index', '--add', '--cacheinfo', '100644', blob, PICKER_MENU], cwd=source, env=env, check=True)
    previous = peel_stages(source, env, [PICKER_MENU], [(plan, PICKER_DRAFT_PATCH)])[PICKER_MENU]

    def caption_map(data):
        text = block(data.decode(), 'private func sendAttachmentPreparedMediaMessages(')
        return block(text, 'let prepared = selection |> map').split('map ', 1)[1]

    assert caption_map(final) == caption_map(current)
    fixture = (Path(__file__).with_name('tests') / 'NagramiXPickerCaptionDraft.swift').read_text()
    code = fixture.replace('/* PREVIOUS CAPTION MAP */', caption_map(previous)).replace('/* FIXED CAPTION MAP */', caption_map(final))
    for result in execute(swiftc, work, 'PickerCaptionDraft', code):
        print(result['mode'], result['output'], flush=True)


def validate_rich_edit_acknowledgment(source, swiftc, work):
    request_path = source / captions.REQUEST
    request = request_path.read_text()
    confirmation = block(request, 'func richEditConfirmation(')
    assert 'richConfirmation.attachments' in request
    assert 'toRichText.instantPage.isComplete, richConfirmation.document' in request
    assert 'if !confirmation.rich { return confirmFullEdit(requiresExactContent: false) }' in request
    assert 'if let richText, !richText.instantPage.rawMedia.isEmpty { return confirmFullEdit(requiresExactContent: true) }' in request
    assert 'requiresExactContent ? confirmation.document : confirmation.attachments' in request

    editor = (source / captions.EDIT).read_text()
    node = (source / (UI + 'Sources/ChatControllerNode.swift')).read_text()
    controller = (source / (UI + 'Sources/ChatController.swift')).read_text()
    context_menu = (source / (UI + 'Sources/ChatInterfaceStateContextMenus.swift')).read_text()
    assert 'self.sendCurrentMessage(sendWithoutFormatting: sendWithoutFormatting)' in block(node, 'func openExpandedInput()')
    assert 'self.interfaceInteraction?.editMessage()' in block(node, 'if let _ = effectivePresentationInterfaceState.interfaceState.editMessage,')
    assert 'interfaceInteraction.setupEditMessage(message.id' in block(controller, 'controllerInteraction.nagramiXEditMessageOnDoubleTap =')
    assert 'interfaceInteraction.setupEditMessage(messages[0].id' in context_menu
    assert 'case .applied:\n                                                closeEdit()' in editor

    fixture = (Path(__file__).with_name('tests') / 'NagramiXRichEditAcknowledgment.swift').read_text()
    code = fixture.replace('// RICH_EDIT_CONFIRMATION', confirmation)
    for result in execute(swiftc, work, 'RichEditAcknowledgment', code):
        print(result['mode'], result['output'], flush=True)
    subprocess.run([str(swiftc), '-frontend', '-parse', str(request_path)], check=True)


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
        validate_picker_caption_draft(source, swiftc, work)
        validate_callbacks(source, swiftc, work)
        validate_identity((source / captions.REQUEST).read_text(), swiftc, work)
        validate_rich_edit_acknowledgment(source, swiftc, work)
        # Only the test host uses the historical wire and editor stubs. The functions
        # handling media IDs, albums, captions and replacements come from the 13.5 checkout.
        host = work / 'fixture-source'
        canonical_projection(host, STAGE)
        validate_roundtrip(source, swiftc, work, host)
        validate_article(source, swiftc, work)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
