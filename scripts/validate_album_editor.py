#!/usr/bin/env python3
"""Check album previews, native send and the published album edit queue."""
import argparse
import json
from pathlib import Path
import tempfile

from original_video_mode_runtime import SIGNALS, signal_library
from validate_local_copy_delivery import run
from validate_quick_format import block


def validate(source, swiftc):
    picker = source / 'submodules/MediaPickerUI/Sources'
    chat = source / 'submodules/TelegramUI/Sources'
    core = source / 'submodules/TelegramCore/Sources'
    gallery = (picker / 'MediaPickerScreen.swift').read_text()
    preview = (picker / 'MediaPickerSelectedListNode.swift').read_text()
    actions = (picker / 'NagramiXAlbumPreviewActions.swift').read_text()
    editor = (picker / 'NagramiXAlbumEditorController.swift').read_text()
    edit = (chat / 'NagramiXPublishedAlbum.swift').read_text()
    send = block(gallery, 'private func sendAlbum(')
    native_send = block(gallery, 'private func sendThroughChatMediaSend(')
    launch = block(gallery, 'fileprivate func presentAlbumEditor()')
    menu = (chat / 'ChatInterfaceStateContextMenus.swift').read_text()
    assert 'updateDisplayMode(.selected)' in launch and 'NagramiXAlbumEditorController(' not in launch
    assert 'self.selectAlbumPreviewFrame?(identifier) == true' in preview
    assert 'self.layer.borderWidth = selected ? 2.0 : 0.0' in preview
    assert 'selection.move(sourceItem, to: selection.index(of: targetItem))' in preview
    assert 'configuration.selection = .ordered' in actions and 'configuration.selectionLimit = self.limit' in actions
    assert 'assets.count == results.count' in actions
    pick = block(gallery, 'private func pickAlbumPreviewAssets(')
    assert pick.index(r'current.map(\.identifier) == expected.map(\.identifier)') < pick.index('draft.append(additions)')
    assert 'draft.replaceSelected(with: replacement)' in pick and 'self.applyAlbumPreviewAssets(draft.items' in pick
    apply = block(gallery, 'private func applyAlbumPreviewAssets(')
    assert 'selection.replaceSelectedItems(assets)' in apply
    assert 'editing.setCaption(caption, for: replacement.selected)' in apply
    assert 'editing.setSpoiler(editing.spoiler(for: replacement.previous), for: replacement.selected)' in apply
    assert 'editing.setForcedCaption(firstCaption, skipUpdate: true)' in apply
    assert 'self.albumPreviewShuffle?.undoOrder(for: ids)' in gallery
    legacy_editor = block(gallery, 'fileprivate func openSelectedMedia(')
    modern_editor = block(gallery, 'private func openChatMediaGallery(')
    assert 'selectionLimit: 1' in legacy_editor and 'albumEditSelection ?? interaction.selectionState' in legacy_editor
    assert 'if albumEditOnly {\n                    completion()' in legacy_editor
    assert 'isActionButtonDone: albumEditOnly || controller.isActionButtonDone' in modern_editor
    assert 'isCropOnly: isPassport || albumEditOnly' in modern_editor and 'gallery.dismissGallery()' in modern_editor
    modern_thumbnail = (chat.parent / 'Components/ChatMediaEditorScreen/Sources/ChatMediaEditorScreenGallery.swift').read_text()
    thumbnail = block(modern_thumbnail, 'private func composeThumbnailIfNeeded(')
    assert thumbnail.index('pageModel.storeThumbnail(') < thumbnail.index('!self.isInvalidated')
    primary_send = block(gallery, 'fileprivate func send(fromGallery:')
    assert 'let order = self.albumPreviewSendOrder' in primary_send
    assert 'guard self.currentDisplayMode == .selected, let assets = self.controller?.albumAssets()' in gallery
    assert r'self.albumAssets().map({ order.matches($0.map(\.uniqueIdentifier)) }) != true' in gallery
    assert 'self.sendAlbum(order: order, silently: silently, scheduleTime: scheduleTime, animated: animated, parameters: parameters, completion: completion)' in primary_send
    assert 'self.wallpaper.update(wallpaper: self.presentationData.chatWallpaper' in editor
    assert 'videoPoster.show(NagramiXChatWallpaperSettings.configuration().visibleVideo)' in editor
    assert '.lightContent : .darkContent' in editor
    assert 'usesGlobalVideoWallpaper: self.nagramiXUsesGlobalVideoWallpaper' in edit
    assert 'picker.overrideUserInterfaceStyle = owner.overrideUserInterfaceStyle' in actions
    mosaic = block(editor, 'private func updateMosaic()')
    assert 'let items = self.items.map' in mosaic
    assert 'self.draft.replacements[item.id].map { item.replacingMedia(with: $0) } ?? item' in mosaic
    assert 'chatMessageBubbleMosaicLayout(' in mosaic and 'zip(items, layout)' in mosaic
    assert 'frame.highlight(selected: selected, staged: staged, saved: saved, failed: failed' in editor
    assert '!self.draft.isReviewing && self.draft.canReplace(id)' in editor
    album_action = block(editor, '@objc private func pickSelectedFrame()')
    assert '!self.draft.isReviewing, self.draft.canReplace(slot)' in album_action
    assert 'allowedTypes: [.image, .video], limit: 1' in album_action
    assert 'self.draft.replace(slot, with: asset)' in album_action
    assert 'self.draft.cancelGuide()' in album_action
    assert 'self.draft.startGuide()' in block(editor, '@objc private func replaceAll()')
    assert 'self.draft.resumeEditing()' in block(editor, '@objc private func goBack()')
    assert 'self.draft.showPreview()' in block(editor, '@objc private func showPreview()')
    assert 'self.saveButton.addTarget(self, action: #selector(self.saveChanges)' in editor
    assert 'self.draft.failedIds.isEmpty ? strings.nagramiXLocalized("NagramiX.AlbumEditor.SaveAll") : strings.ChatImportActivity_Retry' in editor
    save = block(editor, '@objc private func saveChanges()')
    assert 'guard !self.isPicking, !self.isSubmitting, self.draft.isReviewing' in save
    assert 'let edits = self.draft.pendingIds.compactMap' in save
    assert 'nagramiXSaveAlbumFrames(edits, submit: self.submit)' in save
    assert 'self.draft.recordResult(for: result.id, saved: result.saved)' in save
    assert 'if self.draft.pendingIds.isEmpty {' in save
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
    schema = (core.parents[1] / 'TelegramApi/swift_scheme.tl').read_text().splitlines()
    edit_rpc = next(line for line in schema if line.startswith('messages.editMessage#'))
    send_rpc = next(line for line in schema if line.startswith('messages.sendMultiMedia#'))
    assert ' id:int ' in edit_rpc and 'media:flags.14?InputMedia' in edit_rpc
    assert 'multi_media:Vector<InputSingleMedia>' in send_rpc
    assert all('grouped_id:' not in line for line in (edit_rpc, send_rpc))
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
    port = Path(__file__).resolve().parents[1] / 'ios/upstream_13_5'
    labels = json.loads((port / 'album-editor-localization.json').read_text())
    labels.update(json.loads((port / 'album-inline-preview-localization.json').read_text()))
    labels.update(json.loads((port / 'published-album-preview-localization.json').read_text()))
    labels.update(json.loads((port / 'published-album-batch-localization.json').read_text()))
    for key, values in labels.items():
        assert any(key in text for text in (gallery, editor, menu, preview, actions))
        for language, value in values.items():
            strings = source / f'submodules/NagramiXCore/Resources/{language}.lproj/Localizable.strings'
            assert f'{json.dumps(key)} = {json.dumps(value, ensure_ascii=False)};' in strings.read_text()
    with tempfile.TemporaryDirectory(prefix='nagramix-album-editor-') as name:
        work = Path(name)
        signals = signal_library(source).split('public func chatMediaSendBoundedCombine<T>', 1)[0]
        deferred = block((source / (SIGNALS + 'Signal_Meta.swift')).read_text(), 'public func deferred<T, E>(')
        batch = work / 'PublishedAlbumBatch.swift'
        batch.write_text(signals + '\n' + deferred + '\n' + block(editor, 'func nagramiXSaveAlbumFrames<Asset>('))
        for mode, flags in [('debug', []), ('optimized', ['-O'])]:
            binary = work / mode
            run([str(swiftc), '-swift-version', '5', '-warnings-as-errors', *flags, '-module-cache-path', str(work / 'cache'),
                 str(picker / 'NagramiXAlbumDraft.swift'),
                 str(chat.parent / 'Components/ChatMediaSend/Sources/ChatMediaSendPlan.swift'),
                 str(batch),
                 str(Path(__file__).with_name('tests') / 'NagramiXAlbumEditor.swift'), '-o', str(binary)])
            print(f'{mode}: {run([str(binary)]).stdout.strip()}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--swiftc', default='swiftc')
    arguments = parser.parse_args()
    validate(arguments.source, arguments.swiftc)
