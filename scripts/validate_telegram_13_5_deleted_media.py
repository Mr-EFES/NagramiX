#!/usr/bin/env python3
"""Exercise archived gallery/player routing and ASR with 13.5 plaintext leases."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from album_editor import previous_bytes as before_album
from deleted_media_interactions import ROOT, CHAT, RUNTIME, SETTINGS, MENU, source_contract, previous_sources
from validate_quick_format import block
from validate_temporary_interaction_send import function_block
from validate_local_copy_delivery import execute
from validate_retained_voice_transcription import fixture as retained_asr_fixture
from private_temporary_transcription_runtime import clean
from archived_playlist_lifetime_runtime import fixture as playlist_fixture
from doh_empty_action_runtime import library
from tab_order_settings import previous_bytes as before_tab_order
from voice_transcription_followup import previous_bytes as before_speech
from retained_audio_on_device import checked_round_result_plan, checked_round_video_plan


def structural(source):
    plan = source_contract(source)
    for path, digest in (checked_round_video_plan()['outputs'] | checked_round_result_plan()['outputs']).items():
        data = before_album(source, path, (source / path).read_bytes())
        assert hashlib.sha256(data).hexdigest() == digest, path
    before = previous_sources(source)
    from voice_file_export import previous_sources as before_voice_sources
    before_voice = before_voice_sources(source)
    chat=before_voice[CHAT].decode();settings=(source/SETTINGS).read_text();runtime=before_speech(source, RUNTIME).decode()
    standalone='            var standalone = message.attributes.contains(where: { $0 is NagramiXArchivedMessageAttribute })'
    assert chat.count(standalone)==1
    assert chat.replace(standalone,'            var standalone = false',1).encode()==before[CHAT]
    settings_at_archive_stage = before_tab_order(source, SETTINGS).decode()
    temporary_row = '        .saveTemporaryMessages(settings.saveTemporaryMessages),'
    restored_settings = settings_at_archive_stage.replace(temporary_row, temporary_row + '\n        .temporaryMessagesInfo,', 1)
    assert restored_settings.encode() == before[SETTINGS]
    entries=function_block(settings,'private func nagramiXAllSettingsEntries(')
    group=entries[entries.index('.messagesHeader,'):entries.index('.privacyHeader,')]
    order=['doubleTapEdit','voiceAutoplay','autoMuteNewChannels','autoRevealSpoilers','quickFormatting','sendSilently','antiCaps','hideBlockedMessages','messageEditHistory','previewMessages','saveTemporaryMessages','showDeletedMessages','deletedMessageLabel','clearMessageArchive','readAllLocally','readAllOnServer']
    positions=[group.index('.'+key) for key in order]
    assert positions==sorted(positions) and 'Info' not in group
    assert 'case .temporaryMessagesInfo: return 169' in settings
    assert 'forceRefresh: true' in function_block(runtime,'private static func contextTranscribe(')
    assert 'if config.enabled, !forceRefresh, !automatic,' in runtime
    assert 'let saved = Self.savedText(message)' in runtime
    assert 'current.revision == config.revision' in runtime
    load=function_block(runtime,'private static func load(')
    assert 'value.path' not in load and 'value.lease(fileName: "audio")' in load
    assert 'defer { source.release() }' in runtime and 'prepare(path: source.path,' in runtime
    for marker in ('private static func contextTranscribe(', 'public static func transcribe(', 'private static func valid('):
        old=function_block(before[RUNTIME].decode(),marker)
        current=function_block(runtime,marker)
        if marker=='public static func transcribe(':
            current=current.replace('''case let .success(source):
                            NagramiXTranscriptionMedia.prepare(path: source.path, cancellation: token) { prepared in
                                // The decoder copies into its own lease. Keep the native
                                // plaintext source alive until that copy has completed.
                                defer { source.release() }''','''case let .success(path):
                            NagramiXTranscriptionMedia.prepare(path: path, cancellation: token) { prepared in''')
        assert current==old,marker
    resource=(source/'submodules/TelegramCore/Sources/TelegramEngine/Resources/TelegramEngineResources.swift').read_text()
    assert 'public let availableSize: Int64' in resource and 'public func lease(fileName: String) -> MediaBoxPlaintextLease?' in resource
    assert 'return self.mediaResourceData.lease(fileName: fileName)' in resource
    assert 'deinit {\n        self.release()' in (source/'submodules/Postbox/Sources/MediaBoxContent.swift').read_text()
    menu=(source/MENU).read_text()
    assert 'localAudio || chatPresentationInterfaceState.isPremium ||' in menu
    assert 'NagramiXTranscriptionRuntime.startContext(context: context, messageId: message.id)' in menu
    assert menu.count('storeChatMessageTextInPasteboard(')==15
    playlist=(source/'submodules/TelegramUI/Components/MediaManager/PeerMessagesMediaPlaylist/Sources/PeerMessagesMediaPlaylist.swift').read_text()
    assert 'else if case let .recentActions(message) = self.messagesLocation,' in playlist
    assert 'message.attributes.contains(where: { $0 is NagramiXArchivedMessageAttribute })' in playlist
    for filename in ['ChatMessageInteractiveFileNode','ChatMessageInteractiveInstantVideoNode']:
        path=source/f'submodules/TelegramUI/Components/Chat/{filename}/Sources/{filename}.swift'
        tap=block(path.read_text(),'    private func transcribe()')
        server = 'NagramiXTranscriptionRuntime.transcribeTelegramMessage('
        if filename == 'ChatMessageInteractiveInstantVideoNode':
            assert tap.index('hasArchivedTranscript(')<tap.index('NagramiXTranscriptionRuntime.transcribeRound(')<tap.index(server)
            node = path.read_text()
            assert 'if offersRoundTranscription {' in node
            assert 'if displayTranscribe, let transcribeButtonBlurColor {' in node
            assert 'updateAlpha(layer: audioTranscriptionButton.layer, alpha: 1.0, completion: nil)' in node
            assert node.count('.view.bringSubviewToFront(button)') == 2
            assert 'self.updateTranscriptionText?(self.audioTranscriptionText)' in tap
            assert 'let prefersTelegram = item.context.isPremium && NagramiXTranscriptionRuntime.canUseTelegram(item.message)' in tap
            assert 'let nativeOnDevice = !prefersTelegram && LocalMessageTranscription.isEnabled(' in tap
        else:
            assert tap.index('hasArchivedTranscript(')<tap.index('NagramiXTranscriptionRuntime.transcribe(')<tap.index(server)
    assert 'NagramiXTranscriptionRuntime.handlesRoundOnDevice(message, context: context)' in menu
    current_runtime = (source/RUNTIME).read_text()
    assert 'Self.transcribeRound(context: context, message: message, forceRefresh: true)' in function_block(current_runtime, 'private static func contextTranscribe(')
    media = (source/'submodules/NagramiXTranscription/Sources/MediaPreparation.swift').read_text()
    assert 'self.isRoundVideo ? "video.mp4" : "source"' in media
    assert media.index('try self.extractRoundAudio(') < media.index('let source = SoftwareAudioSource(')
    assert 'try AVAudioFile(forReading: source)' in media and 'try output.write(from: buffer)' in media
    return plan,standalone


def routing_fixture(source,standalone):
    chat=(source/CHAT).read_text();opening=(source/'submodules/TelegramUI/Sources/OpenChatMessage.swift').read_text()
    gallery=(source/'submodules/GalleryData/Sources/GalleryData.swift').read_text()
    standalone=standalone+'\n'+block(chat,'            if case .customChatContents = self.chatLocation {').replace('self.chatLocation','chatLocation')
    line=next(line for line in gallery.splitlines() if 'let gallery = GalleryController(context: context, source: source ?? (standalone ?' in line)
    expression=line.split('source: ',1)[1].split(', invertItemOrder:',1)[0]
    start=opening.index('                let location: PeerMessagesPlaylistLocation',opening.index('case let .audio(file):'))
    end=opening.index('                params.context.sharedContext.mediaManager.setPlaylist',start)
    return ((ROOT/'scripts/tests/NagramiXDeletedMediaRouting.swift').read_text()
            .replace('// STANDALONE',standalone).replace('// GALLERY_SOURCE',expression).replace('// AUDIO_LOCATION',opening[start:end]))


def asr_fixture(source):
    # Keep the actual Runtime/Coordinator/archive/engine/provider/RPC code.
    code=retained_asr_fixture(source)
    apple = (source / 'submodules/NagramiXTranscription/Sources/Apple.swift').read_text()
    code += '\nextension NagramiXTranscriptionApple {\n' + block(apple, '    static func recognitionLanguage(') + '\n}\n'
    code += '''
struct FixtureStringsComponent { let languageCode = "ru" }
struct FixtureStrings { let primaryComponent = FixtureStringsComponent(); let baseLanguageCode = "en" }
struct FixturePresentationData { let strings = FixtureStrings() }
struct FixtureSharedContext {
    var currentPresentationData: Atomic<FixturePresentationData> { Atomic(value: FixturePresentationData()) }
}
extension AccountContext { var sharedContext: FixtureSharedContext { FixtureSharedContext() } }
'''
    # Selected context-menu action restarts; it does not toggle/cancel the job.
    marker='if menu {NagramiXTranscriptionRuntime.toggleContext(context:c,messageId:m.id)'
    assert code.count(marker)==1
    code=code.replace(marker,marker.replace('toggleContext','startContext'))
    code=code.replace('struct ArchiveRecord {','struct ArchiveRecord { var hiddenFromChat = false;')
    code=code.replace('static let Sending=Self(rawValue:4);','static let Sending=Self(rawValue:4);static let CopyProtected=Self(rawValue:8);')
    code=code.replace('var isPremium:Bool=false}', 'var isPremium:Bool=false;var isCopyProtectionEnabled=false}')
    code+='\nextension Message { var peers:[PeerId:Peer] { [id.peerId:Peer(id:id.peerId)] } }\n'
    code+='\n'+block((source/'submodules/TelegramCore/Sources/TelegramEngine/Messages/NagramiXLocalMessageData.swift').read_text(),'public func nagramiXCanProcessOrdinaryMessage(').replace('public ','')+'\n'
    old='func retainTelegramTranscription(id:MessageId,attribute:AudioTranscriptionMessageAttribute){}'
    assert code.count(old)==1
    archive = (source / 'submodules/TelegramCore/Sources/Utils/NagramiXMessageArchive.swift').read_text()
    code = code.replace(old, block(archive, '    func retainTelegramTranscription('))
    # Save the real transcription through the same indexed write as the app.
    state = 'struct ArchiveState {'
    assert code.count(state) == 1
    store = block(archive, '    mutating func store(_ record:').replace('NagramiXArchivedRecord', 'ArchiveRecord')
    code = code.replace(state, state + '\n    private var dirty = Set<String>()\n' + store + '\n')
    anchor='                    keepDeleted(false)'
    assert code.count(anchor)==1
    code=code.replace(anchor,'                    if ttl == nil && menu { verifyArchiveRefresh(c,m,archive) }\n'+anchor)
    common=(source/'submodules/TelegramUI/Components/Chat/ChatMessageItemCommon/Sources/ChatMessageItemCommon.swift').read_text()
    code+='\nextension EngineMessage { var attributes:[MessageAttribute] { raw.attributes } }\n'
    code+='\n'+block(common,'public enum TranscribedText:').replace('public ','')
    code+='\n'+block(common,'public func transcribedText(message:').replace('public ','')
    node=(source/'submodules/TelegramUI/Components/Chat/ChatMessageInteractiveFileNode/Sources/ChatMessageInteractiveFileNode.swift').read_text()
    code+='\n'+block(node,'private func nagramiXDisplayedTranscription(')
    code+='\n'+(ROOT/'scripts/tests/NagramiXArchivedTranscriptionRefresh.swift').read_text()
    marker='struct ResourceData{let isComplete:Bool;let path:String}'
    assert code.count(marker)==1
    code=code.replace(marker,'''struct ResourceData {
 let isComplete:Bool;let path:String
 var availableSize:Int64 { isComplete ? 4 : 0 }
 func lease(fileName:String)->PlaintextSourceLease? { PlaintextSourceLease(path:path) }
}''')
    code+='''
final class PlaintextSourceLease {
 let path:String
 init(path:String){self.path=path}
 func release(){}
}
'''
    return code


def lease_fixture(source):
    runtime=(source/RUNTIME).read_text()
    code=library(source)
    code+='\n'+block((source/'submodules/SSignalKit/SwiftSignalKit/Source/Signal_Mapping.swift').read_text(),'public func filter<T, E>(')
    code+='\n'+block((source/'submodules/NagramiXTranscription/Sources/Settings.swift').read_text(),'public final class NagramiXTranscriptionCancellation {')
    code+='\n'+block(runtime,'private final class NagramiXTranscriptionOnce {')
    load=function_block(runtime,'private static func load(').replace('private static func','static func',1)
    return code+'\n'+(ROOT/'scripts/tests/NagramiXTranscriptionSourceLease.swift').read_text().replace('// LOAD',load)


def on_device_fixture(source):
    code = asr_fixture(source).replace('@main struct PremiumFileTranscriptionChecks', 'struct PremiumFileTranscriptionChecks')
    fixture = block(code, 'struct PremiumFileTranscriptionChecks')
    code = code.replace(fixture, fixture.replace(block(fixture, ' static func main() {'), ''), 1)
    marker = 'enum NagramiXTranscriptionRuntime'
    new_runtime = clean(block((source / RUNTIME).read_text(), 'public ' + marker))
    code = code.replace('cancellation:NagramiXTranscriptionCancellation,completion:@escaping(Result<NagramiXTranscriptionMedia,',
                        'cancellation:NagramiXTranscriptionCancellation,isRoundVideo:Bool,completion:@escaping(Result<NagramiXTranscriptionMedia,')
    code = code.replace('fixtureInputPath=path;preparations+=1', 'fixtureInputPath=path;fixtureRoundVideo=isRoundVideo;preparations+=1')
    code += '\nvar fixtureRoundVideo = false\nextension AccountContext { var isPremium: Bool { engine.data.premium } }\n'
    code = code.replace('enum UpdateMessage{case update(StoreMessage)}', 'enum UpdateMessage{case update(StoreMessage), skip}')
    code = code.replace('struct Peer { let id:PeerId } } } }', 'struct Peer { let id:PeerId } }; enum Messages { struct Message { let id:MessageId } } } }')
    code = code.replace('final class EngineDataBoundary {', '''final class EngineDataBoundary {
 var messageUpdates: ((MessageId) -> Signal<EngineMessage?, NoError>)?
 func subscribe(_ item: TelegramEngine.EngineData.Item.Messages.Message) -> Signal<EngineMessage?, NoError> {
  messageUpdates?(item.id) ?? .single(nil)
 }''')
    code = code.replace('var transcriptions=0,rates=0', 'var transcriptions=0,rates=0; var ordinaryResult = Api.TranscribedAudioData()')
    code = code.replace('transcriptions+=1;return .single(.transcribedAudio(.init()))', 'transcriptions+=1;return .single(.transcribedAudio(ordinaryResult))')
    code = code.replace('else {d=NagramiXTranscriptionRuntime.transcribe(context:c,messageId:m.id).start(next:{result=$0;done.signal()})}', '''else {
   let request = (m.media.first as? TelegramMediaFile)?.isInstantVideo == true
    ? NagramiXTranscriptionRuntime.transcribeRound(context:c,message:m)
    : NagramiXTranscriptionRuntime.transcribe(context:c,messageId:m.id)
   d=request.start(next:{result=$0;done.signal()})
  }''')
    code += '\nextension EngineMessage { func _asMessage() -> Message { raw } }\n'
    rpc_marker = 'func _internal_transcribeAudio(postbox:'
    core_path = 'submodules/TelegramCore/Sources/TelegramEngine/Messages/Transcription.swift'
    code = code.replace(block(code, rpc_marker), clean(block((source / core_path).read_text(), rpc_marker)), 1)
    return (code.replace(block(code, marker), new_runtime, 1) + '\n'
            + (ROOT / 'scripts/tests/NagramiXRetainedOnDeviceTranscription.swift').read_text())


def round_button_fixture(source):
    node = 'ChatMessageInteractiveInstantVideoNode'
    text = (source/f'submodules/TelegramUI/Components/Chat/{node}/Sources/{node}.swift').read_text()
    start = text.index('let offersRoundTranscription =')
    offer = text[start:text.index('let isViewOnceMessage', start)].strip().replace('item.presentationData.isPreview', 'isPreview')
    start = text.index('displayTranscribe = displayTranscribe || offersRoundTranscription')
    visibility = text[start:text.index('if displayTranscribe,', start)].strip().replace('NagramiXTranscriptionRuntime.requestsEnabled', 'requestsEnabled')
    transition = block(text, 'switch audioTranscriptionState {')
    component = (source/'submodules/TelegramUI/Components/AudioTranscriptionButtonComponent/Sources/AudioTranscriptionButtonComponent.swift').read_text()
    touch_targets = [line.strip() for line in component.splitlines() if line.strip() in (
        'self.blurredBackgroundNode.isUserInteractionEnabled = false', 'progressAnimationView.isUserInteractionEnabled = false')]
    assert len(touch_targets) == 2
    host = (source/'submodules/ComponentFlow/Source/Host/ComponentHostView.swift').read_text()
    hit_test = block(host, 'override public func hitTest(_ point: CGPoint, with event: UIEvent?)').replace('public ', '')
    return '''
import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif

struct UIEvent {}
class UIView: Equatable {
    static func == (left: UIView, right: UIView) -> Bool { left === right }
    var alpha: CGFloat = 1.0
    var isUserInteractionEnabled = true
    var subviews: [UIView] = []
    func convert(_ point: CGPoint, to view: UIView) -> CGPoint { point }
    func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        guard isUserInteractionEnabled, CGRect(x: 0, y: 0, width: 30, height: 30).contains(point) else { return nil }
        return subviews.reversed().compactMap { $0.hitTest(point, with: event) }.first ?? self
    }
}
final class ComponentHostView: UIView {
    // HIT_TEST
}
final class TranscriptionButton: UIView {
    let blurredBackgroundNode = UIView()
    init(progress: Bool) {
        super.init()
        subviews.append(blurredBackgroundNode)
        // BACKGROUND_TOUCH
        if progress {
            let progressAnimationView = UIView()
            // PROGRESS_TOUCH
            subviews.append(progressAnimationView)
        }
    }
}

func visible(_ isPreview: Bool, _ nagramiXPersistentFileTranscription: Bool, _ nagramiXHandlesTranscription: Bool,
             _ canUsePremiumTranscription: Bool, _ hasReadyTranscript: Bool, _ requestsEnabled: Bool,
             native: Bool = false) -> Bool {
    var displayTranscribe = native
    // OFFER
    // VISIBILITY
    return displayTranscribe
}
enum State: Equatable { case inProgress, expanded, collapsed }
struct Item { let message = Message() }
struct Message { let id = 1 }
func transition(_ audioTranscriptionState: State, text: String?, hasReadyTranscript: Bool, nagramiXTranscribingId: Int?) -> State? {
    let item = Item()
    let transcribedText = text
    var updatedAudioTranscriptionState: State?
    // TRANSITION
    return updatedAudioTranscriptionState
}
@main struct RoundTranscriptionButtonChecks {
    static func main() {
        precondition(visible(false, false, false, true, false, true), "ordinary Premium round")
        precondition(visible(false, false, true, false, false, true), "ordinary round with a selected local provider")
        precondition(visible(false, true, false, false, false, true), "one-time or archived round with local audio")
        precondition(!visible(false, true, true, true, false, false), "disabled recognition with no result")
        precondition(visible(false, false, false, false, true, false), "read the saved transcript when recognition is off")
        precondition(!visible(true, true, true, true, true, true), "no control in a preview")
        precondition(!visible(false, false, false, false, false, true), "unavailable source")
        precondition(visible(false, false, false, false, false, true, native: true), "preserve native eligible sources")
        precondition(transition(.inProgress, text: nil, hasReadyTranscript: false, nagramiXTranscribingId: 1) == nil)
        precondition(transition(.inProgress, text: "partial or previous error", hasReadyTranscript: false, nagramiXTranscribingId: 1) == nil)
        precondition(transition(.inProgress, text: "finished", hasReadyTranscript: true, nagramiXTranscribingId: 1) == .expanded)
        precondition(transition(.inProgress, text: "native", hasReadyTranscript: false, nagramiXTranscribingId: nil) == .expanded)
        for progress in [false, true] {
            let host = ComponentHostView()
            let button = TranscriptionButton(progress: progress)
            host.subviews = [button]
            precondition(host.hitTest(CGPoint(x: 10, y: 10), with: nil) === button, "the visible control receives the tap")
            precondition(host.hitTest(CGPoint(x: 40, y: 10), with: nil) == nil, "surrounding playback keeps its hit area")
        }
        print("Round transcription button: eight eligibility, four result state and four touch checks")
    }
}
'''.replace('// OFFER', offer).replace('// VISIBILITY', visibility).replace('// TRANSITION', transition).replace(
        '// HIT_TEST', hit_test).replace('// BACKGROUND_TOUCH', touch_targets[0]).replace('// PROGRESS_TOUCH', touch_targets[1])


def round_audio_fixture(source):
    media = (source/'submodules/NagramiXTranscription/Sources/MediaPreparation.swift').read_text()
    extraction = function_block(media, 'private func extractRoundAudio(').removeprefix('private ')
    writer = function_block(media, 'private func writeRoundAudio(')
    fixture = json.dumps(str(ROOT/'scripts/tests/fixtures/round-transcription-avc-aac.mp4'))
    return '''
import Foundation
import AVFoundation

enum NagramiXTranscriptionFailure: Error { case unavailableMedia, tooLarge, cancelled }
final class RoundAudioExtractor {
    struct Cancellation { var cancelled = false }
    var cancellation = Cancellation()
    // EXTRACTION
    // WRITER
}
@main struct RoundAudioExtractionChecks {
    static func main() throws {
        let source = URL(fileURLWithPath: FIXTURE_PATH)
        let path = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: path, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: path) }
        let destination = path.appendingPathComponent("audio.m4a")
        let extractor = RoundAudioExtractor()
        try extractor.extractRoundAudio(from: source, to: destination)
        let audio = try AVAudioFile(forReading: destination)
        precondition(audio.length > 20000 && audio.length < 40000)
        guard let buffer = AVAudioPCMBuffer(pcmFormat: audio.processingFormat, frameCapacity: 8192) else {
            preconditionFailure("round audio buffer unavailable")
        }
        try audio.read(into: buffer)
        guard let samples = buffer.floatChannelData?[0] else { preconditionFailure("round audio unavailable") }
        precondition(UnsafeBufferPointer(start: samples, count: Int(buffer.frameLength)).contains { abs($0) > 0.02 })
        extractor.cancellation.cancelled = true
        do {
            try extractor.extractRoundAudio(from: source, to: path.appendingPathComponent("cancelled.m4a"))
            preconditionFailure("cancelled round wrote audio")
        } catch NagramiXTranscriptionFailure.cancelled {
            print("Apple AVFoundation extracted audible AAC from a real H.264/AAC MP4 and honored cancellation")
        }
    }
}
'''.replace('// EXTRACTION', extraction).replace('// WRITER', writer).replace('FIXTURE_PATH', fixture)


def validate(source,swiftc):
    plan,standalone=structural(source)
    with tempfile.TemporaryDirectory(prefix='deleted-media-13-5-') as name:
        work=Path(name)
        routing=routing_fixture(source,standalone)
        results=execute(swiftc,work,'DeletedMediaRouting',routing)
        menu=(source/MENU).read_text()
        archived_menu=block(menu,'        if archivedAttribute != nil && !nagramiXTemporaryActions {')
        menu_fixture=(ROOT/'scripts/tests/NagramiXArchivedContextMenu.swift').read_text().replace('// ARCHIVED_MENU',archived_menu)
        results+=execute(swiftc,work,'ArchivedContextMenu',menu_fixture)
        negative=routing.replace('var standalone = message.attributes.contains(where: { $0 is NagramiXArchivedMessageAttribute })','var standalone = false')
        negatives=[]
        for optimized in (False,True):
            path=work/'MissingStandalone.swift';path.write_text(negative);binary=work/('MissingStandalone-O' if optimized else 'MissingStandalone-debug')
            subprocess.run([str(swiftc),'-parse-as-library','-warnings-as-errors','-module-cache-path',str(work/'cache'),*(['-O'] if optimized else []),str(path),'-o',str(binary)],check=True)
            result=subprocess.run([str(binary)],capture_output=True,text=True);assert result.returncode==91 and 'FAIL deleted media:' in result.stderr
            negatives.append({'mode':'optimized' if optimized else 'debug','rejected':result.stderr.strip()})
        results+=execute(swiftc,work,'RetainedASR13_5',asr_fixture(source))
        results+=execute(swiftc,work,'RetainedOnDeviceASR13_5',on_device_fixture(source))
        results+=execute(swiftc,work,'RoundTranscriptionButton',round_button_fixture(source))
        if sys.platform == 'darwin':
            results+=execute(swiftc,work,'RoundAudioExtraction',round_audio_fixture(source))
        results+=execute(swiftc,work,'RetainedPlaylist13_5',playlist_fixture(source))
        leased=lease_fixture(source)
        results+=execute(swiftc,work,'PlaintextASRSource',leased)
        for label,code,reason in [
            ('EncryptedStoragePath',leased.replace('path: lease.path, release:','path: value.path, release:'),'decoder never receives encrypted storage path'),
            ('PrematureRelease',leased.replace('            finish(.success((path: lease.path, release:', '            lease.release()\n            finish(.success((path: lease.path, release:'),'decoder receives complete plaintext after load completion'),
        ]:
            assert code!=leased,label
            path=work/(label+'.swift');path.write_text(code)
            for optimized in (False,True):
                binary=work/(label+('-O' if optimized else '-debug'))
                subprocess.run([str(swiftc),'-swift-version','5','-parse-as-library','-warnings-as-errors','-module-cache-path',str(work/'cache'),*(['-O'] if optimized else []),str(path),'-o',str(binary)],check=True)
                result=subprocess.run([str(binary)],capture_output=True,text=True)
                assert result.returncode==91 and reason in result.stderr,(label,result.stdout,result.stderr)
                negatives.append({'name':label,'mode':'optimized' if optimized else 'debug','rejected':result.stderr.strip()})
        for path in plan['outputs']:
            subprocess.run([str(swiftc),'-frontend','-parse',str(source/path)],check=True)
    report={'stage':'deleted-media-interactions','native_tree':plan['native_tree'],'runs':results,'semantic_negatives':negatives,'message_rows_without_annotations':True,'reserved_info_id':169,'new_visible_keys':0,'temporary_playback_path_unchanged':True,'sdk':'compile_pending','device':'device_pending','boundaries':'Actual selection/Runtime/Coordinator/archive/engine/provider transport and playlist-state bodies; UIKit, database, network, recognizer and native storage IO adapters remain bounded. Full SDK and iPhone pending.'}
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True,type=Path);p.add_argument('--swiftc',required=True,type=Path);p.add_argument('--report',type=Path);args=p.parse_args()
    report=validate(args.source,args.swiftc)
    if args.report:args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
