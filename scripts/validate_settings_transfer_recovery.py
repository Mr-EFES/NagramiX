#!/usr/bin/env python3
"""Check wallpaper retention and durable ringtone undo on the composed 13.5 sources."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from original_video_mode_runtime import SIGNALS, signal_library
from album_editor import stage_plan, verify_stage_outputs
from settings_header_contract import SETTINGS as SETTINGS_LIST, check as check_headers
from validate_local_copy_delivery import run
from validate_quick_format import block

SETTINGS = 'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift'
CONTROLLER = 'submodules/SettingsUI/Sources/NagramiXSettingsTransferController.swift'
HOME = 'submodules/SettingsUI/Sources/NagramiXTransferHome.swift'
GLYPHS = 'submodules/SettingsUI/Sources/NagramiXSettingsGlyph.swift'
THEME = 'submodules/TelegramUIPreferences/Sources/PresentationThemeSettings.swift'
PEERS = 'submodules/TelegramCore/Sources/TelegramEngine/Peers/'
JOURNAL = PEERS + 'NagramiXBackupRingtoneJournal.swift'
WALLPAPER_CORE = 'submodules/TelegramCore/Sources/SyncCore/SyncCore_TelegramWallpaper.swift'
WALLPAPER_GRID = 'submodules/TelegramUI/Components/Settings/WallpaperGridScreen/Sources/ThemeGridControllerNode.swift'
WALLPAPER_GALLERY = 'submodules/TelegramUI/Components/Settings/WallpaperGalleryScreen/Sources/WallpaperGalleryController.swift'


def validate(source, swiftc):
    settings = (source / SETTINGS).read_text()
    controller = (source / CONTROLLER).read_text()
    glyphs = (source / GLYPHS).read_text()
    settings_list = (source / SETTINGS_LIST).read_text()
    theme = (source / THEME).read_text()
    presentation = (source / 'submodules/TelegramPresentationData/Sources/PresentationData.swift').read_text()
    engine = (source / (PEERS + 'TelegramEnginePeers.swift')).read_text()
    sounds = (source / (PEERS + 'NotificationSoundList.swift')).read_text()
    tasks = (source / 'submodules/TelegramCore/Sources/State/AccountTaskManager.swift').read_text()
    check_headers(settings_list)
    entries = block(settings_list, 'private func nagramiXAllSettingsEntries(')
    assert entries.count('.settingsTransfer') == 2
    assert '(transcription.enabled ? [.transcriptionOptions(transcription.provider)] : []) + [' in entries
    assert entries.rstrip().endswith('.settingsTransferHeader, .settingsTransfer,\n    ]\n}')
    assert 'case .settingsTransferHeader, .settingsTransfer: return NagramiXSettingsSection.settingsTransfer.rawValue' in settings_list
    assert 'case .settingsTransferHeader, .settingsTransfer: return .other' in settings_list
    assert 'case .settingsTransferHeader, .privacyHeader' in block(settings_list, 'var isSearchableSetting:')
    assert 'strings.nagramiXLocalized("NagramiX.SettingsTransfer.BackupsHeader")' in block(settings_list, 'func sectionTitle(')
    init_controller = block(controller, '    private init(context: AccountContext, page: Page)')
    assert '\n        self.statusBar.statusBarStyle = presentation.theme.rootController.statusBarStyle.style' in init_controller
    assert '\n            self.statusBar.statusBarStyle = value.theme.rootController.statusBarStyle.style' in init_controller
    assert 'if self.isNodeLoaded { self.rebuild() }' in init_controller
    plan = verify_stage_outputs(source, 'settings-transfer-home')
    assert plan['inputs'] == {CONTROLLER: stage_plan('default-font')['outputs'][CONTROLLER], HOME: None}
    run([swiftc, '-frontend', '-parse', source / CONTROLLER, source / HOME])
    assert 'case .home:\n            title = localized("Title")\n            buildHome()' in block(controller, 'private func rebuild()')
    home = block(controller, 'private func buildHome()')
    assert home.index('home.phones()') < home.index('homeHeading("Latest")') < home.index('homeHeading("BackupActions")')
    assert home.index('home.tile(export: true') < home.index('home.tile(export: false') < home.index('home.notice(')
    assert 'chevron()' not in home and 'folderBadge(' not in home
    assert 'localized(key).uppercased(with: locale)' in block(controller, 'private func homeHeading(')
    assert 'accessibilityTraits.insert(.header)' in block(controller, 'private func homeHeading(')
    assert 'width - 32 < actions.minimumWidth ? .vertical : .horizontal' in block(controller, 'private func updateContentLayout(')
    drawing = (source / HOME).read_text()
    tile = block(drawing, 'func tile(')
    assert 'body.isUserInteractionEnabled = false' in tile and 'for: .touchUpInside' in tile
    assert 'control.isEnabled = enabled' in tile and 'control.accessibilityLabel = title.text' in tile
    assert 'body.bottomAnchor.constraint(equalTo: control.bottomAnchor)' in tile
    assert 'hint.setContentHuggingPriority(UILayoutPriority(249), for: .vertical)' in tile
    assert 'arrow(from: export ? 18 : 42, to: export ? 42 : 18' in drawing
    assert 'if let empty' in block(drawing, 'func latest(')
    assert 'metadataRow("Created", value: date(lastCopy.created))' in home
    assert 'metadataRow("Count", value: number(lastCopy.count))' in home
    assert 'metadataRow("Size", value: bytes(lastCopy.size))' in home
    assert '.uppercased(with: locale)' in block(controller, 'private func group(')
    assert 'accessibilityTraits.insert(.header)' in block(controller, 'private func group(')
    assert 'Font.regular(' in block(controller, 'private func transferFont(')
    assert 'Font.semibold(' in block(controller, 'private func transferFont(')
    assert 'UIFontMetrics(forTextStyle: style).scaledFont' in block(controller, 'private func transferFont(')
    assert 'label.font = transferFont(style)' in block(controller, 'private func label(')
    assert 'adjustsFontForContentSizeCategory = true' in block(controller, 'private func label(')
    assert 'let font = transferFont(.headline)' in block(controller, 'private func action(')
    assert 'attributes.font = font' in block(controller, 'private func action(')
    assert 'NagramiXFontManager.settingsSignal()' in block(presentation, 'public func updatedPresentationData(')
    assert 'UIContentSizeCategory.didChangeNotification' in init_controller
    themed_image = block(glyphs, 'func image(theme:')
    assert 'theme.list.itemPrimaryTextColor' in themed_image
    assert 'background = color.withAlphaComponent(0.10)' in themed_image
    assert 'UIBezierPath(roundedRect:' in themed_image
    folder_image = block(glyphs, 'static func transferFolderImage(')
    assert 'let tip: CGFloat = export ? 31 : 14' in folder_image
    assert 'let tail: CGFloat = export ? 27 : 18' in folder_image
    assert 'CGPoint(x: tip, y: 16)' in folder_image
    assert 'import TelegramPresentationData' in settings.splitlines()
    apply_archive = block(controller, 'private func applyArchive(')
    assert 'Task { [self] in' in apply_archive
    confirmation = block(controller, 'private func confirmImport(')
    assert 'preferredStyle: .alert' in confirmation and 'self.review?.selected == selected' in confirmation
    assert confirmation.index('title: strings.Theme_Context_Apply') < confirmation.index('title: localized("Review.Cancel")')
    assert confirmation.count('style: .default') == 2 and 'self.applyArchive(archive)' in confirmation
    assert 'nagramiXSettingsTransferErrorParagraphs(message)' in confirmation
    assert 'selected.isSubset(of: archive.manifest.available)' in apply_archive
    assert 'self?.confirmImport(archive)' in controller
    assert 'let selected = review?.selected, !selected.isEmpty' in apply_archive
    assert 'store.restore(archive, selected: selected)' in apply_archive
    preview = block(controller, 'private func importPreview(')
    assert '("Preview.Changes", review.changed), ("Preview.Unchanged", review.unchanged)' in preview
    assert 'for section in groupSections' in preview
    assert 'let selectable = review.changed.contains(section)' in preview and 'if selectable {' in preview
    assert 'review.selected == archive.manifest.available && count < total' in preview
    assert 'localized("Review.Excluded")' in preview
    assert 'status.textAlignment = .center' in block(controller, 'private func centeredStatus(')
    assert 'footer.alignment = .center' in controller
    error = block(controller, 'private func showComparisonError(')
    assert 'preferredStyle: .alert' in error and error.count('alert.addAction(') == 1
    assert 'localized("Review.Retry")' in error and 'preview(archive, retry: section)' in error
    assert 'preserving: review' in block(controller, 'private func updateReview(')
    assert 'localized("Review.ChooseFile")' in block(controller, 'private func showError(')
    assert 'config.baseBackgroundColor' in block(controller, 'private func action(')
    assert 'try await store.export(selection, in: directory, created: now)' in block(controller, 'private func saveArchive(')
    assert 'Task.checkCancellation()' in block(settings, '    func export(_ selected:')
    assert 'created: created' in block(settings, '    func export(_ selected:')
    assert 'try Task.checkCancellation()' in block(controller, 'private func withProgress(')
    assert 'try Task.checkCancellation()' in block(controller, 'private func saveArchive(')
    assert 'localized("Review.Saved")' in controller and 'if saved { pendingCopy?.save(' in controller
    saved = verify_stage_outputs(source, 'settings-export-confirmation')
    assert saved['inputs'] == {CONTROLLER: stage_plan('browser')['outputs'][CONTROLLER]}
    picker = block(controller, 'func documentPicker(_ controller:')
    success = block(block(picker, 'if exportDirectory != nil'), 'if !urls.isEmpty')
    assert 'self?.showExportConfirmation()' in block(success, 'afterDismissal(of: controller)')
    assert controller.count('showExportConfirmation()') == 2
    assert 'finishExport(saved: false)' in block(controller, 'func documentPickerWasCancelled(')
    confirmation = block(controller, 'private func showExportConfirmation()')
    assert 'localized("Review.Saved")' in confirmation and 'dismissOnOutsideTap: false' in confirmation
    assert 'NagramiXExportConfirmationText(text: localized("Review.Saved"))' in confirmation
    assert 'contentSideInset: 16.0' in confirmation and 'present(alert, in: .window(.root))' in confirmation
    label = block(controller, 'private struct NagramiXExportConfirmationText:')
    assert 'label.textAlignment = .center' in label and 'label.isAccessibilityElement = true' in label
    assert 'UIFont.preferredFont(forTextStyle: .body)' in label
    assert 'let fits = ceil(width) <= availableSize.width' in label
    assert 'view.numberOfLines = fits ? 1 : 0' in label and 'view.adjustsFontSizeToFitWidth = fits' in label
    assert 'view.minimumScaleFactor = minimum / font.pointSize' in label
    assert 'view.sizeThatFits(' in label and 'width: availableSize.width' in label
    assert confirmation.count('strings.Common_OK') == 1 and 'popViewController(animated: true)' in confirmation
    assert 'UIAlertController(' in block(controller, 'private func notice(')
    assert 'self.review?.toggleSelection(section)' in block(controller, 'private func selectionButton(') and 'self?.toggleComparison(section, sections: sections)' in preview
    assert 'if open {' in preview and 'installComparison(sections[section]' in preview
    assert preview.index('item.addArrangedSubview(toggle)') < preview.index('item.addArrangedSubview(disclosure)')
    assert preview.index('rows.addArrangedSubview(item)') < preview.index('rows.addArrangedSubview(container)')
    disclosure = block(controller, 'private func toggleComparison(')
    assert 'review?.toggleExpanded(section)' in disclosure and 'old.height.constant = 0' in disclosure
    assert 'scrollRectToVisible(target, animated: false)' in disclosure and 'UIAccessibility.isReduceMotionEnabled' in disclosure
    assert 'body.systemLayoutSizeFitting' in block(controller, 'private func resizeComparison(')
    button = block(controller, 'private func action(')
    assert 'UIButton.Configuration.filled()' in button and 'config.cornerStyle = .capsule' in button
    assert 'config.titleAlignment = .center' in button and 'button.isEnabled = enabled' in button
    assert 'footer.addArrangedSubview(button)' in block(controller, 'private func action(')
    export_page = block(controller, 'private func rebuild()').split('case .export:', 1)[1].split('case let .restore', 1)[0]
    assert 'navigationAction(strings.Common_Save) { [weak self] in self?.saveArchive() }' in export_page
    assert 'action(' not in export_page and ' ZIP' not in export_page
    matched = block(preview, 'if review.allMatch {\n            centeredStatus(localized("Preview.Unchanged"))')
    assert 'navigationAction(strings.Common_Done, allowEmpty: true)' in matched
    assert 'popViewController(animated: true)' in matched
    assert 'navigationAction(strings.Theme_Context_Apply) { [weak self] in self?.confirmImport(archive) }' in preview
    assert 'action(' not in preview
    nav_action = block(controller, 'private func navigationAction(')
    assert 'import UIKitRuntimeUtils' in controller
    assert 'UIBarButtonItem(title: title, style: .plain, target: nil, action: nil)' in nav_action
    assert 'item.requiresOwnSection = true' in nav_action
    assert 'item.setCustomAction(run)' in nav_action and 'navigationItem.rightBarButtonItem = item' in nav_action
    assert 'item.isEnabled = !busy && (allowEmpty || !selected.isEmpty)' in nav_action
    nav_title = block(controller, 'private func updateNavigationTitle(')
    assert 'navigationItem.titleView = transferTitleView' in nav_title and 'Font.semibold(17.0)' in nav_title
    assert 'min(measuredWidth, availableSize.width)' in block(controller, 'private final class NagramiXTransferNavigationTitleView:')
    assert 'archiveSummary(created: date(archive.manifest.created), size: bytes(archive.size))' in preview
    summary = block(controller, 'private func archiveSummary(')
    assert 'UIStackView(arrangedSubviews: [created, size])' in summary
    assert '.firstBaseline' in summary and 'value.numberOfLines = 1' in summary
    comparison = block(controller, 'private func comparison(')
    assert 'items.enumerated()' in comparison and 'checked ? "Preview.After" : "Preview.InCopy"' in comparison
    assert 'comparisonValue(item.current' in comparison and 'comparisonValue(item.archived' in comparison
    preview_store = block(settings, '    func preview(_ archive:')
    assert 'NagramiXTransferSection.allCases' in preview_store
    assert 'NagramiXTransferPreferences.differences(' in preview_store
    assert 'if !(await matches(presentation.chatWallpaper, target.active))' in preview_store
    assert '[target.originals, wallpaperOnly, withAppearance]' in preview_store
    assert 'media.matchesPhoto(name, bytes: data)' in preview_store
    assert 'NagramiXTransferReview(available: archive.manifest.available, sections: sections)' in init_controller
    assert 'includeMatches: true' in preview_store and 'items.filter' in preview_store
    assert 'review?.unchanged.contains(section) == true' in block(controller, 'private func installComparison(')
    assert 'if let retry, retry != section { continue }' in preview_store
    assert all(call not in preview_store for call in ('archive.write', 'storeLocal(', '.restore(', '.apply(', '.fetch('))
    assert apply_archive.index('try await store.restore(') < apply_archive.index('await store.preview(archive)') < apply_archive.index('notice(localized("Review.Applied"))')
    restore = block(settings, '    func restore(_ archive:')
    verify_stage_outputs(source, 'settings-undo-postbox')
    undo_state = block(settings, 'fileprivate struct NagramiXUndoState:')
    assert 'let theme: NagramiXUndoPostbox<PresentationThemeSettings>?' in undo_state
    assert 'let appearanceWallpapers: [Int64: NagramiXUndoPostbox<TelegramWallpaperNativeCodable>]?' in undo_state
    assert 'theme: expectedTheme.map { NagramiXUndoPostbox($0) }' in restore
    assert 'NagramiXUndoPostbox(TelegramWallpaperNativeCodable($0))' in restore
    assert 'state.theme?.value' in block(settings, '    private func eligible(')
    assert restore.index('nagramiXSettingsTransferUsesNightTheme(') < restore.index('nagramiXPlaceTransferredWallpaper(')
    assert 'on: native, useNight: useNight, wallpaperOnly: restored == nil' in restore
    assert 'nagramiXSettingsTransferUsesNightTheme(restored.settings.automaticThemeSwitchSetting' in restore
    assert 'return automaticThemeShouldSwitchNow(AutomaticThemeSwitchParameters(settings: settings)' in presentation
    assert 'theme = nagramiXPreserveWallpaperOnAppearanceImport' in restore
    assert home.index('homeHeading("Latest")') < home.index('importHistory(last)')
    assert 'localized("Undo.Before")' in comparison
    undo_confirmation = block(controller, 'private func confirmUndo(')
    assert 'preferredStyle: .alert' in undo_confirmation
    assert undo_confirmation.index('localized("Undo.Return")') < undo_confirmation.index('localized("Review.Cancel")')
    assert 'try await store.undoImport(undo)' in block(controller, 'private func applyUndo(')
    assert 'only: safe' in block(settings, '    func previewUndo(')
    assert 'Set(local.keys).isSubset(of: keys)' in restore and 'selected.isSubset(of: safe)' in restore
    assert restore.index('try await export(selected,') < restore.index('try files.stage(') < restore.index('bindings.requestSetAlternateIconName')
    assert restore.index('NagramiXTransferPreferences.apply(local)') < restore.index('try files.consume(') < restore.index('try files.publish(')
    assert 'nagramiXAbortBackupRingtoneImport(ringtoneBatch), timeoutSeconds: nil' in restore
    assert 'nagramiXBackupRingtoneUndoCompleted(ringtoneBatch)' in restore
    assert 'managedNagramiXBackupRingtoneUndo(postbox:' in tasks
    assert 'journal?.uncommittedFiles' in block(engine, 'public func notificationSoundList()')
    upload = block(engine, 'public func nagramiXUploadBackupRingtone(')
    assert 'upload.startStandalone' in upload and 'return EmptyDisposable' in upload
    commit = block(engine, 'public func nagramiXRestoreGlobalNotificationSettings(')
    assert commit.index('self.account.postbox.transaction') < commit.index('updateGlobalNotificationSettings(transaction:') < commit.index('$0.commit(backupBatch)')
    saved = block(sounds, 'func _internal_uploadNotificationSound(')
    assert saved.index('account.postbox.transaction') < saved.index('$0.record(fileId, batch:') < saved.index('_internal_setCachedNotificationSoundList')
    undo = block(sounds, 'private func nagramiXUndoBackupRingtones(')
    assert 'requestNotificationSoundList(network: network, hash: 0)' in undo
    assert 'unsave: .boolTrue' in undo and '|> mapToSignal { _ in' in undo
    refresh = block(sounds, 'func synchronizeNotificationSoundListOnce(')
    assert refresh.index('_internal_setCachedNotificationSoundList') < refresh.index('return .single(.answered(')
    assert '|> then(refreshQuiet(combineLatest(signals) |> ignoreValues))' in refresh
    refresh_ringtones = block(engine, 'public func nagramiXRefreshSettingsTransferRingtoneList()')
    assert 'requestNotificationSoundList(network: account.network, hash: 0)' in refresh_ringtones
    assert 'guard let list else { return .single(nil) }' in refresh_ringtones
    assert 'journal?.uncommittedFiles' in refresh_ringtones
    snapshot_sounds = block(settings, 'private func snapshotSounds(')
    assert 'context.engine.peers.notificationSoundList()' in snapshot_sounds
    assert 'prepareSoundsForExport(current, cached: cached, files: files)' in snapshot_sounds
    export = block(settings, '    func export(_ selected:')
    assert 'throw NagramiXSettingsExportError(section: section, cause: error)' in export
    assert 'if wallpapers.usesStockPattern { manifest.version = NagramiXTransferManifest.stockWallpaperVersion }' in export
    assert 'exportError.map { sectionTitle($0.section) }' in block(controller, 'private func showError(')
    assert 'message: nagramiXSettingsTransferErrorParagraphs(message)' in block(controller, 'private func showError(')
    choices = block(controller, 'private func choices(')
    assert 'localized("Caption." + section.rawValue)' in choices and 'compactSubtitle: descriptions' in choices
    row = block(controller, 'private func row(')
    assert all(line in row for line in ('if compactSubtitle && !traitCollection.preferredContentSizeCategory.isAccessibilityCategory {', 'caption.numberOfLines = 1',
                                       'caption.adjustsFontSizeToFitWidth = true', 'caption.minimumScaleFactor = 0.15'))
    assert 'traitCollection.preferredContentSizeCategory.isAccessibilityCategory' in row
    assert 'label.numberOfLines = 1' in row and 'label.adjustsFontSizeToFitWidth = true' in row
    assert 'effectiveUserInterfaceLayoutDirection == .rightToLeft ? .left : .right' in row
    assert 'pattern: localized("CopyDatePattern")' in block(controller, 'private func date(')
    assert 'nagramiXSettingsTransferStockWallpaper(id: id, slug: slug, settings: settings)' in block(settings, 'private func restoreWallpaper(')
    validate_date_layout(source, swiftc, controller)
    if sys.platform == 'darwin':
        validate_transfer_uikit(source, swiftc, controller)

    test = (Path(__file__).with_name('tests') / 'NagramiXSettingsTransferRecovery.swift').read_text()
    theme_index = block(theme, 'public func coloredThemeIndex(').replace('public func ', 'private func ', 1)
    wallpaper_import = '\n'.join(block(settings, 'private func ' + name) for name in (
        'nagramiXTransferWallpaperKeys(', 'nagramiXPlaceTransferredWallpaper<', 'nagramiXPreserveWallpaperOnAppearanceImport(',
    ))
    test = test.replace('// WALLPAPER_NATIVE_INDEX', theme_index).replace('// WALLPAPER_IMPORT', wallpaper_import)
    server_test = (Path(__file__).with_name('tests') / 'NagramiXBackupRingtoneServer.swift').read_text()
    server_test = server_test.replace('// RINGTONE_SERVER_UNDO', undo)
    ringtone_list = block(engine, 'public func nagramiXSettingsTransferRingtoneList()')
    server_test = server_test.replace('// RINGTONE_TRANSFER_LIST', ringtone_list + '\n' + refresh_ringtones)
    server_test = server_test.replace('// TRANSFER_SOUND_RESOLUTION', block(sounds, 'public func resolvedNotificationSound(').replace('public func', 'private func', 1))
    sound_export = '\n'.join(block(settings, 'private ' + declaration + '(') for declaration in (
        'func prepareSoundsForExport', 'func prepareRingtoneFiles', 'static func validateSounds', 'static func mapSounds',
    ))
    server_test = server_test.replace('// TRANSFER_SOUND_EXPORT', sound_export)
    server_test = server_test.replace('// TRANSFER_RESOURCE', block(settings, 'private func resource('))
    server_test = server_test.replace('// TRANSFER_CACHED_RESOURCE', block(settings, 'private func cachedResource('))
    server_test = server_test.replace('// TRANSFER_SNAPSHOT_WALLPAPERS', block(settings, 'private func snapshotWallpapers('))
    stock_data = (source / 'submodules/TelegramPresentationData/Sources/DefaultDayPresentationTheme.swift').read_text()
    definitions = '\n'.join(block(settings, name) for name in ('private enum NagramiXTransferWallpaper:',
        'private struct NagramiXTransferWallpapers:', 'private struct NagramiXTransferSounds:', 'private final class NagramiXTransferFiles '))
    definitions += '\n' + block(stock_data, 'public struct BuiltinWallpaperData ')
    definitions += '\n' + block(stock_data, 'public extension BuiltinWallpaperData ').replace(
        block(stock_data, 'static func generate(network:'), '', 1)
    definitions += '\n' + block(settings, 'private func nagramiXSettingsTransferStockWallpaper(')
    definitions += '\n' + block(controller, 'private func nagramiXSettingsTransferErrorParagraphs(')
    server_test = server_test.replace('// TRANSFER_WALLPAPER_DEFINITIONS', definitions)
    server_test = server_test.replace('// TRANSFER_DOWNLOAD_REFERENCE', block(settings, 'private func nagramiXSettingsTransferDownloadReference('))
    signal_operators = '\n'.join(block((source / (SIGNALS + filename)).read_text(), marker) for filename, marker in [
        ('Signal_Meta.swift', 'public func ignoreValues<T, E>'),
        ('Signal_Mapping.swift', 'public func castError<T, E>'),
        ('Signal_Mapping.swift', 'public func mapError<T, E, R>'),
    ])
    signal_source = signal_library(source).split('public func chatMediaSendBoundedCombine<T>', 1)[0]
    with tempfile.TemporaryDirectory(prefix='nagramix-transfer-recovery-') as name:
        work = Path(name)
        for kind, code in [('recovery', test), ('server', signal_source + '\n' + signal_operators + '\n' + server_test)]:
            fixture = work / (kind + '.swift')
            fixture.write_text(code)
            for mode, flags in [('debug', []), ('optimized', ['-O'])]:
                output = work / (kind + '-' + mode)
                archive_sources = [source / 'submodules/SettingsUI/Sources/NagramiXSettingsArchive.swift'] if kind == 'server' else []
                run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                     '-module-cache-path', work / 'module-cache', *flags, source / JOURNAL, *archive_sources, fixture, '-o', output])
                result = run([output])
                print(f"{mode}: {result.stdout.strip()}", flush=True)
        validate_archive(source, swiftc, work)
        validate_wallpaper_grid(source, swiftc, work)


def validate_archive(source, swiftc, work, media=None):
    verify_stage_outputs(source, 'settings-archive-refresh')
    if media is None:
        # The archive test asserts exact bytes. Its media codec inputs are opaque to the ZIP layer.
        media = [work / name for name in ('photo.jpg', 'wallpaper.mov', 'poster.jpg', 'sound.m4a')]
        for index, asset in enumerate(media):
            asset.write_bytes(bytes(range(256)) * (index + 2))
    settings = source / 'submodules/SettingsUI/Sources'
    wallpaper = work / 'NagramiXChatWallpaperSettings.swift'
    storage = (source / 'submodules/NagramiXCore/Sources/NagramiXChatWallpaperSettings.swift').read_text()
    native_root = block(storage, '    private static func root(')
    assert 'fileManager.urls(for: .applicationSupportDirectory, in: .userDomainMask)' in native_root
    # Keep the application-support files inside the fixture directory on every host.
    test_root = '''    private static func root(fileManager: FileManager = .default) -> URL {
        return URL(fileURLWithPath: CommandLine.arguments[5], isDirectory: true)
            .appendingPathComponent("WallpaperStorage", isDirectory: true)
    }'''
    wallpaper.write_text(storage.replace(native_root, test_root, 1))
    controller = (source / CONTROLLER).read_text()
    store = (source / SETTINGS).read_text()
    engine_sounds = (source / 'submodules/TelegramCore/Sources/SyncCore/SyncCore_TelegramPeerNotificationSettings.swift').read_text()
    sound_catalog = engine_sounds.split('private let cloudSoundMapping:', 1)[1].split('public enum CloudSoundBuiltinCategory', 1)[0]
    sound_catalog = ('private let cloudSoundMapping:' + sound_catalog).replace('public ', '')
    test = work / 'TransferArchiveReview.swift'
    test.write_text((Path(__file__).with_name('tests') / 'NagramiXSettingsTransfer.swift').read_text() + '\n' + '\n'.join([
        block(controller, 'enum NagramiXTransferSectionPreview {'),
        block(controller, 'struct NagramiXTransferReview {'),
        block(store, 'private struct NagramiXTransferImportFiles {'),
        block(store, 'private func nagramiXTransferVideoMatches('),
        block(store, 'private func nagramiXTransferComparableSound('),
        sound_catalog,
        block(engine_sounds, 'public enum CloudSoundBuiltinCategory').replace('public ', ''),
        block(engine_sounds, 'public func getCloudLegacySound(').replace('public ', ''),
    ]))
    for mode, flags in [('debug', []), ('optimized', ['-O'])]:
        destination = work / ('archive-' + mode)
        destination.mkdir()
        output = work / ('transfer-' + mode)
        run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors', *flags,
             '-module-cache-path', work / 'module-cache', settings / 'NagramiXSettingsArchive.swift',
             settings / 'NagramiXTransferPreferences.swift', wallpaper, test, '-o', output])
        result = run([output, *media, destination])
        print(f"{mode}: {result.stdout.strip()}", flush=True)


def validate_wallpaper_grid(source, swiftc, work):
    plan = stage_plan('wallpaper-grid-deduplication')
    assert plan['outputs'].keys() == {WALLPAPER_GRID, WALLPAPER_GALLERY}
    for path, digest in plan['outputs'].items():
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
    settings = (source / SETTINGS).read_text()
    grid = (source / WALLPAPER_GRID).read_text()
    gallery = (source / WALLPAPER_GALLERY).read_text()
    assert 'presentationSignal, digests)' in grid
    assert 'themeGridUniqueWallpaperResources([presentation.chatWallpaper, presentation.theme.chat.defaultWallpaper]' in grid
    assert 'selected: presentationData.chatWallpaper' in grid
    assert 'digests: digests' in grid
    assert 'sharedResources.data(resource: resource, attemptSynchronously: true)' in grid
    assert 'accountResources.data(resource: resource, attemptSynchronously: true)' in grid
    assert 'return combineLatest(lookups)\n                |> runOn(digestQueue)' in grid
    assert grid.index('|> deliverOn(digestQueue)') < grid.index('data.flatMap(themeGridWallpaperDigest)')
    assert 'if let settings = wallpaper.settings' in grid
    assert 'wallpaper.isBasicallyEqual(to: defaultWallpaper) && wallpaper.settings == defaultWallpaper.settings' in gallery
    assert '$0.isBasicallyEqual(to: wallpaper) && $0.settings == wallpaper.settings' in gallery

    entry = block(grid, 'struct ThemeGridControllerEntry:')
    restore = block(settings, 'private func restoreWallpaper(')
    restore_photo = restore.split('case let .photo(file, settings):\n', 1)[1].split('case let .pattern(', 1)[0].rstrip()
    fixture = (Path(__file__).with_name('tests') / 'NagramiXWallpaperGridImport.swift').read_text()
    fixture = (fixture.replace('// WALLPAPER_SETTINGS', block((source / WALLPAPER_CORE).read_text(), 'public struct WallpaperSettings:'))
               .replace('// SETTINGS_KEY', block(grid, 'struct ThemeGridWallpaperSettingsKey:'))
               .replace('// ENTRY_ID', block(entry, 'enum StableId:'))
               .replace('// ID_GETTER', block(entry, 'var stableId: StableId'))
               .replace('// ID_FUNCTION', block(entry, 'static func stableId(for '))
               .replace('// GRID_FUNCTIONS', '\n\n'.join(block(grid, marker) for marker in (
                   'private func themeGridWallpaperResource(', 'private func themeGridUniqueWallpaperResources(',
                   'private func themeGridWallpaperDigest(', 'private struct ThemeGridWallpaperContentKey:',
                   'private func themeGridWallpaperEntries(',
               )))
               .replace('// IMPORT_PAYLOAD', '\n\n'.join(block(settings, marker) for marker in (
                   'private enum NagramiXTransferWallpaper:', 'private struct NagramiXTransferWallpapers:',
               )))
               .replace('// IMPORT_FILES', block(settings, 'private struct NagramiXTransferImportFiles'))
               .replace('// IMPORT_COMPARISON', '\n\n'.join(block(settings, marker) for marker in (
                   'private func nagramiXTransferWallpaperMatches(', 'private func nagramiXTransferWallpaperMapMatches(',
               )))
               .replace('// IMPORT_PHOTO_BODY', restore_photo))
    fixture_path = work / 'wallpaper-grid-import.swift'
    fixture_path.write_text(fixture)
    run([swiftc, '-frontend', '-parse', source / WALLPAPER_GRID, source / WALLPAPER_GALLERY])
    archive_path = source / 'submodules/SettingsUI/Sources/NagramiXSettingsArchive.swift'
    if sys.platform == 'darwin':
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path']).stdout.strip()
        run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors', '-typecheck',
             '-sdk', sdk, '-target', 'arm64-apple-ios15.0', '-module-cache-path', work / 'module-cache',
             archive_path, fixture_path])
        print('Repeated settings ZIP import comparison type-checked with iPhoneOS SDK', flush=True)
    for mode, flags in [('debug', []), ('optimized', ['-O'])]:
        destination = work / ('wallpaper-grid-' + mode)
        destination.mkdir()
        binary = work / ('wallpaper-grid-test-' + mode)
        run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
             '-module-cache-path', work / 'module-cache', *flags, archive_path, fixture_path, '-o', binary])
        print(f'{mode}: {run([binary, destination]).stdout.strip()}', flush=True)


def validate_date_layout(source, swiftc, controller):
    plan = stage_plan('settings-transfer-typography')
    preview_plan = stage_plan('settings-import-preview')
    assert preview_plan['inputs'][CONTROLLER] == plan['outputs'][CONTROLLER]
    wallpaper_plan = stage_plan('settings-import-wallpaper-match')
    assert wallpaper_plan['base_tree'] == preview_plan['native_tree']
    assert wallpaper_plan['inputs'][CONTROLLER] == preview_plan['outputs'][CONTROLLER]
    review_plan = stage_plan('settings-import-inline-comparison')
    assert review_plan['inputs'][CONTROLLER] == wallpaper_plan['outputs'][CONTROLLER]
    final_plan = verify_stage_outputs(source, 'settings-transfer-review')
    assert final_plan['inputs'] == review_plan['outputs']
    undo_plan = verify_stage_outputs(source, 'settings-import-undo')
    assert undo_plan['inputs'] == final_plan['outputs']
    shot = verify_stage_outputs(source, 'long-screenshot')
    assert shot['inputs'][CONTROLLER] == undo_plan['outputs'][CONTROLLER]
    navigation = verify_stage_outputs(source, 'settings-transfer-navigation-actions')
    assert navigation['inputs'] == {CONTROLLER: shot['outputs'][CONTROLLER]}
    screenshot_menu = verify_stage_outputs(source, 'long-screenshot-menu-setting')
    assert screenshot_menu['inputs'][CONTROLLER] == navigation['outputs'][CONTROLLER]
    assert 'case "messages.longScreenshot": return strings.nagramiXLocalized("NagramiX.LongScreenshot.Title")' in controller
    assert 'case "contextMenu.showScreenshot": return strings.nagramiXLocalized("NagramiX.LongScreenshot.Menu")' in controller
    catalog = Path(__file__).resolve().parents[1] / 'ios/upstream_13_5/settings-transfer-typography-localization.json'
    assert hashlib.sha256(catalog.read_bytes()).hexdigest() == plan['localization_sha256']
    labels = json.loads(catalog.read_text())
    patterns = labels['NagramiX.SettingsTransfer.CopyDatePattern']
    preview_catalog = catalog.with_name('settings-import-preview-localization.json')
    assert hashlib.sha256(preview_catalog.read_bytes()).hexdigest() == preview_plan['localization_sha256']
    labels.update(json.loads(preview_catalog.read_text()))
    review_catalog = catalog.with_name('settings-transfer-review-localization.json')
    assert hashlib.sha256(review_catalog.read_bytes()).hexdigest() == final_plan['localization_sha256']
    labels.update(json.loads(review_catalog.read_text()))
    undo_catalog = catalog.with_name('settings-import-undo-localization.json')
    assert hashlib.sha256(undo_catalog.read_bytes()).hexdigest() == undo_plan['localization_sha256']
    labels.update(json.loads(undo_catalog.read_text()))
    home_catalog = catalog.with_name('settings-transfer-home-localization.json')
    assert hashlib.sha256(home_catalog.read_bytes()).hexdigest() == stage_plan('settings-transfer-home')['localization_sha256']
    labels.update(json.loads(home_catalog.read_text()))
    prefix = 'NagramiX.SettingsTransfer.Review.'
    assert labels[prefix + 'Retry']['ru'] == 'Повторить сравнение'
    assert labels[prefix + 'Tone']['ru'] == 'Мелодия пока недоступна.\nПроверьте подключение и повторите попытку.'
    assert labels[prefix + 'Excluded']['ru'].replace('{selection}', labels[prefix + 'Selected2']['ru']).replace('{n}', '2') == (
        'Выбрано 2 раздела, остальные не вошли в эту копию.')
    for key, translations in labels.items():
        assert len(translations) == 71
        for code, value in translations.items():
            path = source / f'submodules/NagramiXCore/Resources/{code}.lproj/Localizable.strings'
            line = f'{json.dumps(key, ensure_ascii=False)} = {json.dumps(value, ensure_ascii=False)};'
            assert path.read_text().splitlines().count(line) == 1, (code, key)
    fixture = r'''
@main struct SettingsTransferDateTests {
    static func main() throws {
        let patterns = try JSONDecoder().decode([String: String].self, from: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1])))
        let date = Date(timeIntervalSince1970: 1797660840)
        let utc = TimeZone(secondsFromGMT: 0)!
        for (code, pattern) in patterns {
            let value = nagramiXSettingsTransferDate(date, locale: Locale(identifier: code), pattern: pattern, timeZone: utc)
            precondition(!value.isEmpty && !value.contains(where: \.isNewline), code)
            precondition(value.filter(\.isNumber).count >= 8, code)
        }
        let locale = Locale(identifier: "ru")
        let pattern = patterns["ru"]!
        precondition(nagramiXSettingsTransferDate(date, locale: locale, pattern: pattern, timeZone: utc) == "19 декабря 2026 года в 06:14")
        let moscow = TimeZone(identifier: "Europe/Moscow")!
        precondition(nagramiXSettingsTransferDate(date, locale: locale, pattern: pattern, timeZone: moscow) == "19 декабря 2026 года в 09:14")
        print("Settings transfer date: all 71 locales, Russian full month and time, and time zone conversion passed")
    }
}
'''
    with tempfile.TemporaryDirectory(prefix='nagramix-transfer-date-') as name:
        work = Path(name)
        path = work / 'TransferDate.swift'
        path.write_text('import Foundation\n' + block(controller, 'private func nagramiXSettingsTransferDate(') + '\n' + fixture)
        data = work / 'patterns.json'
        data.write_text(json.dumps(patterns))
        drawing = (source / HOME).read_text()
        home_test = (Path(__file__).with_name('tests') / 'NagramiXTransferHome.swift').read_text()
        home_test = home_test.replace('// BUILD_HOME', block(controller, 'private func buildHome()'))
        home_test = home_test.replace('// MINIMUM_WIDTH', block(drawing, 'static func minimumWidth('))
        home_test = home_test.replace('// ACTION_GAP', next(line for line in drawing.splitlines() if 'static let gap:' in line))
        home_path = work / 'Home.swift'
        home_path.write_text(home_test)
        for mode, flags in [('debug', []), ('optimized', ['-O'])]:
            binary = work / mode
            run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                 '-module-cache-path', work / 'module-cache', *flags, path, '-o', binary])
            print(f'{mode}: {run([binary, data]).stdout.strip()}', flush=True)
            run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors',
                 '-module-cache-path', work / 'module-cache', *flags, home_path, '-o', binary])
            print(f'{mode}: {run([binary, home_catalog]).stdout.strip()}', flush=True)


def validate_transfer_uikit(source, swiftc, controller):
    methods = '\n\n'.join(block(controller, 'private func ' + name + '(') for name in (
        'group', 'card', 'separator', 'transferFont', 'label', 'metadataRow', 'row', 'chevron', 'action', 'archiveSummary', 'resizeComparison',
        'buildHome', 'homeHeading',
    ))
    harness = r'''
import UIKit

private let UIScreenPixel: CGFloat = 1.0 / 3.0
private enum NagramiXTransferSection { static let allCases = Array(0 ..< 7) }
private struct NagramiXSettingsTransferController {
    enum Page { case export }
    let context: Int
    let page: Page
}
private enum Font {
    static func regular(_ size: CGFloat) -> UIFont { .systemFont(ofSize: size) }
    static func semibold(_ size: CGFloat) -> UIFont { .systemFont(ofSize: size, weight: .semibold) }
}

private final class SettingsTransferTypographyProbe: UIViewController {
    struct List {
        let itemBlocksBackgroundColor = UIColor.secondarySystemBackground
        let itemBlocksSeparatorColor = UIColor.separator
        let itemPrimaryTextColor = UIColor.label
        let itemSecondaryTextColor = UIColor.secondaryLabel
        let itemAccentColor = UIColor.systemBlue
        let itemCheckColors = (foregroundColor: UIColor.white, fillColor: UIColor.systemBlue)
        let blocksBackgroundColor = UIColor.systemBackground
    }

    struct ListFontSize { let itemListBaseFontSize: CGFloat = 17 }
    struct Theme { let overallDarkAppearance = true }
    struct Presentation {
        let listsFontSize = ListFontSize()
        let theme = Theme()
    }
    struct Disclosure {
        let container: UIView
        let height: NSLayoutConstraint
    }

    let list = List()
    let presentation = Presentation()
    let locale = Locale(identifier: "ru")
    let content = UIStackView()
    let footer = UIStackView()
    let scroll = UIScrollView()
    let selected: Set<Int> = [0]
    let busy = false
    let context = 0
    struct Store { var lastImport: Int? }
    let store = Store()
    struct Copy { let created: Date; let count: Int; let sectionCount: Int?; let size: Int }
    var lastCopy: Copy?
    var homeActions: (stack: UIStackView, minimumWidth: CGFloat)?
    func date(_ value: Date) -> String { value.description }
    func bytes(_ value: Int) -> String { String(value) }
    func formatted(_ key: String, count: Int) -> String { key }
    func importHistory(_ value: Int) {}
    func push(_ value: NagramiXSettingsTransferController) {}
    func pickArchive() {}
    func localized(_ key: String) -> String { key }
    func number(_ count: Int) -> String { String(count) }
'''
    sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path']).stdout.strip()
    title_protocol = (source / 'submodules/Display/Source/NavigationBarTitleView.swift').read_text()
    title_api = '\n\n'.join(block(title_protocol, marker) for marker in (
        'public protocol NavigationBarTitleView:', 'public extension NavigationBarTitleView {',
    ))
    title_view = block(controller, 'private final class NagramiXTransferNavigationTitleView:')
    with tempfile.TemporaryDirectory(prefix='nagramix-transfer-uikit-') as name:
        work = Path(name)
        path = work / 'TransferTypography.swift'
        path.write_text(harness + methods + '\n}\n\npublic enum ContainedViewLayoutTransition { case immediate }\n'
                        + title_api + '\n\n' + title_view + '\n')
        run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors', '-typecheck',
             '-sdk', sdk, '-target', 'arm64-apple-ios15.0', '-module-cache-path', work / 'module-cache', path, source / HOME])
        print('Settings transfer typography and layout type-checked with iPhoneOS UIKit', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
