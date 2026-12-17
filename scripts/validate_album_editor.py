#!/usr/bin/env python3
"""Check the album editor and its native send and single-message edit entry points."""
import argparse
import json
from pathlib import Path
import tempfile

from validate_local_copy_delivery import run
from validate_quick_format import block


def validate(source, swiftc):
    picker = source / 'submodules/MediaPickerUI/Sources'
    chat = source / 'submodules/TelegramUI/Sources'
    core = source / 'submodules/TelegramCore/Sources'
    gallery = (picker / 'MediaPickerScreen.swift').read_text()
    editor = (picker / 'NagramiXAlbumEditorController.swift').read_text()
    edit = (chat / 'NagramiXPublishedAlbum.swift').read_text()
    send = block(gallery, 'fileprivate func sendAlbum(')
    native_send = block(gallery, 'private func sendThroughChatMediaSend(')
    launch = block(gallery, 'fileprivate func presentAlbumEditor()')
    menu = (chat / 'ChatInterfaceStateContextMenus.swift').read_text()
    assert 'beginInteractiveMovementForItem' in editor and 'self.draft.move(' in editor
    assert 'private var isPreview = false' in editor and 'self.submit(self.draft.items, self.replacement, self)' in editor
    assert 'item.id == self.replacement?.0' in editor and '.layer.borderWidth = selected ? 2.0' in editor
    assert 'addTarget(self, action: #selector(self.openAlbumEditor)' in gallery
    assert 'selection.replaceSelectedItems(ordered)' in launch
    assert launch.count('sendAlbum(order: sendOrder') == 2 and r'NagramiXAlbumSendOrder(ids: items.map(\.id))' in launch
    assert 'editor.setSubmitting(true)' in launch and 'self.replacement == nil' in editor
    assert 'nagramiXCompleteMediaAlbum(messages, count: count)' in send and r'order.matches(messages.map(\.uniqueId))' in send
    assert 'order.matches(assets.map { $0.uniqueIdentifier })' in send
    assert r'albumOrder.matches(outcome.messages.map(\.uniqueId))' in native_send
    assert 'nagramiXCompleteMediaAlbum(outcome.messages, count: albumOrder.ids.count)' in native_send
    assert 'nagramiXOpenPublishedAlbum(messageId: message.id)' in menu
    replacement = block(edit, 'private func nagramiXSaveAlbumReplacement(')
    assert 'guard let item = TGMediaAsset(phAsset: asset) else {' in replacement
    assert replacement.index('let editing = TGMediaEditingContext()') < replacement.index('editingContext: editing')
    assert 'nagramiXPublishedAlbum(containing: target.id)' in edit and 'canEditMessage(context:' in edit
    assert edit.count('.requestEditMessage(') == 1 and 'messageId: selectedId, text: message.text, media: .update(replacement)' in edit
    assert all(value in edit for value in ('TextEntitiesMessageAttribute', 'message.webpagePreviewAttribute', 'InvertMediaMessageAttribute', 'hasMediaSpoiler:'))
    assert 'deleteMessages' not in edit and 'enqueueMessages' not in edit
    request = (core / 'PendingMessages/RequestEditMessage.swift').read_text()
    assert 'attributes.append(MediaSpoilerMessageAttribute())' in request
    edit_wrapper = block(request, '\nfunc requestEditMessage(accountPeerId:')
    internal_calls = [line for line in edit_wrapper.splitlines() if 'return requestEditMessageInternal(' in line]
    assert len(internal_calls) == 2
    for line, force_reupload in zip(internal_calls, ('false', 'true')):
        assert f'hasMediaSpoiler: hasMediaSpoiler, forceReupload: {force_reupload})' in line
    selection = (source / 'submodules/LegacyComponents/Sources/TGMediaSelectionContext.m').read_text()
    replace = block(selection, '- (bool)replaceSelectedItems:')
    assert replace.index('return false;') < replace.index('_selectedIdentifiers = identifiers;') < replace.index('_pipe.sink')
    labels = json.loads((Path(__file__).resolve().parents[1] / 'ios/upstream_13_5/album-editor-localization.json').read_text())
    for key, values in labels.items():
        assert key in gallery + editor + menu
        for language, value in values.items():
            strings = source / f'submodules/NagramiXCore/Resources/{language}.lproj/Localizable.strings'
            assert f'{json.dumps(key)} = {json.dumps(value, ensure_ascii=False)};' in strings.read_text()
    with tempfile.TemporaryDirectory(prefix='nagramix-album-editor-') as name:
        work = Path(name)
        for mode, flags in [('debug', []), ('optimized', ['-O'])]:
            binary = work / mode
            run([str(swiftc), '-swift-version', '5', '-warnings-as-errors', *flags, '-module-cache-path', str(work / 'cache'),
                 str(picker / 'NagramiXAlbumDraft.swift'),
                 str(chat.parent / 'Components/ChatMediaSend/Sources/ChatMediaSendPlan.swift'),
                 str(Path(__file__).with_name('tests') / 'NagramiXAlbumEditor.swift'), '-o', str(binary)])
            run([str(binary)])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--swiftc', default='swiftc')
    arguments = parser.parse_args()
    validate(arguments.source, arguments.swiftc)
