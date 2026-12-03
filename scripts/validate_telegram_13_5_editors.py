#!/usr/bin/env python3
"""Exercise the Telegram 13.5 chat editor callback and attachment handoffs."""
import argparse
from pathlib import Path
import tempfile

import validate_attachment_caption_preservation as captions
from validate_attachment_edit_identity import validate_identity
from validate_attachment_edit_roundtrip import STAGE, validate_roundtrip
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_edit_callback_capture import validate_callbacks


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
