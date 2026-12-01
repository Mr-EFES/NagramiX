#!/usr/bin/env python3
"""Exercise the Telegram 13.5 chat editor callback and attachment handoffs."""
import argparse
from pathlib import Path
import tempfile

import validate_attachment_caption_preservation as captions
from validate_attachment_edit_identity import validate_identity
from validate_attachment_edit_roundtrip import STAGE, validate_roundtrip
from validate_release_095_apple_preflight import canonical_projection
from validate_edit_callback_capture import validate_callbacks


def validate(source, swiftc):
    menu = (source / captions.MENU).read_text()
    chat = (source / 'submodules/TelegramUI/Sources/ChatController.swift').read_text()
    editor = (source / captions.EDIT).read_text()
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
