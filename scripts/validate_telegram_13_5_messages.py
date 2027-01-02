#!/usr/bin/env python3
"""Check message features against the native Telegram 13.5 interfaces.

The send fixtures execute the exact production helpers against serialized IO
adapters. The archive fixture uses the real records, codecs and mutation bodies.
UIKit navigation and physical-device acceptance remain separate checks.
"""
import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path
import tempfile
import zlib

import temporary_expiration_semantics_runtime as expiry
import validate_temporary_interaction_archive as archive_tests
import validate_temporary_interaction_send as send_tests
from validate_local_copy_delivery import execute, run
from validate_quick_format import block
from validate_pip_gallery_placeholder import CORE_GRAPHICS_IMPORT
from validate_telegram_13_5_consume_operation import validate as validate_consume_operation
from validate_telegram_13_5_chat_messages import validate as validate_chat_messages
from chat_interaction_arguments import reverse_arguments
from validate_telegram_13_5_interaction_arguments import validate as validate_interaction_arguments
from full_244_parity import source_contract as parity_source_contract, reverse_parity
from validate_telegram_13_5_full_parity import validate as validate_full_parity
from avatar_preview_v2 import previous_sources as before_avatar_sources, reverse_avatar
from validate_telegram_13_5_avatar_preview import validate as validate_avatar_preview
from deleted_media_interactions import previous_sources as before_deleted_sources, reverse_deleted
from validate_telegram_13_5_deleted_media import validate as validate_deleted_media
from voice_file_export import previous_sources as before_voice_sources, reverse_voice
from proxy_button_v2 import previous_sources as before_proxy_sources, reverse_proxy
from validate_telegram_13_5_voice_file_export import validate as validate_voice_file_export
from validate_telegram_13_5_voice_transcription import validate as validate_voice_transcription
from voice_transcription_followup import checked_plan as speech_plan, previous_bytes as before_speech, peel as peel_speech
from retained_audio_on_device import affected_paths as retained_audio_paths, peel as peel_retained_audio
from profile_background_effect import peel as peel_profile_background

ROOT = Path(__file__).resolve().parents[1]
CORE = 'submodules/TelegramCore/Sources/'
UI = 'submodules/TelegramUI/Sources/'
LONG_SCREENSHOT_IMPORTS = 'import Foundation\n' + CORE_GRAPHICS_IMPORT


def previous_message_sources(source):
    """Check the exact 1.1 inputs in a private index, leaving the source intact."""
    source_contract(source)
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / 'message-functions-restoration.json').read_text())
    with tempfile.TemporaryDirectory(prefix='message-input-index-') as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / 'index'))
        def git(*args, private=True, data=None):
            return subprocess.check_output(['git', '-C', str(source), *args],
                                           env=env if private else None, input=data)
        tree = git('write-tree', private=False).decode().strip()
        git('read-tree', tree)
        from album_editor import peel as peel_album
        peel_album(source, env, plan['inputs'])
        peel_profile_background(source, env, plan['inputs'])
        peel_retained_audio(source, env, retained_audio_paths())
        from unified_attachment_replacement import peel as peel_replacement
        peel_replacement(source, env)
        peel_speech(source, env, speech_plan()['inputs'])
        from other_runtime_fixes import reverse_other
        reverse_other(source, env)
        from features_runtime_fixes import checked_plan as features_plan, reverse_features
        from interface_settings_v2 import checked_plan as interface_plan, reverse_settings
        from message_drafts import peel as peel_drafts
        peel_drafts(source, env, features_plan()['outputs'].keys() | interface_plan()['outputs'].keys())
        reverse_features(source, env)
        reverse_settings(source, env)
        reverse_proxy(source, env)
        reverse_voice(source, env)
        reverse_deleted(source, env)
        reverse_avatar(source, env)
        reverse_parity(source, env)
        reverse_arguments(source, env)
        clipboard_plan = json.loads((port / 'clipboard-post-restoration.json').read_text())
        git('apply', '--cached', '--reverse', '--whitespace=nowarn', str(port / 'clipboard-post-restoration.patch'))
        for path, expected in clipboard_plan['inputs'].items():
            assert hashlib.sha256(git('show', ':' + path)).hexdigest() == expected, path
        selection_plan = json.loads((port / 'sdk-text-selection-typing.json').read_text())
        git('apply', '--cached', '--reverse', '--whitespace=nowarn', str(port / 'sdk-text-selection-typing.patch'))
        for path, expected in selection_plan['inputs'].items():
            assert hashlib.sha256(git('show', ':' + path)).hexdigest() == expected, path
        chat_plan = json.loads((port / 'sdk-chat-message-compatibility.json').read_text())
        git('apply', '--cached', '--reverse', '--whitespace=nowarn', str(port / 'sdk-chat-message-compatibility.patch'))
        for path, expected in chat_plan['inputs'].items():
            assert hashlib.sha256(git('show', ':' + path)).hexdigest() == expected, path
        git('apply', '--cached', '--reverse', '--whitespace=nowarn', str(port / 'message-functions-restoration.patch'))
        before = {}
        for path, expected in plan['inputs'].items():
            if expected is None:
                assert not git('ls-files', '--', path)
                continue
            data = git('show', ':' + path)
            assert hashlib.sha256(data).hexdigest() == expected, path
            before[path] = data
    return before


def context_actions_fixture(parity, fixture):
    """Extend the 1.1 UI adapters for signed reposts; execute the real menu body."""
    parity = parity.replace('    var ordinary = true', '''    var author:Int? = 1
    var temporary = false
    func nagramiXAllowsOwnViewOnceCopy(accountPeerId:Int?) -> Bool { false }
    var ordinary = true''')
    parity += '''
private enum FreeContentProbe { static var enabled = false }
func nagramiXCanUseTemporaryMediaActions(_ message:Message)->Bool { message.temporary }
extension MessageId: Comparable {
    static func < (a:Self,b:Self)->Bool { a.id < b.id }
}
private struct ArchiveLookup {
    func replayCopyForInteraction(id:MessageId,liveMessage:Message?)->Message? { liveMessage }
}
private struct EnginePeer {
    init(_ author:Int) {}
    func displayTitle(strings:MenuStrings,displayOrder:Int)->String { "Author" }
}
private func nagramiXTemporaryReplySignedSource(_ message:Message,authorName:String)->Message { message }
private enum TransferMode { case copyToSingleRecipient }
private final class PreviewActionMenu {
    private(set) var dismissals = 0
    func dismiss(completion: () -> Void) {
        self.dismissals += 1
        completion()
    }
}
private final class ChatControllerImpl {
    let send: ([Message]) -> Void
    let nagramiXReadHistoryDisabled: Bool
    let committed: () -> Void
    init(_ send: @escaping ([Message]) -> Void, preview: Bool = false, committed: @escaping () -> Void = {}) {
        self.send = send
        self.nagramiXReadHistoryDisabled = preview
        self.committed = committed
    }
    @discardableResult
    func nagramiXCommitReadOnlyPreview(contextAlreadyDismissed: Bool, completion: (ChatControllerImpl) -> Void) -> Bool {
        precondition(contextAlreadyDismissed && self.nagramiXReadHistoryDisabled)
        self.committed()
        completion(ChatControllerImpl(self.send))
        return true
    }
    func presentAccountFrozenInfoIfNeeded(delay:Bool)->Bool { false }
    func forwardMessages(messages:[Message],resetCurrent:Bool,transferMode:TransferMode,nagramiXTransferTitle:String) { send(messages) }
}
'''
    fixture = fixture.replace('    // ACTION_TITLES', '    let User_DeletedAccount = "Deleted"\n    // ACTION_TITLES')
    fixture = fixture.replace('private struct MenuState {', 'private struct MenuState { let nameDisplayOrder=0;')
    fixture = fixture.replace('private struct MenuAccount {', 'private struct MenuAccount { let nagramiXMessageArchive=ArchiveLookup();')
    fixture = fixture.replace('private enum Finish { case dismissWithoutContent }', 'private enum Finish { case `default`, dismissWithoutContent }')
    fixture = fixture.replace('let action: ((Int?,', 'let action: ((PreviewActionMenu?,')
    fixture = fixture.replace('    let forwardMessages: ([Message]) -> Void', '''    let controller: ChatControllerImpl
    func chatController() -> Any { self.controller }
    let forwardMessages: ([Message]) -> Void''')
    fixture = fixture.replace('    var calls: [String] = []', '    var previewCommits = 0\n    var calls: [String] = []')
    fixture = fixture.replace('image: Bool = false) ->', 'image: Bool = false, preview: Bool = false) ->')
    fixture = fixture.replace('MenuInteraction(forwardMessages: receive("repost"),', '''MenuInteraction(
            controller: ChatControllerImpl(receive("repost"), preview: preview, committed: { previewCommits += 1 }),
            forwardMessages: receive("repost"),''')
    fixture = fixture.replace('!messages.isEmpty && messages.allSatisfy(nagramiXCanProcessOrdinaryMessage)', '''!messages.isEmpty && messages.allSatisfy {
        $0.ordinary && (!$0.nagramiXRequiresFreeContentCopy || FreeContentProbe.enabled)
            && (!$0.containsSecretMedia || $0.temporary)
    }''')
    fixture = fixture.replace('        let message = selected, selectAll = all, isImage = image, isCopyProtected = protected', '''        var selected=selected, messages=messages
        if protected {
            selected.nagramiXRequiresFreeContentCopy=true
            messages=messages.map { value in var value=value; if value.id==selected.id {value.nagramiXRequiresFreeContentCopy=true};return value }
        }
        let message = selected, selectAll = all, isImage = image, isCopyProtected = protected''')
    fixture = fixture.replace('items(message, [message, archived]).map(\\.text) == copies', 'items(message, [message, archived]).map(\\.text) == keys')
    fixture = fixture.replace('items(text, [text], permitted: false).map(\\.text) == copies', 'items(text, [text], permitted: false).map(\\.text) == keys')
    fixture = fixture.replace('    let copies = Array(keys.dropFirst())\n', '')
    fixture = fixture.replace('    precondition(items(localOnly, [localOnly]).map(\\.text) == copies)', '''    precondition(items(localOnly, [localOnly]).isEmpty)
    FreeContentProbe.enabled=true
    let protectedMenu=items(localOnly,[localOnly])
    precondition(protectedMenu.map(\\.text)==keys)
    for item in protectedMenu { item.action?(nil) { _ in } }
    precondition(Array(calls.suffix(3))==["repost","single","broadcast"])
    let previewMenu = items(localOnly, [localOnly], preview: true)
    let contextMenu = PreviewActionMenu()
    previewMenu[1].action?(contextMenu) { _ in }
    previewMenu[2].action?(contextMenu) { _ in }
    precondition(previewCommits == 0 && contextMenu.dismissals == 0)
    previewMenu[0].action?(contextMenu) { _ in preconditionFailure("Repost owns preview menu dismissal") }
    precondition(previewCommits == 1 && contextMenu.dismissals == 1 && calls.last == "repost")
    precondition(items(text,[text],protected:true).map(\\.text)==keys)
    FreeContentProbe.enabled=false
    precondition(items(localOnly,[localOnly]).isEmpty)''')
    return parity, fixture


def archive_fixture(source):
    # Later 244 stages made key fileprivate for the shared state codec.
    original = archive_tests.body

    def actual_body(text, marker):
        if marker not in text:
            marker = marker.replace('private static func key(', 'fileprivate static func key(')
        return original(text, marker)

    archive_tests.body = actual_body
    try:
        # Stage 165 distinguishes media expiry from an actual server deletion.
        # Execute that final behavior, including its clear/retention regressions.
        code = expiry.archive(source)
    finally:
        archive_tests.body = original
    code = code.replace('    let path:String\n', '''    let path:String
    var basePath:String { URL(fileURLWithPath:path).deletingLastPathComponent().path }
    var remoteTimestamp:()->Int32 { { 1000 } }
''')
    code = code.replace('struct AudioTranscriptionMessageAttribute: MessageAttribute {',
                        'struct AudioTranscriptionMessageAttribute: MessageAttribute { var isPending=false;var error:String?=nil;')
    code = code.replace('final class Transaction {',
                        'final class Transaction {func getTopPeerMessageId(peerId:PeerId,namespace:Int32)->MessageId?{nil};')
    archive = (source / archive_tests.ARCHIVE).read_text()
    code += '\nprivate typealias NagramiXMessageArchive = Archive\n'
    code += '\n' + archive_tests.clean(block((source / archive_tests.POLICY).read_text(), 'public func nagramiXTranscriptionUsesFile('))
    code += '\nextension Archive {\n' + '\n'.join(archive_tests.clean(block(archive, marker)) for marker in (
        '    func receivedNewHistoryMessage(', '    private func recordForDeletion(')) + '\n}\n'
    marker = '  print("temporary-expiry archive checks: \\(count)")'
    assert code.count(marker) == 1
    code = code.replace(marker, MIGRATION_TESTS + '\n' + marker)
    return code


MIGRATION_TESTS = r'''
  do {
  configure(true,true)
  let migrationRoot=root.appendingPathComponent("migration")
  try FileManager.default.createDirectory(at:migrationRoot,withIntermediateDirectories:true)
  func state(_ values:[(Int32,Int32?,String)]) -> NagramiXMessageArchiveState {
    let archive=Archive(root.appendingPathComponent(UUID().uuidString+".json").path)
    for (id,ttl,text) in values {
      let (message,peers)=sample(id,ttl:ttl,text:text)
      archive.captureIncoming(message,peers:peers)
    }
    archive.queue.drain()
    return archive.saved
  }
  var current=state([(910,900,"current"),(915,nil,"ordinary-current")])
  var legacy=state([(910,900,"stale"),(911,900,"retained"),(912,900,"purged-current"),(913,900,"purged-legacy"),(914,nil,"stale-ordinary")])
  func key(_ id:Int32)->String { legacy.records.first{$0.value.id==id}!.key }
  current.purgedMessageKeys=[key(912)]
  legacy.purgedMessageKeys=[key(913)]
  func oldJSON(_ state:NagramiXMessageArchiveState)->Data {
    var object=try! JSONSerialization.jsonObject(with:JSONEncoder().encode(state)) as! [String:Any]
    object.removeValue(forKey:"legacyTemporaryImported")
    return try! JSONSerialization.data(withJSONObject:object)
  }
  let currentPath=migrationRoot.appendingPathComponent("nagramix-ordinary-message-archive.json")
  let legacyPath=migrationRoot.appendingPathComponent("nagramix-message-archive.json")
  try oldJSON(current).write(to:currentPath)
  try oldJSON(legacy).write(to:legacyPath)
  let upgraded=Archive(currentPath.path);upgraded.restore()
  check(upgraded.saved.legacyTemporaryImported==true,"migration persists its completion marker")
  check(Set(upgraded.saved.records.values.map{$0.id})==[910,911,915],"migration merges only unpurged temporary records")
  check(upgraded.saved.records.values.first{$0.id==910}?.content.text=="current","current record wins over stale legacy record")
  check(upgraded.saved.purgedMessageKeys==current.purgedMessageKeys!.union(legacy.purgedMessageKeys!),"migration preserves both deletion ledgers")
  let restarted=Archive(currentPath.path);restarted.restore()
  check(restarted.saved==upgraded.saved,"migration state survives a fresh decoder")
  upgraded.clearAll();upgraded.queue.drain()
  let afterClear=Archive(currentPath.path);afterClear.restore()
  check(afterClear.saved.records.isEmpty,"legacy file cannot resurrect cleared records")
  check(afterClear.saved.legacyTemporaryImported==true,"clear preserves completed migration")
  }
'''


def source_contract(source):
    parity_plan = parity_source_contract(source)
    before_avatar = before_avatar_sources(source)
    before_avatar.update(before_voice_sources(source))
    before_avatar.update(before_deleted_sources(source))
    before_avatar.update(before_proxy_sources(source))
    from interface_settings_v2 import previous_sources as before_settings_sources
    for path, data in before_settings_sources(source).items():
        before_avatar.setdefault(path, data)
    from features_runtime_fixes import previous_sources as before_features_sources
    for path, data in before_features_sources(source).items():
        before_avatar.setdefault(path, data)
    plan = json.loads((ROOT / 'ios/upstream_13_5/message-functions-restoration.json').read_text())
    chat_plan = json.loads((ROOT / 'ios/upstream_13_5/sdk-chat-message-compatibility.json').read_text())
    selection_plan = json.loads((ROOT / 'ios/upstream_13_5/sdk-text-selection-typing.json').read_text())
    clipboard_plan = json.loads((ROOT / 'ios/upstream_13_5/clipboard-post-restoration.json').read_text())
    interaction_plan = json.loads((ROOT / 'ios/upstream_13_5/sdk-interaction-arguments-typing.json').read_text())
    assert interaction_plan['inputs'] == {path: selection_plan['outputs'][path] for path in interaction_plan['inputs']}
    assert hashlib.sha256((ROOT / 'ios/upstream_13_5/sdk-interaction-arguments-typing.patch').read_bytes()).hexdigest() == interaction_plan['patch_sha256']
    assert clipboard_plan['inputs'] == {path: plan['outputs'][path] for path in clipboard_plan['inputs']}
    assert hashlib.sha256((ROOT / 'ios/upstream_13_5/clipboard-post-restoration.patch').read_bytes()).hexdigest() == clipboard_plan['patch_sha256']
    assert chat_plan['inputs'] == {path: plan['outputs'][path] for path in chat_plan['inputs']}
    assert selection_plan['inputs'] == {path: chat_plan['outputs'][path] for path in selection_plan['inputs']}
    assert hashlib.sha256((ROOT / 'ios/upstream_13_5/sdk-text-selection-typing.patch').read_bytes()).hexdigest() == selection_plan['patch_sha256']
    assert hashlib.sha256((ROOT / 'ios/upstream_13_5/sdk-chat-message-compatibility.patch').read_bytes()).hexdigest() == chat_plan['patch_sha256']
    patch = ROOT / 'ios/upstream_13_5/message-functions-restoration.patch'
    assert hashlib.sha256(patch.read_bytes()).hexdigest() == plan['patch_sha256']
    for path, expected in plan['outputs'].items():
        expected = chat_plan['outputs'].get(path, expected)
        expected = selection_plan['outputs'].get(path, expected)
        expected = clipboard_plan['outputs'].get(path, expected)
        expected = interaction_plan['outputs'].get(path, expected)
        expected = parity_plan['outputs'].get(path, expected)
        data = before_avatar[path] if path in before_avatar else before_speech(source, path)
        assert hashlib.sha256(data).hexdigest() == expected, path
    settings = (source / 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift').read_text()
    assert 'previewMessages: self.previewMessagesEnabled' in settings
    assert 'object(forKey: Key.previewMessages) as? Bool ?? true' in block(settings, 'static var previewMessagesEnabled:')
    assert settings.count('defaults.bool(forKey: Key.saveTemporaryMessages) || defaults.bool(forKey: Key.replayViewOnce)') == 2
    screen = (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    assert 'case .previewMessages: return 167' in screen and 'case .saveTemporaryMessages: return 168' in screen
    assert '$0.saveTemporaryMessages = value' in screen and '$0.replayViewOnce = value' in screen
    controller = (source / UI / 'ChatController.swift').read_text()
    commit = send_tests.function_block(controller, '    func nagramiXCommitReadOnlyPreview(')
    for required in ('guard self.nagramiXReadHistoryDisabled', 'case let .replyThread(thread)',
                     'menu.dismiss(completion: navigate)', 'nagramiXStagePreviewReply(',
                     'useExisting: false', 'filter { $0 !== self }', 'nagramiXPreviewCommitController == nil'):
        assert required in commit, required
    load = (source / UI / 'Chat/ChatControllerLoadDisplayNode.swift').read_text()
    assert 'guard let strongSelf = self, !strongSelf.nagramiXReadHistoryDisabled' in load
    assert 'nagramiXCommitReadOnlyPreview(reply:' in load
    assert 'submittedContent: ChatInputContent? = nil' in (source / UI / 'ChatControllerNode.swift').read_text()
    menu = (source / UI / 'ChatInterfaceStateContextMenus.swift').read_text()
    assert 'replayCopyForInteraction(id:' in menu and 'nagramiXTemporaryReplySignedSource(' in menu
    assert 'transferMode: .copyToSingleRecipient' in menu
    copy = (source / CORE / 'Utils/NagramiXContentCopy.swift').read_text()
    assert 'NagramiXPrivacySettings.current.allowsFreeContent' in copy
    assert 'nagramiXCanUseTemporaryMediaActions(self)' in copy
    # Both 13.5's typed executor and its legacy recovery path must settle
    # queued secret reads locally while temporary retention is enabled.
    for path in ('State/Core/SyncCoreReadStateExecutors.swift', 'State/SynchronizePeerReadState.swift'):
        assert 'nagramiXShouldSuppressTemporarySecretHistory(peerId: peerId)' in (source / CORE / path).read_text()
    counters = (source / CORE / 'State/ManagedSynchronizeMarkAllUnseenPersonalMessagesOperations.swift').read_text()
    assert 'readMessageContents(' not in counters
    for method in ('readMentions', 'readReactions', 'readPollVotes'):
        assert method in counters
    return plan


def validate_archive(source, swiftc):
    with tempfile.TemporaryDirectory(prefix='archive-13-5-messages-') as tmp:
        code = archive_fixture(source)
        results = execute(swiftc, Path(tmp), 'TemporaryArchiveConsent', code)
        for item in results:
            print(item['mode'], item['output'], flush=True)
        for name, old, new, diagnostic in (
            ('legacy-wins', 'loaded.records[key] == nil', 'true', 'current record wins over stale legacy record'),
            ('ordinary-import', 'where record.wasTemporary &&', 'where', 'migration merges only unpurged temporary records'),
            ('lost-purge-ledger', '(loaded.purgedMessageKeys ?? []).union(legacy.purgedMessageKeys ?? [])', '(loaded.purgedMessageKeys ?? [])', 'migration merges only unpurged temporary records'),
        ):
            assert code.count(old) == 1, old
            execute(swiftc, Path(tmp), name, code.replace(old, new), diagnostic, failure_code=96)
    return results


def validate_screenshot_controls(source, code, prior_editor, swiftc, folder):
    # Parsing Swift alone missed the deprecated fallback in the editor in build 328.
    editor = code.index('private final class NagramiXShotEditor:')
    start = code.index('    private let back =', editor)
    controls = code[start:code.index('    private var images:', start)]
    assert 'UIActivityIndicatorView(style: .medium)' in controls
    assert 'UIActivityIndicatorView(style: .white)' not in controls
    assert 'self.spinner.color = theme.list.itemAccentColor' in code
    opening = (source / UI / 'OpenChatMessage.swift').read_text()
    route = block(opening, 'func openChatMessageImpl(')
    assert 'file.nxIsLongShotPNG' in route and 'NagramiXLongShotBridge.allowed(params.message)' in route
    assert '!params.copyProtected' in route and 'resource.lease(fileName:' in route
    assert 'NXShotPNGViewer(source:' in route and 'openStandardChatMessage(params)' in route
    viewer = block(opening, 'private final class NXShotPNGViewer:')
    assert 'NXShotPNGReader.read(' in viewer and 'input' in viewer and 'defer { resource.release() }' in viewer
    assert 'self.scroll.contentSize = self.canvas.bounds.size' in viewer and 'self.updateVisible()' in viewer
    menu = (ROOT / 'scripts/tests/NagramiXLongScreenshotMenu.swift').read_text()
    menu = menu.replace('// INSERT_NAME_CHECK', block(opening, 'extension TelegramMediaFile {'))
    menu = menu.replace('// INSERT_MENU', block(code, 'private enum PNGDestination {') + '\n' + block(prior_editor, 'private func screenMenu()'))
    for result in execute(swiftc, folder, 'LongScreenshotMenu', menu):
        print(result['mode'], result['output'], flush=True)
    if sys.platform == 'darwin':
        sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
        probe = folder / 'LongScreenshotControls.swift'
        style = block(code, 'private func setButton(')
        style = style.replace('let theme = self.job.templateTheme', '')
        for member in ('itemAccentColor', 'itemBlocksBackgroundColor', 'itemCheckColors.foregroundColor', 'itemPrimaryTextColor'):
            style = style.replace('theme.list.' + member, 'UIColor.systemBlue')
        style = style.replace('Font.semibold(15)', 'UIFont.systemFont(ofSize: 15, weight: .semibold)')
        style = style.replace('Font.regular(15)', 'UIFont.systemFont(ofSize: 15)')
        sheet = block(code, 'private final class ShotExportSheet:')
        probe.write_text('\n'.join([
            'import UIKit', 'import zlib', sheet,
            '@MainActor private final class ShotControls {', controls, style, '}',
            menu, (source / 'submodules/SSignalKit/SwiftSignalKit/Source/Atomic.swift').read_text(),
            block(code, 'private final class ShotPNGWriter {'), block(code, 'enum NXShotPNGReader {'), viewer
        ]))
        subprocess.run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors', '-typecheck',
                        '-sdk', sdk, '-target', 'arm64-apple-ios15.0', '-module-cache-path', folder / 'ios-cache',
                        probe], check=True)
        print('Long screenshot editor controls type-checked with iPhoneOS SDK', flush=True)


def validate_screenshot_timer(source, code, swiftc, folder):
    # TelegramUI imports SwiftSignalKit alongside Foundation. Compile the
    # real competing Timer declaration before type-checking the bridge code.
    signals = source / 'submodules/SSignalKit/SwiftSignalKit/Source'
    cache = folder / 'timer-cache'
    run([swiftc, '-swift-version', '5', '-parse-as-library', '-emit-module',
         '-module-name', 'SwiftSignalKit', '-module-cache-path', cache,
         *(signals / name for name in ('Atomic.swift', 'Queue.swift', 'Timer.swift')),
         '-emit-module-path', folder / 'SwiftSignalKit.swiftmodule'])
    bridge = block(code, 'private final class ShotResume:')
    timer = next(line for line in bridge.splitlines() if line.strip().startswith('private var timer:'))
    schedule = block(bridge, 'if self.timer == nil {')
    probe = folder / 'LongScreenshotTimer.swift'
    fixture = (
        'import Foundation\nimport SwiftSignalKit\nprivate final class ScreenshotTimerProbe {\n'
        + timer + '\n    private func update() {}\n    func start() {\n'
        + schedule + '\n    }\n}\n'
    )
    command = [swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors', '-typecheck',
               '-module-cache-path', cache, '-I', folder, probe]
    probe.write_text(fixture)
    run(command)
    ambiguous = fixture.replace('Foundation.Timer', 'Timer')
    assert ambiguous != fixture
    probe.write_text(ambiguous)
    rejected = subprocess.run(command, capture_output=True, text=True)
    assert rejected.returncode != 0 and 'ambiguous for type lookup' in rejected.stderr, rejected.stderr
    print('Long screenshot timer type-checked with Foundation and the actual SwiftSignalKit Timer', flush=True)


def validate_panorama(path):
    width, height = 1170, 2532 * 101
    decoder = zlib.decompressobj()
    row = 0
    stride = 1 + width * 4
    remainder = b''
    with path.open('rb') as stream:
        assert stream.read(8) == bytes.fromhex('89504e470d0a1a0a')
        while True:
            length, kind = struct.unpack('>I4s', stream.read(8))
            payload = stream.read(length)
            assert stream.read(4) == struct.pack('>I', zlib.crc32(kind + payload))
            if kind == b'IHDR':
                assert struct.unpack('>II', payload[:8]) == (width, height)
            elif kind == b'IDAT':
                for offset in range(0, length, 4096):
                    data = remainder + decoder.decompress(payload[offset:offset + 4096])
                    end = len(data) - len(data) % stride
                    for start in range(0, end, stride):
                        expected = struct.pack('<I', 0xff000000 | row)
                        assert data[start] == 0 and data[start + 1:start + stride] == expected * width, row
                        row += 1
                    remainder = data[end:]
            elif kind == b'IEND':
                assert not stream.read(1)
                break
    assert row == height and not remainder and decoder.eof and not decoder.unused_data
    print(f'PASS: 101 synthetic screens streamed to a single {width} x {height} PNG, all rows verified', flush=True)


def validate_screenshot_png(code, swiftc, folder):
    fixture = (ROOT / 'scripts/tests/NagramiXLongScreenshotPNG.swift').read_text()
    path = folder / 'ScreenshotPNG.swift'
    path.write_text('import Foundation\nimport zlib\n' + block(code, 'private final class ShotPNGWriter {')
                    + '\n' + block(code, 'enum NXShotPNGReader {') + '\n' + fixture)
    module = []
    if sys.platform == 'linux':
        zlib_module = folder / 'zlib'
        zlib_module.mkdir()
        (zlib_module / 'module.modulemap').write_text('module zlib [system] { header "/usr/include/zlib.h" link "z" export * }\n')
        module = ['-I', zlib_module]
    width, height = 17, 20001
    stride = width * 4 + 1
    expected = bytearray(stride * height)
    state = 0x13495a77
    for row in range(height):
        for column in range(1, stride):
            state = (1664525 * state + 1013904223) & 0xFFFFFFFF
            expected[row * stride + column] = state >> 24
    for mode, flags in [('debug', []), ('optimized', ['-O'])]:
        executable = folder / ('ScreenshotPNG-' + mode)
        output = folder / (mode + '.png')
        run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors', *flags, *module,
             '-module-cache-path', folder / 'png-cache', path, '-lz', '-o', executable])
        if mode == 'optimized':
            long_png = folder / 'panorama.png'
            run([executable, output, long_png])
            validate_panorama(long_png)
        else:
            run([executable, output])
        png = output.read_bytes()
        assert png[:8] == b'\x89PNG\r\n\x1a\n'
        chunks = []
        offset = 8
        while offset < len(png):
            length, kind = struct.unpack_from('>I4s', png, offset)
            payload = png[offset + 8:offset + 8 + length]
            checksum, = struct.unpack_from('>I', png, offset + 8 + length)
            assert checksum == zlib.crc32(kind + payload), kind
            chunks.append((kind, payload))
            offset += length + 12
        assert offset == len(png)
        assert chunks[:2] == [(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)), (b'sRGB', b'\x00')]
        assert chunks[-1] == (b'IEND', b'')
        assert len(chunks) > 4 and all(kind == b'IDAT' for kind, _ in chunks[2:-1])
        decoder = zlib.decompressobj()
        pixels = decoder.decompress(b''.join(payload for _, payload in chunks[2:-1])) + decoder.flush()
        assert decoder.eof and not decoder.unused_data and pixels == expected
        print(f'{mode} Single PNG: dimensions, chunk CRCs and every pixel across 20,001 scanlines passed', flush=True)


def validate_recording_attachment(source, swiftc, folder):
    from album_editor import PORT, verify_stage_outputs
    plan = verify_stage_outputs(source, 'attachment-recording')
    verify_stage_outputs(source, 'attachment-order')
    catalog = PORT / 'attachment-recording-localization.json'
    assert hashlib.sha256(catalog.read_bytes()).hexdigest() == plan['localization_sha256']
    labels = json.loads(catalog.read_text())['NagramiX.ScreenRecording.Button']
    assert len(labels) == 71 and labels['ru'] == 'Запись'
    for language, value in labels.items():
        path = source / f'submodules/NagramiXCore/Resources/{language}.lproj/Localizable.strings'
        assert f'"NagramiX.ScreenRecording.Button" = "{value}";' in path.read_text()
    files = {Path(path).name: (source / path).read_text() for path in plan['outputs']}
    run([swiftc, '-frontend', '-parse', *(source / path for path in plan['outputs'])])
    controller = files['AttachmentController.swift']
    panel = files['AttachmentPanel.swift']
    menu = files['ChatControllerOpenAttachmentMenu.swift']
    controls = files['NagramiXRecordingUI.swift']
    assert 'presentAttachmentMenu(subject: .default, fromPaperclip: true)' in files['ChatControllerLoadDisplayNode.swift']
    assert 'fromPaperclip: Bool = false' in menu
    assert menu.index('buttons.insert(.richText, at: firstBotIndex)') < menu.index('if fromPaperclip,') < menu.index('guard let initialButton = buttonsAndInitialButton.2')
    assert not any(token in text for text in files.values()
                   for token in ('NXRecordingMenu', 'nagramiXPresentRecordingMenu', 'preferredTab'))
    assert 'case .default:\n                        initialButton = .gallery' in menu
    assert 'guard let initialButton = buttonsAndInitialButton.2' in menu
    assert 'buttons: buttons, initialButton: initialButton' in menu and menu.count('buttons.insert(.screenRecording') == 1
    assert 'self?.nxPerformRecordingAction(action)' in block(menu, 'if buttons.contains(.screenRecording)')
    assert 'strings.nagramiXLocalized("NagramiX.ScreenRecording.Button")' in panel and 'imageName = "record.circle"' in panel
    assert 'accessibilityTitle = self.presentationData.strings.nagramiXLocalized("NagramiX.ScreenRecording.Title")' in panel
    assert 'self.recordingAction(.start)' in block(panel, 'private func selectButton(')
    assert 'selectionGestureState.recording?.action' in block(panel, 'private func onTabSelectionGesture(')
    assert 'self.selectionGestureState = nil' in block(panel, 'func scrollViewWillBeginDragging(')
    handler = block(controls, 'func nxPerformRecordingAction(')
    assert 'nxCanRecord' in handler and 'nxRecordingPresenter' in handler and 'NXScreenRecording.begin(in: self)' in handler
    history = handler.split('case .history:')[1]
    assert 'NXRecordingJournal.list(in: root)' in history and 'NXRecordingHistory(' in history and '.begin(' not in history

    fixture = (ROOT / 'scripts/tests/NagramiXRecordingAttachment.swift').read_text()
    for key, code in {
        'BUTTON_TYPES': block(controller, 'public enum AttachmentRecordingAction') + '\n' +
                        block(controller, 'public enum AttachmentButtonType:'),
        'RECORDING_TOUCH': block(panel, 'private struct AttachmentRecordingTouch'),
        'PAPERCLIP_ORDER': block(menu, 'private func nagramiXPaperclipButtons('),
        'APPLY_ORDER': block(menu, 'if fromPaperclip,'),
        'PANEL_ACTION': block(panel, 'var recordingAction:'),
        'CONTROLLER_ACTION': next(line for line in controller.splitlines() if 'public var recordingAction:' in line),
        'HANDLE_ACTION': block(controller, 'self.panel.recordingAction ='),
    }.items():
        fixture = fixture.replace('// ' + key, code)
    for result in execute(swiftc, folder, 'RecordingAttachment', fixture):
        print(result['mode'], result['output'], flush=True)


def validate_recording(source, swiftc, folder):
    from album_editor import verify_stage_outputs
    from settings_header_contract import check
    plan = verify_stage_outputs(source, 'screen-recording')
    catalog = ROOT / 'ios/upstream_13_5/screen-recording-localization.json'
    assert hashlib.sha256(catalog.read_bytes()).hexdigest() == plan['localization_sha256']
    labels = json.loads(catalog.read_text())
    assert len(labels) == 6 and all(len(values) == 71 and all(values.values()) for values in labels.values())
    recovery = verify_stage_outputs(source, 'recording-recovery')
    recovery_catalog = ROOT / 'ios/upstream_13_5/recording-recovery-localization.json'
    assert hashlib.sha256(recovery_catalog.read_bytes()).hexdigest() == recovery['localization_sha256']
    warnings = json.loads(recovery_catalog.read_text())
    assert set(warnings) == {'NagramiX.ScreenRecording.Partial', 'NagramiX.ScreenRecording.StopFailed'}
    languages = set(next(iter(labels.values())))
    assert all(set(values) == languages and all(s.strip() for s in values.values()) for values in warnings.values())
    ui = source / UI
    controller = (ui / 'ChatController.swift').read_text()
    validate_recording_attachment(source, swiftc, folder)
    assert 'NXScreenRecording.leave(self)' in controller and 'NXScreenRecording.recoverIfNeeded(in: self)' in controller
    assert 'chatTop += height + 8' not in controller and 'self.view.convert(frame, to: bar.superview)' in controller
    editing = verify_stage_outputs(source, 'recording-editor')
    catalog = ROOT / 'ios/upstream_13_5/recording-editor-localization.json'
    assert hashlib.sha256(catalog.read_bytes()).hexdigest() == editing['localization_sha256']
    editor_labels = json.loads(catalog.read_text())
    assert len(editor_labels) == 10 and all(set(values) == languages and all(values.values()) for values in editor_labels.values())
    controls_plan = verify_stage_outputs(source, 'recording-controls')
    controls_catalog = catalog.with_name('recording-controls-localization.json')
    assert hashlib.sha256(controls_catalog.read_bytes()).hexdigest() == controls_plan['localization_sha256']
    captions = json.loads(controls_catalog.read_text())
    assert captions.keys() == {'NagramiX.Recording.RestoreSound'}
    restore = captions['NagramiX.Recording.RestoreSound']
    assert set(restore) == languages and restore['ru'] == 'Вернуть звук' and all(restore.values())
    editor_labels.update(captions)
    editor_file = ui / 'Chat/NagramiXRecordingEditor.swift'
    assert controls_plan['outputs'].keys() == {str(editor_file.relative_to(source))}
    editor = editor_file.read_text()
    geometry = block(editor, 'private enum NXRecordingControlLayout')
    volume = block(editor, 'private extension NXRecordingEdit')
    panel = block(editor, 'private final class NXRecordingSoundPanel:')
    header = block(editor, 'private func headerButton(')
    title = block(editor, 'private func fitHeaderTitle(')
    assert 'fitHeaderTitle(in: header.title)' in editor and 'words.allSatisfy' in title
    assert '.prominentGlass()' in header and '.glass()' in header and '.filled()' in header
    assert 'config.cornerStyle = .capsule' in header
    assert 'headerButton(strings.Common_Cancel, prominent: false)' in editor
    assert 'headerButton(strings.Common_Done, prominent: true)' in editor
    assert 'slider(edit.audibleVolume)' in editor and 'editor.player.isMuted = editor.edit.silent' in editor
    assert 'strings.Conversation_Mute' in editor and 'strings.nagramiXLocalized("NagramiX.Recording.RestoreSound")' in editor
    assert 'level.frame = frames.level' in panel and 'silent ? restore : mute' in panel
    assert 'silent ? "speaker.slash" : "speaker.wave.2"' in panel and 'for: .valueChanged' in panel
    for language in languages:
        catalog_file = (source / f'submodules/NagramiXCore/Resources/{language}.lproj/Localizable.strings').read_text()
        for key, translations in editor_labels.items():
            assert catalog_file.count(f'"{key}" = "{translations[language]}";') == 1
    run([swiftc, '-frontend', '-parse', *(source / path for path in editing['outputs'])])
    check((source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text())
    journal, media, capture, controls = [ui / 'Chat' / ('NagramiX' + name + '.swift') for name in
                                         ('RecordingJournal', 'RecordingMedia', 'ScreenRecording', 'RecordingUI')]
    microphone_plan = verify_stage_outputs(source, 'recording-microphone')
    assert microphone_plan['outputs'].keys() == {str(p.relative_to(source)) for p in (media, capture, controls)}
    mic = block(media.read_text(), 'final class NXRecordingMicrophone:')
    mic_button = block(controls.read_text(), 'func microphone(enabled:')
    assert 'enabled ? .systemGreen : .label' in mic_button
    assert 'enabled ? "mic.fill" : (pending ? "mic" : "mic.slash")' in mic_button
    assert 'enabled ? [.button, .selected] : .button' in mic_button
    code = capture.read_text()
    assert code.count('.startCapture(') == 1
    assert 'recorder.isMicrophoneEnabled = false' in code and 'guard !busy, chat.nxCanRecord' in code
    assert code.count('recorder.isMicrophoneEnabled') == 1
    assert 'AVCaptureDevice.requestAccess(for: .audio)' in block(code, 'private func toggleMicrophone(')
    assert 'self.checkMicrophone(now: now)' in block(code, 'private func installBar(')
    assert 'disableMicrophone()' in block(code, 'private func stop(')
    assert 'import TelegramAudio' in code and 'import SwiftSignalKit' in code
    assert 'var audioSession: ManagedAudioSession' in (source / 'submodules/AccountContext/Sources/MediaManager.swift').read_text()
    audio = (source / 'submodules/TelegramAudio/Sources/ManagedAudioSession.swift').read_text()
    assert 'activate: @escaping (AudioSessionActivationState) -> Void' in audio
    assert 'deactivate: @escaping (Bool) -> Signal<Void, NoError>' in audio
    assert 'stop(.call)' in block(code, 'func callObserver(')
    assert 'AVAudioSession.interruptionNotification' in code and 'RPRecordingErrorCode.activePhoneCall' in code
    assert 'spool.finish' in block(code, 'private func stop(')
    assert 'startCapture(' not in block(code, 'static func recoverIfNeeded(')
    assert 'requestAuthorization(for: .addOnly)' in controls.read_text()
    assert 'UIActivityViewController(activityItems: [self.take.movie]' in controls.read_text()
    display = controls.read_text()
    verify_stage_outputs(source, 'recording-share-capture')
    assert 'let partial = take.isPartial' in display and 'if partial {' in display
    assert display.index('NagramiX.ScreenRecording.Partial') < display.index('NagramiX.Recording.Finished')
    assert 'class NXRecordingWindow: UIWindow' in display and 'chat.view.addSubview(bar)' not in code
    assert 'controller.view.addSubview(bar)' in display and 'chat.nxMountRecordingBar(bar)' in code
    assert 'nxDismissRecordingBar()' in code and 'overlay.isHidden = false' in display
    assert 'self.finishTransfer()' in block(display, 'private func saveVideo(')
    assert 'success && error == nil' in block(display, 'private func shareVideo(')
    assert 'transient && !take.isPartial' in block(display, 'private func finishTransfer(')
    assert 'NagramiX.ScreenRecording.Local' not in display
    library = (ui / 'Chat/NagramiXRecordingLibrary.swift').read_text()
    resources = verify_stage_outputs(source, 'recording-engine-resources')
    run([swiftc, '-frontend', '-parse', *(source / path for path in resources['outputs'])])
    assert 'import Postbox' not in library and '.postbox' not in library
    engine = (source / 'submodules/TelegramCore/Sources/TelegramEngine/Resources/TelegramEngineResources.swift').read_text()
    copy = block(engine, 'public func copyResourceDataSynchronously(')
    assert 'return self.account.postbox.mediaBox.copyResourceData(' in copy and 'synchronous: true' in copy
    assert 'guard resources.copyResourceDataSynchronously(' in block(library, 'static func prepare(')
    assert 'context.engine.resources.removeCachedResources(ids: ids)' in block(library, 'static func send(')
    assert library.count('resources.completedResourceStoragePath(id:') == 2
    assert 'synchronouslyLookupCorrelationId' in library and 'Item.Messages.Message(id:' in library
    assert 'if complete, let remove' in library and 'NXRecordingReceipt(namespace:' in library
    assert 'actions.options.contains(.deleteGlobally)' in library and 'actions.options.contains(.deleteLocally)' in library
    assert 'NagramiX.Recording.Private' in library and 'NagramiX.Recording.Sent' in library
    assert 'NXRecordingLibrary.install()' in (ui / 'AccountContext.swift').read_text()
    panes = source / 'submodules/TelegramUI/Components/PeerInfo'
    assert 'panes.insert(.screenRecordings, at: index)' in (panes / 'PeerInfoData/Sources/PeerInfoData.swift').read_text()
    assert (panes / 'PeerInfoPanes/Sources/PeerInfoPaneContainerNode.swift').read_text().count('case .screenRecordings:') == 2
    assert 'openSharedMediaMessageInChat(message: message._asMessage())' in (panes / 'PeerInfoScreen/Sources/PeerInfoScreen.swift').read_text()
    assert 'messageActions?.openRecordingInChat(id: id)' in (panes / 'ProfileScreen/Sources/ProfilePaneInteraction.swift').read_text()
    assert 'openSharedMediaMessageInChat(id: id)' in (panes / 'ProfileScreen/Sources/Actions/ProfileMessageActions.swift').read_text()
    model = ui / 'Chat/NagramiXRecordingEdit.swift'
    render = ui / 'Chat/NagramiXRecordingRender.swift'
    renderer = render.read_text()
    assert 'if !edit.silent' in renderer and 'session.timeRange = range' in renderer
    assert 'CIGaussianBlur' in renderer and 'CIBlendWithAlphaMask' in renderer and 'if layer.solid' in renderer
    assert renderer.index('NXRecordingExport.video(output, checkEnd: true)') < renderer.index('rename(output.path, take.movie.path)')
    tester = (ROOT / 'scripts/tests/NagramiXRecordingEdit.swift').read_text()
    tester = tester.replace('// TRANSFER_CALLBACKS', block(display, 'private func saveVideo(') + '\n' +
                            block(display, 'private func finishTransfer('))
    edit_test = '\n'.join((model.read_text(), journal.read_text(), geometry, volume, tester))
    for result in execute(swiftc, folder, 'RecordingEdit', edit_test):
        print(result['mode'], result['output'], flush=True)
    share = (ROOT / 'scripts/tests/NagramiXRecordingShare.swift').read_text()
    # Compile the actual dismiss and cancel closures together. Parsing the UI
    # file alone does not diagnose conflicting capture ownership on Apple Swift.
    prepared = block(block(display, 'private func shareVideo('), 'NXRecordingLibrary.prepare(')
    failure = block(prepared, 'guard let file, let root = self.presentingViewController')
    share = share.replace('// SHARE_PRESENTATION', prepared.split(failure, 1)[1].rsplit('}', 1)[0])
    share = share.replace('// SHARE_CALLBACKS', block(library, 'private static func folder(') + '\n' +
                          block(library, 'static func send('))
    for result in execute(swiftc, folder, 'RecordingShare', journal.read_text() + '\n' + share):
        print(result['mode'], result['output'], flush=True)
    assert 'NagramiX.ScreenRecording.StopFailed' in display and 'strings.ChatImportActivity_Retry' in display
    assert 'sheet.retry =' in code and 'self.checkCapture()' in code
    assert 'captureClosed, !recorder.isRecording' in block(code, 'private func completeIfReady(')
    assert 'try take.publish(verified: valid' in media.read_text()
    run([swiftc, '-frontend', '-parse', journal, media, capture, controls])
    fixture = (ROOT / 'scripts/tests/NagramiXRecordingRecovery.swift').read_text()
    for result in execute(swiftc, folder, 'RecordingRecovery', journal.read_text() + '\n' + fixture):
        print(result['mode'], result['output'], flush=True)
    # Bypass only Objective-C notification registration. Inject the same events
    # directly, leaving real session, journal and finalization methods intact.
    session = block(code, 'final class NXScreenRecording:')
    session = '\n'.join(line for line in session.splitlines()
                        if not line.strip().startswith(('let center = NotificationCenter.default', 'center.addObserver(')))
    session = session.replace('@objc private func', 'func').replace('private func checkMicrophone(', 'func checkMicrophone(')
    harness = (ROOT / 'scripts/tests/NagramiXRecordingSession.swift').read_text()
    session_test = journal.read_text() + '\n' + harness.replace('// NX_RECORDING_MICROPHONE', mic).replace('// NX_RECORDING_SESSION', session)
    for result in execute(swiftc, folder, 'RecordingSession', session_test):
        print(result['mode'], result['output'], flush=True)
    media_harness = (ROOT / 'scripts/tests/NagramiXRecordingMedia.swift').read_text()
    # The live input runs in RecordingSession above. Exercise the real writer
    # and export with time-stamped buffers and deterministic clocks here.
    media_body = '\n'.join(line for line in media.read_text().replace(mic, '').splitlines() if not line.startswith('import '))
    media_test = journal.read_text() + '\n' + media_harness.replace('// PRODUCTION_MEDIA', media_body)
    for result in execute(swiftc, folder, 'RecordingMedia', media_test):
        print(result['mode'], result['output'], flush=True)
    if sys.platform == 'darwin':
        sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
        button = folder / 'RecordingMicrophoneButton.swift'
        button.write_text('import UIKit\n@MainActor final class RecordingMicrophoneButton {\n'
                          'let sound = UIButton(type: .system)\n' + mic_button + '\n}\n')
        # Use the SDK's real button configurations, symbol and slider APIs.
        # The isolated UIKit check has no Telegram Display font manager.
        buttons = folder / 'RecordingEditorControls.swift'
        controls_source = '\n'.join(('import UIKit', geometry, volume, panel,
                                      '@MainActor final class NXRecordingEditor {',
                                      'private let titleText = UILabel()',
                                      'private var fittedTitle: String?',
                                      'private var reviewing = false', title, header, '}'))
        for weight, size in (('medium', '15'), ('medium', '16'), ('semibold', '16'), ('semibold', 'size')):
            controls_source = controls_source.replace(f'Font.{weight}({size})',
                                                      f'UIFont.systemFont(ofSize: {size}, weight: .{weight})')
        buttons.write_text(controls_source)
        run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors', '-typecheck',
             '-sdk', sdk, '-target', 'arm64-apple-ios15.0', '-module-cache-path', folder / 'ios-cache',
             journal, media, model, render, button, buttons])
        print('Screen capture spool and export type-checked with iPhoneOS SDK', flush=True)


def validate_screenshot_editor(code, swiftc, folder, *, legacy=False):
    name = 'LongScreenshotTabs' if legacy else 'LongScreenshotPreview'
    fixture = (ROOT / 'scripts/tests/NagramiXLongScreenshotViewport.swift').read_text()
    fixture += (ROOT / f'scripts/tests/NagramiX{name}.swift').read_text()
    markers = (
        'private func rememberPosition()', 'private func restorePosition()',
        'private func changed()', 'private func resizeDocument()',
        'private func renderVisible()', 'private func install(_ range:',
        'private func prefetch()', 'private func follow()',
        'func scrollViewDidScroll(', 'func scrollViewDidEndDragging(', 'func scrollViewDidEndDecelerating(',
        '@objc private func goBack()', '@objc private func advance()')
    if legacy:
        markers += ('private var screenOnly:', '@objc private func zoomChanged()',
                    '@objc private func tabChanged()', 'private var margin:', 'func scrollViewWillBeginDragging(',
                    '@objc private func step(', 'private func revealEnd()', '@objc private func tapped(',
                    'private func stopAppending()', '@objc private func toEnd()')
    else:
        markers += ('@objc private func modeChanged()', '@objc private func toggleReviewZoom()')
    methods = '\n'.join(block(code, marker).replace('@objc ', '') for marker in markers)
    fixture = fixture.replace('// INSERT_INITIAL_END', block(code, 'var initialEnd: Int?'))
    fixture = fixture.replace('// INSERT_EDITOR_METHODS', methods)
    probe = LONG_SCREENSHOT_IMPORTS + block(code, 'struct NagramiXShotRange<') + '\n' + fixture
    for result in execute(swiftc, folder, name, probe):
        print(result['mode'], result['output'], flush=True)


def validate_long_screenshot(source, swiftc, folder):
    from album_editor import verify_stage_outputs
    plan = verify_stage_outputs(source, 'long-screenshot')
    verify_stage_outputs(source, 'long-screenshot-continuation')
    verify_stage_outputs(source, 'long-screenshot-indicator')
    capture = verify_stage_outputs(source, 'long-screenshot-capture')
    verify_stage_outputs(source, 'long-screenshot-scene-delegate')
    verify_stage_outputs(source, 'long-screenshot-foundation-timer')
    verify_stage_outputs(source, 'screenshot-menu-icon-transparency')
    verify_stage_outputs(source, 'long-screenshot-menu-setting')
    verify_stage_outputs(source, 'long-screenshot-scroll-capture')
    verify_stage_outputs(source, 'long-screenshot-png-option')
    verify_stage_outputs(source, 'long-screenshot-live-rows')
    verify_stage_outputs(source, 'long-screenshot-rendering')
    precision = verify_stage_outputs(source, 'long-screenshot-precision')
    verify_stage_outputs(source, 'long-screenshot-send')
    controls = ROOT / 'ios/upstream_13_5/long-screenshot-precision-localization.json'
    assert hashlib.sha256(controls.read_bytes()).hexdigest() == precision['localization_sha256']
    labels = json.loads(controls.read_text())
    assert len(labels) == 3 and all(len(values) == 71 for values in labels.values())
    assert labels['NagramiX.LongScreenshot.ResumePNG']['ru'] == 'Продолжить в PNG'
    catalog = ROOT / 'ios/upstream_13_5/long-screenshot-capture-localization.json'
    assert hashlib.sha256(catalog.read_bytes()).hexdigest() == capture['localization_sha256']
    assert all(len(values) == 71 for values in json.loads(catalog.read_text()).values())
    labels = ROOT / 'ios/upstream_13_5/long-screenshot-localization.json'
    assert hashlib.sha256(labels.read_bytes()).hexdigest() == plan['localization_sha256']
    assert all(len(values) == 71 for values in json.loads(labels.read_text()).values())
    path = source / UI / 'Chat/NagramiXLongScreenshot.swift'
    code = path.read_text()
    # Retain regression fixtures for the retired system-PDF, timer and row-freeze
    # stages against their pinned input. All current paths run on the final source.
    from album_editor import PORT
    from retained_audio_on_device import peel_stages
    unified = verify_stage_outputs(source, 'long-screenshot-unified')
    patch = PORT / 'long-screenshot-unified.patch'
    relative = path.relative_to(source).as_posix()
    env = dict(os.environ, GIT_INDEX_FILE=str(folder / 'legacy-shot-index'))
    run(['git', '-C', source, 'read-tree', '--empty'], env=env)
    blob = run(['git', '-C', source, 'hash-object', '-w', relative]).stdout.strip()
    run(['git', '-C', source, 'update-index', '--add', '--cacheinfo', '100644', blob, relative], env=env)
    tabs = verify_stage_outputs(source, 'long-screenshot-tabs')
    tab_labels = PORT / 'long-screenshot-tabs-localization.json'
    assert hashlib.sha256(tab_labels.read_bytes()).hexdigest() == tabs['localization_sha256']
    labels = json.loads(tab_labels.read_bytes())
    for name, ru in (('Screen', 'Экран'), ('FullPage', 'Вся страница')):
        key = 'NagramiX.LongScreenshot.' + name
        assert labels[key]['ru'] == ru and len(labels[key]) == 71
        for language, value in labels[key].items():
            data = (source / f'submodules/NagramiXCore/Resources/{language}.lproj/Localizable.strings').read_text()
            assert data.count(f'"{key}" = {json.dumps(value, ensure_ascii=False)};') == 1
    cache = verify_stage_outputs(source, 'long-screenshot-cache')
    complete = verify_stage_outputs(source, 'long-screenshot-complete')
    preview_stage = verify_stage_outputs(source, 'long-screenshot-glass-preview')
    prior_editor = peel_stages(source, env, {relative}, [
        (preview_stage, PORT / 'long-screenshot-glass-preview.patch'),
    ])[relative].decode()
    prior = peel_stages(source, env, {relative}, [
        (complete, PORT / 'long-screenshot-complete.patch'),
        (cache, PORT / 'long-screenshot-cache.patch'),
        (tabs, PORT / 'long-screenshot-tabs.patch'),
    ])[relative].decode()
    legacy = peel_stages(source, env, {relative}, [(unified, patch)])[relative].decode()
    validate_screenshot_timer(source, legacy, swiftc, folder)
    for name in set(unified['outputs']) | set(complete['outputs']) | set(preview_stage['outputs']):
        run([swiftc, '-frontend', '-parse', source / name])
    # The hardware trigger is exercised only on the preceding revision.
    controller = (source / UI / 'ChatController.swift').read_text()
    assert 'nagramiXLongShot' not in controller and 'NagramiXLongShotBridge(' not in controller
    assert 'userDidTakeScreenshotNotification' not in code and 'NotificationCenter' not in code
    assert 'fromScreen' not in code and 'enum NagramiXLongShotBridge {' in code
    assert 'nagramiXStartLongShot(' in code and 'NagramiXShotJob(self, start: message)' in code
    bridge = block(prior_editor, 'final class NagramiXLongShotBridge:')
    assert 'UIApplication.userDidTakeScreenshotNotification' in bridge
    assert 'UIApplication.didEnterBackgroundNotification' in bridge and 'UIScene.didActivateNotification' in bridge
    assert code.count('NagramiXShotJob(') == 1 and code.count('NagramiXShotEditor(') == 1
    assert 'message.index < start.index' in block(prior_editor, 'private func firstVisible(')
    assert 'unsafe ? nil : first' in bridge and 'chat.traceVisibility()' in bridge
    for retired in ('ShotResume', 'ShotSystemPDF', 'UIScreenshotService', 'ResumePNG', 'systemPDF',
                    'self.handle', 'self.grip', 'request(.greatestFiniteMagnitude)', 'freezePassingRows'):
        assert retired not in code, retired
    assert 'minimumNumberOfTouches = 1' in code and 'showsVerticalScrollIndicator = false' in code
    assert 'self.stopAppending()' in block(prior_editor, 'func scrollViewWillBeginDragging(')
    assert 'self.stopAppending()' in block(prior_editor, '@objc private func toEnd(')
    assert 'self.job.request(0)' in block(prior_editor, 'private func stopAppending()')
    assert 'self.job.request(' not in bridge and 'Timer' not in bridge
    emoji = (source / 'submodules/TelegramUI/Components/EmojiTextAttachmentView/Sources/EmojiTextAttachmentView.swift').read_text()
    avatar = (source / 'submodules/AnimatedAvatarSetNode/Sources/AnimatedAvatarSetNode.swift').read_text()
    assert '!self.isDisplayingPlaceholder' in block(emoji, 'public var nagramiXReadyForScreenshot:')
    assert 'waitingForImage' in block(avatar, 'public var nagramiXReadyForScreenshot:')
    assert 'self.waitingForImage = true' in avatar and 'strongSelf.waitingForImage = false' in avatar
    trigger = (ROOT / 'scripts/tests/NagramiXLongScreenshotTrigger.swift').read_text()
    chat_methods = '\n'.join(block(prior_editor, name) for name in (
        'func nagramiXStartLongShot(', 'fileprivate func nagramiXMakeLongShot(', 'fileprivate func nagramiXPresentLongShot('))
    actions = '\n'.join(block(prior_editor, name).replace('@objc ', '') for name in (
        '@objc private func captured()', '@objc private func refresh()', '@objc private func clear()', 'func invalidate()'))
    context = trigger.replace('#if CONTEXT_ONLY', '#if true')
    context = context.replace('// INSERT_CHAT_METHODS', block(code, 'func nagramiXStartLongShot('))
    for result in execute(swiftc, folder, 'LongScreenshotContext', 'import Foundation\n' + context):
        print(result['mode'], result['output'], flush=True)
    trigger = trigger.replace('// INSERT_CHAT_METHODS', chat_methods).replace('// INSERT_TRIGGER_METHODS', actions)
    for result in execute(swiftc, folder, 'LongScreenshotTrigger', 'import Foundation\n' + trigger):
        print(result['mode'], result['output'], flush=True)
    ready = (ROOT / 'scripts/tests/NagramiXLongScreenshotReady.swift').read_text()
    ready = ready.replace('// INSERT_READY', '\n'.join(block(code, marker) for marker in (
        'private enum ShotContentReadiness', 'private struct ShotContinuation:', 'private struct ShotLiveRow {')))
    ready = ready.replace('// INSERT_CAPTURE', block(code, 'fileprivate static func captureVisibleRows('))
    for result in execute(swiftc, folder, 'LongScreenshotReady', LONG_SCREENSHOT_IMPORTS + ready):
        print(result['mode'], result['output'], flush=True)
    validate_screenshot_controls(source, code, prior_editor, swiftc, folder)
    assert 'import Postbox' not in code
    aliases = (source / 'submodules/TelegramCore/Sources/TelegramEngine/Utils/EnginePostboxCoding.swift').read_text()
    for alias in ('EngineRawMessage', 'EngineMessageHistoryAnchorIndex', 'EngineRawMessageHistoryView', 'EngineRawMessageHistoryEntry'):
        assert alias in code and 'public typealias ' + alias + ' = ' in aliases
    screen = (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    assert screen.count('.longScreenshot(settings.longScreenshot)') == 1
    assert 'case .longScreenshot: return 177' in screen and 'case .longScreenshot: return 371' in screen
    assert '.showScreenshot(value: settings.longScreenshot && settings.showScreenshot, enabled: settings.longScreenshot)' in screen
    menu = (source / UI / 'ChatInterfaceStateContextMenus.swift').read_text()
    assert 'NagramiXTabSettings.contextMenuScreenshotEnabled,\n           chat.nagramiXAllowsLongShot' in menu
    assert 'chat.nagramiXAllowsLongShot, messages.allSatisfy(NagramiXLongShotBridge.allowed)' in menu
    assert 'guard NagramiXTabSettings.contextMenuScreenshotEnabled else { return }\n                        chat?.nagramiXStartLongShot(from: start)' in menu
    assert 'contextMenuScreenshotEnabled' not in code
    assert 'NagramiXTabSettings.longScreenshotEnabled' in block(code, 'var nagramiXAllowsLongShot:')
    # Historical scene-delegate and notification lifecycle checks.
    disconnect = block(legacy, 'private func disconnect()')
    assert 'service.delegate === self' in disconnect and 'service.delegate = nil' in disconnect
    assert 'self.disconnect()' in block(legacy, 'private func refresh()')
    assert 'self.completions.removeAll()' in block(legacy, 'private func finish(')
    bridge_code = block(legacy, 'final class NagramiXLongShotBridge:')
    delegate = block(legacy, 'extension NagramiXLongShotBridge: UIScreenshotServiceDelegate')
    assert 'nagramiXStartLongShot' not in bridge_code + delegate
    refresh = block(legacy, 'private func refresh()')
    assert 'self.bindService()' in refresh and 'Timer' not in bridge_code
    binding = block(legacy, 'private func bindService()')
    assert 'service.delegate = self' in binding and 'UIWindow.didBecomeKeyNotification' in bridge_code
    assert 'UIApplication.didEnterBackgroundNotification' in bridge_code
    for action in ('currentRange(', 'self.prepare(', 'NagramiXShotJob(', 'job.request(', 'sampleShutter('):
        assert action not in refresh + binding, action
    assert 'self.prepare(' not in bridge_code and delegate.count('self.prepare(') == 1
    assert 'self.currentRange(in: chat)' in delegate and 'self?.discard()' in block(legacy, 'private func armDeadline(')
    resume = block(legacy, 'private final class ShotResume:')
    assert 'UIApplication.userDidTakeScreenshotNotification' in resume and 'self.resume.observe(chat: chat)' in bridge_code
    assert 'self.resume.anchor(chat, start: start, frame: self.renderedRows.editorFrame)' in delegate and 'self.resume.clear()' in disconnect
    assert 'window === chat.viewIfLoaded?.window' in resume and 'isTopmostChatController(chat)' in resume
    assert 'fromScreen: true' in resume and 'UIApplication.didEnterBackgroundNotification' in resume
    assert 'self.timer?.invalidate()' in block(resume, '@objc func clear()')
    assert 'Foundation.Timer.scheduledTimer' in block(resume, '@objc private func captured()')
    assert 'NagramiX.LongScreenshot.ResumePNG' in resume and 'self.pending = nil' in resume
    assert 'self.start?(chat)' in resume and 'NagramiXLongShotBridge.allowed(start)' in resume
    assert 'NagramiX.LongScreenshot.Menu' in menu
    icon = block(menu, 'return generateImage(CGSize(width: 26, height: 26), rotatedContext: { size, context in')
    assert icon.splitlines()[1].strip() == 'context.clear(CGRect(origin: .zero, size: size))'
    assert 'context.setStrokeColor(UIColor.white.cgColor)' in icon
    assert 'nxLongScreenshotMenuIcon()?.withTintColor(theme.contextMenu.primaryColor' in menu
    files = (ROOT / 'scripts/tests/NagramiXLongScreenshotFiles.swift').read_text()
    files = files.replace('// INSERT_LONG_SHOT_SAVE', block(menu, 'private extension ChatControllerImpl {'))
    for result in execute(swiftc, folder, 'LongShotFiles', files):
        print(result['mode'], result['output'], flush=True)
    wallpaper = block((source / UI / 'ChatControllerNode.swift').read_text(), 'func nagramiXDrawScreenshotWallpaper(')
    assert 'snow.isHidden = true' in wallpaper and 'snow.isHidden = wasHidden' in wallpaper
    assert 'mediaPreviews(entries)' in code and 'CGImageSourceCreateThumbnailAtIndex' in code
    assert 'self.shareFile(url, lease: lease)' in code and 'PHAssetCreationRequest.forAsset()' in code
    capture_row = block(code, 'private func snapshot(')
    assert 'node.contentSize.height + node.insets.top + node.insets.bottom' in capture_row
    assert 'node.updateFrame(frame, within: size)' in capture_row and 'node.bounds.origin.y = -node.insets.top' in capture_row
    still = block(code, 'private func installStill(')
    assert 'clip(to: frame)' in capture_row and 'transitionNode(id: preview.id' in still
    assert 'self.installStill(preview, in: messageNode)' in capture_row
    assert 'video.videoFrame' in still and 'video.dateAndStatusNode.layer' in still
    assert 'parent.insertSublayer(still, below: control)' in still and '!inner.captureProtected' in still
    assert capture_row.index('host.addSubview(surface.canvas)') < capture_row.index('ShotHierarchy.image(surface.canvas')
    assert capture_row.index('host.addSubview(surface.canvas)') < capture_row.index('self.awaitContent(')
    assert 'self.stagingHost, belowSubview: self.scroller' in code and 'defer { surface.detach() }' in capture_row
    polling = block(code, 'private func awaitMedia(')
    assert 'self.mediaPreviews(entries)' in polling and 'attempt < delays.count' in polling
    assert 'self.awaitMedia(entries' in capture_row and 'self.preparing?.detach()' in code
    assert 'if previews.contains(where: { !$0.ready })' in capture_row and '|| !contentReady' in capture_row
    readiness = block(code, 'private func awaitContent(')
    assert 'ShotContentReadiness.ready(' in readiness and 'attempt < delays.count' in readiness
    assert 'DispatchQueue.main.asyncAfter' in readiness and 'self.preparing === surface' in readiness
    assert 'self.prepareMedia(previews)' in capture_row and 'self.fetches.dispose()' in code
    assert 'self.unresolved[index] = (entries, self.currentNeighbors)' in capture_row and 'self.askAboutMissing(missing)' in code
    assert 'let scale = self.snapshotScale' in capture_row and 'sqrt(12000000' not in capture_row
    preview = block(code, 'private func mediaPreviews(')
    assert preview.index('MediaSpoilerMessageAttribute') < preview.index('photo = media')
    for member in ('TelegramMediaWebpage', 'content.image', 'file.videoCover', 'file.isInstantVideo',
                   'file.isSticker', 'AVAssetImageGenerator', 'completedResourcePath'):
        assert member in preview
    assert 'decodeTinyThumbnail' not in code and 'fetchedResource(' not in preview
    assert 'messageIsEligibleForLargeCustomEmoji(message) ? .animatedEmoji : .largeEmoji' in code
    system = block(legacy, 'private final class ShotSystemPDF {')
    assert 'stream.finish(' in block(legacy, 'func exportSystemDocument(')
    assert 'self.exportPDF(' not in block(legacy, 'func exportSystemDocument(')
    write = block(legacy, 'private func writeRow(')
    assert write.index('stream.append(row, frame: tile.frame)') < write.index('row.pngData()')
    assert 'self.complete' in block(legacy, 'func exportSystemDocument(')
    writer = block(code, 'private func writeRow(')
    assert 'self.io.async' in writer and 'row.pngData()' in writer and '.completeFileProtection' in writer
    assert 'self.tiles.append(tile)' in writer and 'self.edges.append(tile.frame.maxY)' in writer
    background, publish = writer.rsplit('DispatchQueue.main.async', 1)
    assert 'thumbnails' not in background
    assert background.index('self.io.async') < background.index('row.pngData()') < background.index('data.write(')
    assert (publish.index('guard let self, !self.cancelled') < publish.index('self.thumbnails.totalCostLimit')
            < publish.index('self.thumbnails.setObject(') < publish.index('self.tiles.append(tile)')
            < publish.index('self.onChange?()'))
    assert 'loaded.holeLater' in code and 'loaded.laterId == nil' in code
    captured = block(code, 'fileprivate static func captureVisibleRows(')
    assert 'ShotHierarchy.image(view, scale: scale, afterLayout: true, roundVideos: roundVideos)' in captured
    assert captured.index('buttons.isHidden = true') < captured.index('ShotHierarchy.image(')
    assert 'defer { buttons.isHidden = hidden }' in captured and 'ShotContentReadiness.ready(' in captured
    assert 'Self.canCaptureMedia(' in captured and 'guard first < stop' in captured
    assert captured.index('guard safe') < captured.index('ShotHierarchy.image(')
    hierarchy = block(code, 'private enum ShotHierarchy')
    assert 'guard !box.isEmpty, !self.protectedPlayer(player)' in hierarchy
    assert 'current(player.layer) ?? self.poster(player)?.cgImage' in hierarchy
    assert 'parent.insertSublayer(still, above: layer)' in hierarchy
    assert 'roundVideos.values.allSatisfy' in hierarchy
    assert 'let still = ShotHierarchy.roundStill(' in block(code, 'private static func canCaptureMedia(')
    circles = (ROOT / 'scripts/tests/NagramiXLongScreenshotCircles.swift').read_text()
    circles = circles.replace('// INSERT_STILL', '\n'.join(block(hierarchy, marker) for marker in (
        'static func protectedPlayer(', 'static func poster(', 'static func roundStill(')))
    circles = circles.replace('// INSERT_LOOKUP', block(code, 'private static func roundVideo('))
    for result in execute(swiftc, folder, 'LongScreenshotCircles', LONG_SCREENSHOT_IMPORTS + circles):
        print(result['mode'], result['output'], flush=True)
    assert 'drawHierarchy(in: view.bounds, afterScreenUpdates: false)' in hierarchy
    assert 'drawHierarchy(in: view.bounds, afterScreenUpdates: true)' in hierarchy
    assert hierarchy.index('!video.preventsCapture') < hierarchy.index('video.sampleBufferRenderer.displayedPixelBuffer()')
    assert 'frame.removeFromSuperlayer()' in hierarchy and 'defer {' in hierarchy
    assert 'self.renderedRows.sampleShutter(chat, start: start)' in delegate
    freeze = block(legacy, 'func freeze(_ index:')
    assert 'surface.canvas.superview === view' in freeze and 'ShotHierarchy.image(surface.canvas' in freeze
    assert 'self.io.async' in freeze and 'image.pngData()' in freeze and '.completeFileProtection' in freeze
    assert 'self.io.async' in block(code, 'func load(_ range:')
    assert 'self.io.async' in block(prior, 'func exportPDF(count:')
    assert 'exportPDF' not in code and 'UIGraphicsPDFRenderer' not in code
    assert 'activityItems: [url]' in block(code, 'private func shareFile(')
    assert 'jpegData(' not in code
    advance = block(code, '@objc private func advance()')
    assert 'self.job.request(0)' in advance and 'self.reviewing = true' in advance
    assert 'self.job.load(range, for: imageView)' in block(code, 'private func install(_ range:')
    # Compile writeRow intact, including its queue captures and real NSCache (build 358).
    row_probe = folder / 'LongScreenshotWriteRow.swift'
    row_fixture = (ROOT / 'scripts/tests/NagramiXLongScreenshotWriteRow.swift').read_text()
    row_probe.write_text('\n'.join([
        'import UIKit', (source / 'submodules/SSignalKit/SwiftSignalKit/Source/Atomic.swift').read_text(),
        block(code, 'private struct ShotContinuation:'), block(code, 'private struct ShotTile {'),
        block(code, 'private final class ShotFiles {'), row_fixture.replace('// INSERT_WRITE_ROW', writer)
        .replace('// INSERT_SCREEN', block(code, 'func exportScreenPNG('))
    ]))
    run([swiftc, '-frontend', '-parse', row_probe])
    if sys.platform == 'darwin':
        # Compile the actual AVFoundation, PDFKit and UIKit calls with the selected iOS SDK.
        sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
        probe = folder / 'LongScreenshotLiveSDK.swift'
        probe.write_text('import AVFoundation\nimport CoreImage\nimport UIKit\nimport PDFKit\n'
                         + block(legacy, 'struct NagramiXShotRange<') + '\nprivate typealias ShotRange = NagramiXShotRange<Int>\n'
                         + system + '\n' + '''
private class ASDisplayNode {
    let layer = CALayer()
    var isHidden = false
    var alpha: CGFloat = 1
    var subnodes: [ASDisplayNode]?
}
private final class TransformImageNode: ASDisplayNode {
    var image: UIImage?
    var captureProtected = false
}
''' + hierarchy + '\nprivate enum ShotPDF {\n'
                         + block(legacy, 'private static func replacingPrefix(') + '\n}\n')
        subprocess.run([swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors', '-typecheck',
                        '-sdk', sdk, '-target', 'arm64-apple-ios15.0', '-module-cache-path', folder / 'ios-cache',
                        probe, row_probe], check=True)
        print('Long screenshot PNG row writer and preview cache type-checked with iPhoneOS SDK', flush=True)
    draw = block(code, 'private func draw(_ entries: [EngineRawMessageHistoryEntry])')
    assert 'live.matches(indices: entries.map' in draw and 'versions: entries.map' in draw
    assert 'self.screenSelection = self.tiles.count' in draw and 'self.liveRows.removeAll()' in draw
    assert 'messageIsEligibleForLargeCustomEmoji' in block(code, 'private func item(')
    png = block(code, 'func exportPNG(count:')
    assert 'completion: @escaping (URL?) -> Void' in png and 'try writer.finish()' in png
    assert 'try Self.writePNGStripes' in png and 'try? FileManager.default.removeItem(at: url)' in png
    stripes = block(code, 'private static func writePNGStripes(')
    assert 'bitmap.scaleBy(x: scale, y: -scale)' in stripes and 'try writer.appendRGBA' in stripes
    # Keep the actual stripe loop and substitute a numbered scanline surface for UIKit.
    geometry = stripes[:stripes.index('        let color =')] + '        let color = 0, bitmapInfo = 0\n' + stripes[stripes.index('        var rowIndex ='):]
    geometry = geometry.replace('CGContext(', 'StripeBitmap(').replace('UIImage?', 'Image?').replace('autoreleasepool {', 'shotPool {')
    harness = (ROOT / 'scripts/tests/NagramiXLongScreenshotStripes.swift').read_text()
    harness = LONG_SCREENSHOT_IMPORTS + block(code, 'struct NagramiXShotRange<') + '\n' + harness.replace('// INSERT_STRIPES', geometry)
    for result in execute(swiftc, folder, 'LongScreenshotStripes', harness):
        print(result['mode'], result['output'], flush=True)
    assert 'self.savePhotos([url]' in block(code, 'private func exportPNG(to destination:')
    assert 'options.uniformTypeIdentifier = UTType.png.identifier' in block(code, 'private func savePhotos(')
    menu = block(code, 'private func showExport()')
    assert 'self.showExport()' in advance and 'self?.exportPNG(to: .photos)' in menu and 'self?.exportPNG(to: .files)' in menu
    prior_menu = block(prior, 'private func showExport()')
    assert '" (PDF)"' in prior_menu and 'self?.exportPDF(share: false)' in prior_menu
    assert 'PDF' not in menu and menu.count('self?.exportPNG(to:') == 4 and menu.count('menu.add(') == 4
    assert 'menu.details = "PNG"' in menu and 'menu.closeLabel = strings.Common_Close' in menu
    assert 'menu.modalPresentationStyle = .overFullScreen' in menu and 'prefersGrabberVisible' not in menu
    assert 'UIGlassEffect(style: .regular)' in block(code, 'private final class ShotExportSheet:')
    assert menu.index('to: .send') < menu.index('to: .photos') < menu.index('to: .files') < menu.index('to: .share')
    assert 'self?.exportPNG(to: .send)' in menu and 'self?.exportPNG(to: .share)' in menu
    assert 'try ShotPNGWriter.verify(' in png
    assert 'self.selection(first, count)' in png and 'self.selection(first, count)' in block(prior, 'func exportPDF(count:')
    assert 'self.saveParts(from: 0' in code and 'self.job.exportPNG(count: self.selected + 1, from: 0, completion: deliver)' in code
    assert 'self.job.missing(in: 0 ... self.selected)' in advance
    send = block(code, 'private func sendDocument(')
    assert 'mimeType: "image/png"' in send and 'copyResourceDataSynchronously' in send
    assert 'ShareControllerParams(subject: .media(.standalone(media: file)' in send and 'removeCachedResources' in send
    send_fixture = (ROOT / 'scripts/tests/NagramiXLongScreenshotSend.swift').read_text()
    send_fixture = send_fixture.replace('// INSERT_SEND_DOCUMENT', send)
    for result in execute(swiftc, folder, 'LongScreenshotSend', send_fixture):
        print(result['mode'], result['output'], flush=True)
    assert 'self.upper.addGestureRecognizer' in prior and 'self.scroller.panGestureRecognizer' in code
    assert 'self.fine = translation.x < -54' in prior and 'self.pendingStep = true' in prior_editor
    validate_screenshot_png(code, swiftc, folder)
    assert 'self.io.async' in block(legacy, 'func exportSystemDocument(')
    assert 'self.prefetch()' in block(prior, 'private func updateDragSelection()')
    assert 'self.scroller.setContentOffset' in block(prior, 'private func dragTick()')
    privacy = block(code, 'static func allowed(')
    for check in ('SecretChat', 'isVerificationCodes', 'isCopyProtected()', 'containsSecretMedia',
                  'viewOnceTimeout', 'TelegramMediaPaidContent', 'EphemeralMessageAttribute'):
        assert check in privacy
    assert 'group.allSatisfy' in block(code, 'private func pump()')
    assert 'scrollToEndOfHistory' not in code and 'markAsRead' not in code
    fixture = (ROOT / 'scripts/tests/NagramiXLongScreenshot.swift').read_text()
    methods = '\n'.join(block(legacy, marker) for marker in (
        'private func disconnect()', 'func invalidate()', 'private func discard()',
        'private func bindService()', 'private func prepare(_ chat:', 'private func armDeadline(',
        'private func finish(', 'func screenshotService('))
    methods = methods.replace('NotificationCenter.default', 'ShotNotifications.default')
    methods = methods.replace('ChatControllerImpl', 'Scene').replace('EngineRawMessage', 'Int').replace('revision: Revision', 'revision: Int')
    fixture = fixture.replace('// INSERT_BRIDGE_METHODS', methods)
    # Apple Foundation alone does not provide CGRect.zero, initializers or equality.
    # Legacy PDF fixtures also need three coordinate helpers removed from the editor.
    old_range = block(legacy, 'struct NagramiXShotRange<')
    start = old_range.index('    static func needsPageBreak')
    end = old_range.index('    // Slow at first', start)
    assert old_range[:start] + old_range[end:] == block(prior, 'struct NagramiXShotRange<')
    frame_range = block(prior, 'struct NagramiXShotRange<')
    assert (frame_range[:frame_range.index('    // Slow at first')] +
            frame_range[frame_range.index('    static func selectedEdges'):]) == block(code, 'struct NagramiXShotRange<')
    pdf_source = LONG_SCREENSHOT_IMPORTS + old_range + '\n'
    shared_source = LONG_SCREENSHOT_IMPORTS + block(code, 'struct NagramiXShotRange<') + '\n'
    resume_fixture = (ROOT / 'scripts/tests/NagramiXLongScreenshotResume.swift').read_text()
    actual = '\n'.join(block(resume, name).replace('@objc ', '') for name in (
        '@objc func clear()', 'func anchor(_ chat:', '@objc private func captured()', '@objc private func resume()'))
    resume_fixture = resume_fixture.replace('// INSERT_RESUME_METHODS', actual)
    for result in execute(swiftc, folder, 'LongScreenshotResume', 'import Foundation\n' + resume_fixture):
        print(result['mode'], result['output'], flush=True)
    pdf = (ROOT / 'scripts/tests/NagramiXLongScreenshotPDF.swift').read_text()
    sink = system.replace('CGImage', 'ImageProbe').replace('CGContext', 'ContextProbe')
    sink = sink.replace('CGDataConsumer', 'ConsumerProbe').replace(' as CFMutableData', '')
    sink = sink.replace('kCGPDFContextMediaBox as String', '"bounds"').replace(' as CFDictionary', '')
    pdf = pdf.replace('// INSERT_SYSTEM_STREAM', sink).replace('// INSERT_DELIVERY', block(legacy, 'private final class Delivery {'))
    for result in execute(swiftc, folder, 'LongScreenshotPDF', pdf_source + pdf):
        print(result['mode'], result['output'], flush=True)
    media = (ROOT / 'scripts/tests/NagramiXLongScreenshotMedia.swift').read_text()
    resolver = block(code, 'private struct MediaPreview {') + '\n' + preview + '\n' + block(code, 'private func prepareMedia(')
    media = media.replace('// INSERT_MEDIA_RESOLVER', resolver)
    for result in execute(swiftc, folder, 'LongScreenshotMedia', LONG_SCREENSHOT_IMPORTS + media):
        print(result['mode'], result['output'], flush=True)
    source_code = pdf_source + fixture
    for result in execute(swiftc, folder, 'LongScreenshot', source_code):
        print(result['mode'], result['output'], flush=True)
    live = (ROOT / 'scripts/tests/NagramiXLongScreenshotLive.swift').read_text()
    live = live.replace('// INSERT_LIVE_TYPES', block(legacy, 'private struct ShotContinuation:') + '\n'
                        + block(legacy, 'private struct ShotLiveRow {'))
    live = live.replace('// INSERT_OBSERVED_KEY', block(legacy, 'static func observedKey('))
    for result in execute(swiftc, folder, 'LongScreenshotLive', LONG_SCREENSHOT_IMPORTS + live):
        print(result['mode'], result['output'], flush=True)
    tiles = (ROOT / 'scripts/tests/NagramiXLongScreenshotFreeze.swift').read_text()
    tiles = tiles.replace('// INSERT_TILE', block(code, 'private struct ShotTile {')).replace('// INSERT_FREEZE', freeze)
    for result in execute(swiftc, folder, 'LongScreenshotFreeze', LONG_SCREENSHOT_IMPORTS + tiles):
        print(result['mode'], result['output'], flush=True)
    # Keep the older upper-handle fixture on its exact input. The final editor uses a fixed start.
    scroll = (ROOT / 'scripts/tests/NagramiXLongScreenshotScroll.swift').read_text()
    methods = '\n'.join(block(prior, marker) for marker in (
        'private var reviewTop:', 'private func resizeDocument()', 'private var margin:', 'private func renderVisible()',
        'private func install(_ range:', 'private func prefetch()', 'private func follow()',
        'func scrollViewWillBeginDragging(', 'func scrollViewDidScroll(', 'func scrollViewDidEndDragging(',
        'private func updateDragSelection()', 'private func dragTick()', 'private func stopAppending()'))
    scroll_code = LONG_SCREENSHOT_IMPORTS + frame_range + '\n' + scroll.replace('// INSERT_SCROLL_METHODS', methods)
    for result in execute(swiftc, folder, 'LongScreenshotScroll', scroll_code):
        print(result['mode'], result['output'], flush=True)
    assert 'self.upper' not in code and 'UIPanGestureRecognizer(' not in code
    assert 'self.line.isUserInteractionEnabled = false' in prior_editor
    assert 'self.tabs.configure(self.text("Screen"), self.text("FullPage"), style: style)' in prior_editor
    assert 'self.zoom.configure(self.text("Width"), self.text("Fit"), style: style)' in prior_editor
    assert 'configuration = prominent ? .prominentGlass() : .glass()' in code
    assert 'self.done.showsMenuAsPrimaryAction = self.screenOnly' in prior_editor
    assert 'self.job.exportScreenPNG(completion: deliver)' in code
    assert 'self.tabs.selectedSegmentIndex = 0' in prior_editor and 'self.tabs.addTarget(self, action: #selector(self.tabChanged)' in prior_editor
    assert 'self.tabs.isHidden = self.reviewing' in prior_editor and 'self.zoom.selectedSegmentIndex = 1' in prior_editor
    editor = block(code, 'private final class NagramiXShotEditor:')
    for removed in ('self.tabs', 'self.line', 'self.maskView', 'self.pendingStep', 'self.loadingEnd',
                    'self.plus', 'self.minus', 'self.toEnd', 'self.tapped', 'UISlider', 'self.end.'):
        assert removed not in editor, removed
    assert 'self.modes.insertSegment(withTitle: self.text("Screen"), at: 0' in editor
    assert 'self.modes.insertSegment(withTitle: self.text("FullPage"), at: 1' in editor
    assert 'self.modes.selectedSegmentIndex = 1' in block(editor, 'override func viewDidLoad()')
    assert 'self.modes.isHidden = self.reviewing' in editor and 'private var screenOnly = false' in editor
    assert 'self.done.menu' not in editor and 'func screenMenu()' not in editor
    assert 'self.scroller.showsHorizontalScrollIndicator = false' in editor
    assert 'self.screenEnd = screenEnd ?? start.index' in code
    assert 'self.screenImage.image = self.job.screenPreview' in code
    assert captured.index('guard safe') < captured.index('screenPreview = capture') < captured.index('let firstTop =')
    assert 'let preview = self.screenPreview' in block(code, 'func exportScreenPNG(')
    assert 'self.scroller.isScrollEnabled = !self.screenOnly' in editor and 'self.restorePosition()' in editor
    validate_screenshot_editor(prior_editor, swiftc, folder, legacy=True)
    validate_screenshot_editor(code, swiftc, folder)
    history = (ROOT / 'scripts/tests/NagramiXLongScreenshotHistory.swift').read_text()
    methods = block(code, 'func request(_ distance:') + '\n' + block(code, 'private func pump()')
    history_code = shared_source + history.replace('// METHODS', methods)
    for result in execute(swiftc, folder, 'LongScreenshotHistory', history_code):
        print(result['mode'], result['output'], flush=True)


def validate_preferences(source, swiftc, folder):
    media = source / 'submodules/NagramiXMediaSettings/Sources'
    names = ('NagramiXMediaSettings', 'NagramiXAdvertisingSettings', 'NagramiXPrivacySettings',
             'NagramiXReadModeSettings', 'NagramiXGhostSettings', 'NagramiXStorySettings',
             'NagramiXCallSettings', 'NagramiXDownloadSettings', 'NagramiXProxyPreferences')
    code = '\n'.join((media / (name + '.swift')).read_text() for name in names)
    code += '\n' + (source / 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift').read_text().replace('import NagramiXMediaSettings\n', '')
    settings = (source / 'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    code += '\nprivate func update(_ body: (inout NagramiXTabSettings) -> Void) { NagramiXTabSettings.update(body) }\n'
    for callback in ('updateLongScreenshot', 'updateShowScreenshot', 'updateScreenRecording'):
        closure = block(settings, callback + ': {').split(': ', 1)[1]
        code += f'private let {callback}: (Bool) -> Void = {closure}\n'
    code += r'''
@main struct MessagePreferenceTests {
    static func main() {
        let defaults=UserDefaults.standard
        let keys=["nagramix.messages.previewMessages","nagramix.messages.saveTemporaryMessages","nagramix.messages.replayViewOnce","nagramix.messages.longScreenshot","nagramix.contextMenu.showScreenshot"]
        let recording = "nagramix.messages.screenRecording"
        defaults.removeObject(forKey: recording)
        precondition(NagramiXTabSettings.current.screenRecording && NagramiXTabSettings.screenRecordingEnabled)
        updateScreenRecording(false)
        updateLongScreenshot(false)
        precondition(!NagramiXTabSettings.current.screenRecording && !NagramiXTabSettings.screenRecordingEnabled)
        updateScreenRecording(true)
        precondition(!NagramiXTabSettings.longScreenshotEnabled && NagramiXTabSettings.screenRecordingEnabled)
        updateLongScreenshot(true)
        defaults.removeObject(forKey: recording)
        for key in keys { defaults.removeObject(forKey:key) }
        precondition(NagramiXTabSettings.current.previewMessages)
        precondition(NagramiXTabSettings.current.longScreenshot && NagramiXTabSettings.longScreenshotEnabled)
        precondition(NagramiXTabSettings.current.showScreenshot && NagramiXTabSettings.contextMenuScreenshotEnabled)
        defaults.set(false, forKey: keys[3])
        precondition(defaults.object(forKey: keys[4]) == nil && !NagramiXTabSettings.contextMenuScreenshotEnabled)
        updateLongScreenshot(true)
        updateShowScreenshot(false)
        precondition(defaults.object(forKey: keys[4]) as? Bool == false)
        precondition(NagramiXTabSettings.longScreenshotEnabled && !NagramiXTabSettings.contextMenuScreenshotEnabled)
        NagramiXTabSettings.update { $0.compactChatList.toggle() }
        updateLongScreenshot(true)
        precondition(!NagramiXTabSettings.current.showScreenshot && !NagramiXTabSettings.contextMenuScreenshotEnabled)
        updateLongScreenshot(false)
        updateShowScreenshot(true)
        precondition(!NagramiXTabSettings.current.showScreenshot && !NagramiXTabSettings.contextMenuScreenshotEnabled)
        precondition(defaults.object(forKey: keys[3]) as? Bool == false)
        precondition(!NagramiXTabSettings.current.saveTemporaryMessages && !NagramiXTabSettings.current.replayViewOnce)
        NagramiXTabSettings.update { $0.previewMessages=false }
        precondition(!NagramiXTabSettings.current.previewMessages)
        NagramiXTabSettings.update { $0.compactChatList.toggle() }
        precondition(!NagramiXTabSettings.current.previewMessages)
        precondition(!NagramiXTabSettings.current.longScreenshot && !NagramiXTabSettings.longScreenshotEnabled)
        updateLongScreenshot(true)
        precondition(NagramiXTabSettings.current.showScreenshot && NagramiXTabSettings.contextMenuScreenshotEnabled)
        updateLongScreenshot(false)
        precondition(!NagramiXTabSettings.longScreenshotEnabled && !NagramiXTabSettings.contextMenuScreenshotEnabled)
        updateLongScreenshot(true)
        precondition(NagramiXTabSettings.current.longScreenshot && !NagramiXTabSettings.current.previewMessages)
        for legacy in [false,true] {
            defaults.set(!legacy,forKey:keys[1]);defaults.set(legacy,forKey:keys[2])
            precondition(NagramiXTabSettings.current.saveTemporaryMessages && NagramiXTabSettings.current.replayViewOnce)
        }
        NagramiXTabSettings.update { $0.saveTemporaryMessages=false;$0.replayViewOnce=false }
        precondition(!NagramiXTabSettings.current.saveTemporaryMessages && !NagramiXTabSettings.current.replayViewOnce)
        NagramiXTabSettings.update { $0.hideNews.toggle() }
        precondition(!NagramiXTabSettings.current.saveTemporaryMessages && !NagramiXTabSettings.current.previewMessages)
        NagramiXTabSettings.update { $0.previewMessages=true;$0.saveTemporaryMessages=true;$0.replayViewOnce=true }
        precondition(NagramiXTabSettings.current.previewMessages && NagramiXTabSettings.current.saveTemporaryMessages && NagramiXTabSettings.current.replayViewOnce)
        for key in keys { defaults.removeObject(forKey:key) }
        print("Message preferences: independent screenshot menu switch, master off/on, fresh defaults and legacy aliases passed")
    }
}
'''
    previous = os.environ.get('XDG_CONFIG_HOME')
    os.environ['XDG_CONFIG_HOME'] = str(folder / 'prefs')
    try:
        for result in execute(swiftc, folder, 'MessagePreferences', code):
            print(result['mode'], result['output'], flush=True)
    finally:
        if previous is None:
            os.environ.pop('XDG_CONFIG_HOME', None)
        else:
            os.environ['XDG_CONFIG_HOME'] = previous


def validate_preview_actions(source, swiftc, folder):
    controller = (source / UI / 'ChatController.swift').read_text()
    menu = (source / UI / 'ChatInterfaceStateContextMenus.swift').read_text()
    load = (source / UI / 'Chat/ChatControllerLoadDisplayNode.swift').read_text()
    forward = (source / UI / 'ChatControllerForwardMessages.swift').read_text()

    copy = block(controller, 'let nagramiXInteractionCopyText:')
    assert 'storeMessageTextInPasteboard(text, entities: nil)' in copy
    assert 'nagramiXCommitReadOnlyPreview' not in copy
    copy_menu = menu[menu.index('let copyTextWithEntities ='):menu.index('var showTranslateIfTopical')]
    assert 'f(.default)' in copy_menu and 'nagramiXCommitReadOnlyPreview' not in copy_menu

    read_gate, = (line.strip() for line in controller.splitlines() if 'return allowsHistoryReads &&' in line)
    read_permission, = (line.strip() for line in controller.splitlines() if 'let allowsHistoryReads =' in line)
    assert 'self.computedCanReadHistoryPromise.set(self.canReadHistoryValue)' in controller
    assert 'historyNode.canReadHistory.set(self.computedCanReadHistoryPromise.get())' in controller
    assert 'transferMode: needsCopy ? .copyToSingleRecipient : .forwardWithoutSource' in load
    assert 'resetCurrent: false, transferMode: .copyAsNew' in load
    assert 'nagramiXSelectCopyRecipient(peer, threadId: threadId)' in forward
    forward_method = send_tests.function_block(forward, '    func forwardMessages(messages:')
    forward_gate = forward_method.split('\n        let selectionTitle', 1)[0]
    assert 'if !self.nagramiXReadHistoryDisabled {\n                self.chatDisplayNode.dismissInput()' in forward_method
    signed_repost = menu[menu.index('let repost: (ChatControllerImpl)'):menu.index('if NagramiXTabSettings.current.showForwardWithoutAuthor')]
    assert 'menu.dismiss(completion: openChat)' in signed_repost
    assert 'nagramiXCommitReadOnlyPreview(contextAlreadyDismissed: true, completion: repost)' in signed_repost
    delete = load[load.index('}, deleteMessages:'):load.index('}, forwardSelectedMessages:')]
    assert delete.index('contextController.dismiss(completion: openChat)') < delete.index('let messageIds =')
    assert 'active.interfaceInteraction?.deleteMessages(messages, nil, { _ in })' in delete
    pin = block(load, 'let pinAction: (Bool, Bool) -> Void')
    pin_menu = load[load.index(pin) + len(pin):load.index('}, unpinMessage:')]
    for string, arguments in (
        ('Conversation_PinMessagesFor(EnginePeer(peer)', 'true, false'),
        ('Conversation_PinMessagesForMe', 'true, true'),
        ('Conversation_PinMessageAlert_PinAndNotifyMembers', 'true, false'),
        ('Conversation_PinMessageAlert_OnlyPin', 'false, false'),
    ):
        action = pin_menu.split(string, 1)[1].split('})))', 1)[0]
        assert f'pinAction({arguments})' in action
    assert 'if !strongSelf.nagramiXReadHistoryDisabled, let peer = peer as? TelegramChannel' in pin_menu

    fixture = (ROOT / 'scripts/tests/NagramiXPreviewMessageActions.swift').read_text()
    fixture = fixture.replace('// READ_PERMISSION', read_permission).replace('// READ_GATE', read_gate)
    fixture = fixture.replace('// FORWARD_GATE', forward_gate).replace('// PIN_ACTION', pin)

    for result in execute(swiftc, folder, 'PreviewMessageActions', fixture):
        print(result['mode'], result['output'], flush=True)


def validate(source, swiftc):
    from validate_recording_performance import validate as validate_recording_performance
    validate_recording_performance(source, swiftc)
    from validate_transcription_priority import validate as validate_transcription_priority
    validate_transcription_priority(source, swiftc)
    plan = source_contract(source)
    validate_voice_transcription(source, swiftc)
    validate_avatar_preview(source, swiftc)
    validate_deleted_media(source, swiftc)
    validate_voice_file_export(source, swiftc)
    validate_consume_operation(source, swiftc)
    validate_chat_messages(source, swiftc)
    validate_interaction_arguments(source, swiftc)
    from validate_telegram_13_5_features_runtime import validate as validate_features_runtime
    validate_features_runtime(source, swiftc)
    validate_full_parity(source, swiftc)
    texts = {getattr(send_tests, name): (source / getattr(send_tests, name)).read_text() for name in (
        'NODE', 'LOAD', 'HELPER', 'CORE', 'ENQUEUE', 'COPY', 'RESOURCE', 'OBJECTS',
        'PAGE', 'ENGINE_MEDIA', 'RICH_ATTRIBUTE', 'TEXT_ATTRIBUTE', 'POSTBOX_MESSAGE', 'ENGINE_ALIAS', 'RICH_TEXT')}
    texts[archive_tests.ARCHIVE] = (source / archive_tests.ARCHIVE).read_text()
    with tempfile.TemporaryDirectory(prefix='reply-13-5-messages-') as tmp:
        validate_recording(source, swiftc, Path(tmp))
        validate_long_screenshot(source, swiftc, Path(tmp))
        validate_preferences(source, swiftc, Path(tmp))
        validate_preview_actions(source, swiftc, Path(tmp))
        result = send_tests.execute(texts, swiftc, Path(tmp))
        print('temporary reply send', json.dumps(result, ensure_ascii=False), flush=True)
    print('native 13.5 message restoration', len(plan['outputs']), 'source files checked', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
