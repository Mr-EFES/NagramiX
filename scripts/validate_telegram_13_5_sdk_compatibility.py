#!/usr/bin/env python3
"""Exercise audio, transcription, and report boundaries used in the Apple SDK build."""

import argparse
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute
from local_copy_delivery_runtime import fixture as copy_delivery_fixture, policy_fixture
from validate_quick_format import block
from validate_author_selection_transition import check_transitions


def settings_account_test(source):
    interfaces = (source / 'submodules/AccountContext/Sources/ChatController.swift').read_text()
    assert 'openAddAccount' not in block(interfaces, 'public protocol PeerInfoScreen:')
    settings_tab = block(interfaces, 'public protocol SettingsTabScreen:')
    requirement = next(line for line in settings_tab.splitlines() if 'func openAddAccount(' in line)
    screens = source / 'submodules/TelegramUI/Components/PeerInfo'
    legacy = (screens / 'PeerInfoScreen/Sources/PeerInfoScreen.swift').read_text()
    modern = (screens / 'ProfileScreen/Sources/Settings/SettingsScreen.swift').read_text()
    search = (source / 'submodules/SettingsUI/Sources/Search/SettingsSearchableItems.swift').read_text()
    entry = block(search, 'if canAddAccount {')
    routing = block(entry, 'if let settingsScreen = rootController.getSettingsController()')
    test = (Path(__file__).with_name('tests') / 'NagramiXSettingsAccountRoute.swift').read_text()
    return (test.replace('// SETTINGS_REQUIREMENT', requirement)
            .replace('// LEGACY_HANDLER', block(legacy, 'public func openAddAccount()'))
            .replace('// MODERN_HANDLER', block(modern, 'public func openAddAccount()'))
            .replace('// SEARCH_ROUTE', routing))


def call_settings_and_history_test(source):
    ui = source / 'submodules/TelegramUI/Sources'
    launch = (ui / 'AppDelegate.swift').read_text()
    migration = block(launch, 'callListSettings.set(accountManager.transaction')
    assert 'transaction.updateSharedData(callListSettingsKey' in migration
    after_transaction = launch[launch.index(migration) + len(migration):].lstrip()
    assert after_transaction.startswith('|> mapToSignal { _ in')
    observation = block(after_transaction, '|> mapToSignal { _ in')
    screen = (ui / 'Chat/NagramiXEditHistoryController.swift').read_text()
    cell = block(screen, 'func tableView(_ tableView: UITableView, cellForRowAt')
    share = block(cell, 'share: { [weak self]').removeprefix('share: ')
    assert 'self.broadcastRevision?([nagramiXEditHistorySnapshot(message: self.message, revision: revision)])' in cell
    assert 'broadcast: (([EngineRawMessage]) -> Void)?' in screen
    menu = (ui / 'ChatInterfaceStateContextMenus.swift').read_text()
    assert 'broadcast: interfaceInteraction.copyMessagesWithoutSource), nil)' in menu
    assert 'let canExportHistory = !isCopyProtected && !message.isCopyProtected() && !message.containsSecretMedia && message.id.peerId.namespace != Namespaces.Peer.SecretChat && !message.media.contains(where: { $0 is TelegramMediaPaidContent })' in menu
    def signature(path, marker):
        return next(line.strip() for line in (source / path).read_text().splitlines() if marker in line)
    kit = 'submodules/SSignalKit/SwiftSignalKit/Source/'
    fixture = (Path(__file__).with_name('tests') / 'NagramiXCallSettingsAndHistory.swift').read_text()
    for placeholder, text in {
        'MAP_SIGNATURE': signature(kit + 'Signal_Mapping.swift', 'public func map<T,').replace('public ', 'private ', 1),
        'FLATTEN_SIGNATURE': signature(kit + 'Signal_Meta.swift', 'public func mapToSignal<T,').replace('public ', 'private ', 1),
        'SHARE_SIGNATURE': signature('submodules/AccountContext/Sources/AccountContext.swift', 'func presentExternalShare(') + ' {',
        'BROADCAST_PROPERTY': signature('submodules/ChatPresentationInterfaceState/Sources/ChatPanelInterfaceInteraction.swift',
                                        'public let copyMessagesWithoutSource:').removeprefix('public '),
        'SHARE_ACTION': share, 'OBSERVE_SETTINGS': observation,
    }.items():
        fixture = fixture.replace('// ' + placeholder, text)
    return fixture


def validate(source, swiftc):
    from validate_telegram_13_5_postbox_single_value import validate as validate_postbox_single_value
    validate_postbox_single_value(source, Path(swiftc))
    from validate_telegram_13_5_session_platform import validate as validate_session_platform
    validate_session_platform(source, Path(swiftc))
    check_transitions(source, swiftc, shared_menu=True, archived_menu=True)
    contacts = (source / 'submodules/ContactListUI/Sources/ContactsControllerNode.swift').read_text()
    navigation = block(contacts, 'func updateNavigationBar(layout:')
    assert 'self.controller?.isTab' not in navigation
    assert 'contactsNavigationButtons(mode: self.controller?.mode ?? .tab,' in navigation
    audio = (source / 'submodules/TelegramAudio/Sources/ManagedAudioSession.swift').read_text()
    setup = block(audio, 'private func setup(type: ManagedAudioSessionType,')
    assert 'nagramiXRestoringMixedPlayback' not in setup
    assert 'let session = AVAudioSession.sharedInstance()\n                switch type {' in setup
    transcription = (source / 'submodules/TelegramCore/Sources/TelegramEngine/Messages/Transcription.swift').read_text()
    transcribe = block(transcription, 'public extension TelegramEngine.Messages {')
    start = transcribe.index('let description = error.errorDescription')
    end = transcribe.index('return .single(.failure(.network))', start) + len('return .single(.failure(.network))')
    fixture = (Path(__file__).with_name('tests') / 'NagramiXSDKCompatibility.swift').read_text()
    program = fixture.replace('// APPLY_AUDIO', block(setup, 'switch type {'))
    program = program.replace('// TRANSCRIPTION_ERROR', transcribe[start:end])

    runtime = (source / 'submodules/NagramiXTranscription/Sources/Runtime.swift').read_text()
    if 'private static func identity(_ file: TelegramMediaFile, message: EngineRawMessage)' in runtime:
        assert 'Self.identity(file, message: current) == resource' in runtime
        assert 'let prefix = nagramiXIsTemporaryMessage(message) ? "temporary:" : "file:"' in runtime
        assert 'Self.identity(file)' not in runtime
    else:
        assert 'private static func identity(_ file: TelegramMediaFile)' in runtime
        assert 'Self.identity(file) == resource' in runtime and 'Self.identity(file, message:' not in runtime

    camera = (source / 'submodules/TelegramUI/Components/VideoMessageCameraScreen/Sources/VideoMessageCameraScreen.swift').read_text()
    for path in ('func addCaptureResult(', 'func restoreRecordedSegments()'):
        assert 'self.nagramiXPrepareRecordedPreview(controller)' in block(camera, path)
    preview = block(camera, 'private func nagramiXPrepareRecordedPreview(')
    assert 'nagramiXRecordingComposition(with: self.results)' in preview
    assert 'self.nagramiXCompletedRevision == revision' in preview

    report = (source / 'submodules/CrashReporting/Sources/CrashReport.swift').read_text()
    reports_ui = (source / 'submodules/DebugSettingsUI/Sources/CrashReportsController.swift').read_text()
    report_send = block(reports_ui, 'private func checkBlockedAndEnqueue(')
    assert '.FileName(fileName: crashReportArchiveFileName(report))' in report_send
    report_fixture = (Path(__file__).with_name('tests') / 'NagramiXCrashExport.swift').read_text()
    archive_functions = '\n\n'.join(block(reports_ui, marker) for marker in (
        'private func crashReportArchiveFileName(', 'private func crashReportArchive(',
    ))
    report_test = report + '\n' + report_fixture.replace('// CRASH_ARCHIVE', archive_functions)
    components = source / 'submodules/TelegramUI/Components'
    story = (components / 'Stories/StoryContainerScreen/Sources/StoryContent.swift').read_text()
    file_node = (components / 'Chat/ChatMessageInteractiveFileNode/Sources/ChatMessageInteractiveFileNode.swift').read_text()
    transcribe_file = block(file_node, 'private func transcribe()')
    guard = block(transcribe_file, 'guard let arguments = self.arguments,')
    assert 'arguments.controllerInteraction.displayUndo(' in transcribe_file
    assert 'if error != .cancelled { self.arguments?.controllerInteraction.displayUndo(' in transcribe_file
    story_requirement = next(line for line in block(story, 'public protocol StoryContentContext:').splitlines() if 'nagramiXAnonymousViewing' in line)
    test = (Path(__file__).with_name('tests') / 'NagramiXStoryFileCompatibility.swift').read_text()
    test = test.replace('// STORY_REQUIREMENT', story_requirement)
    test = test.replace('// STORY_DEFAULT', block(story, 'public extension StoryContentContext {'))
    test = test.replace('// TRANSCRIBE_GUARD', guard)
    with tempfile.TemporaryDirectory(prefix='nagramix-sdk-compatibility-') as name:
        ordinary_copy_checks = [
            ('OrdinaryCopyDelivery', copy_delivery_fixture(source)),
            ('OrdinaryCopyPolicy', policy_fixture(source, ordinary_only=True)),
        ]
        for fixture_name, code in ordinary_copy_checks:
            for result in execute(swiftc, Path(name), fixture_name, code):
                print(result['mode'], result['output'])
        for result in execute(swiftc, Path(name), 'SDKCompatibility', program):
            print(result['mode'], result['output'])
        for result in execute(swiftc, Path(name), 'CrashExport', report_test):
            print(result['mode'], result['output'])
        for result in execute(swiftc, Path(name), 'StoryFileCompatibility', test):
            print(result['mode'], result['output'])
        for result in execute(swiftc, Path(name), 'CallSettingsAndHistory', call_settings_and_history_test(source)):
            print(result['mode'], result['output'])
        for result in execute(swiftc, Path(name), 'SettingsAccountRoute', settings_account_test(source)):
            print(result['mode'], result['output'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
