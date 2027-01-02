#!/usr/bin/env python3
"""Exercise the voice playback and transcription changes made after #275."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from album_editor import verify_stage_outputs
from retained_audio_on_device import previous_bytes as before_retained_audio
from validate_local_copy_delivery import execute
from validate_quick_format import block
from unified_attachment_replacement import previous_bytes as before_attachment_replacement
from voice_transcription_followup import checked_plan, previous_bytes

ASR = 'submodules/NagramiXTranscription/Sources/'
VOICE = 'submodules/TelegramUI/Components/Chat/ChatMessageInteractiveFileNode/Sources/ChatMessageInteractiveFileNode.swift'
MENU = 'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift'


def voice_fixture(source):
    text = (source / VOICE).read_text()
    prior = previous_bytes(source, VOICE).decode()
    playback = block(text, 'let _ = waveformView.update(')
    old_playback = block(prior, 'let _ = waveformView.update(')
    assert playback.replace('backgroundColor: waveformColor,', 'backgroundColor: isTranscriptionInProgress && !isViewOnceMessage ? messageTheme.mediaInactiveControlColor : waveformColor,', 1).replace('shimmerColor: nil,', 'shimmerColor: isTranscriptionInProgress && !isViewOnceMessage ? messageTheme.mediaActiveControlColor : nil,', 1) == old_playback
    assert 'status: strongSelf.playbackStatus.get()' in playback
    play_button = '    @objc private func progressPressed()'
    assert block(text, play_button) == block(prior, play_button)
    action = block(text, '    private func transcribe()')
    assert 'NagramiXTranscriptionRuntime.transcribeTelegramMessage(' in action
    assert 'if let result = transcriptionText' in action
    assert 'let current = strongSelf.message, current.id == messageId' in action
    assert 'strongSelf.updateTranscriptionExpanded?(.collapsed)' in action
    result = block(text, 'private func nagramiXDisplayedTranscription(')
    layout = block(text, 'switch (audioTranscriptionState, transcribedText)')
    return '''import Foundation
struct NagramiXArchivedMessageAttribute {}
struct EngineRawMessage { var attributes: [Any] = []; var result: TranscribedText? }
struct EngineMessage { let raw: EngineRawMessage; init(_ raw: EngineRawMessage) { self.raw = raw } }
enum TranscriptionError { case generic }
enum TranscribedText: Equatable { case success(String, Bool), error(TranscriptionError) }
func transcribedText(message: EngineMessage) -> TranscribedText? { message.raw.result }
enum State { case collapsed, expanded, inProgress }
''' + result + '''
func transition(_ audioTranscriptionState: State, _ transcribedText: TranscribedText?, isRequestActive: Bool) -> State? {
    var updatedAudioTranscriptionState: State?
''' + layout + '''
    return updatedAudioTranscriptionState
}
@main struct VoicePlaybackChecks {
    static func main() {
        let empty = EngineRawMessage(result: .success("  ", true))
        let ready = EngineRawMessage(result: .success("привет", false))
        let failed = EngineRawMessage(result: .error(.generic))
        let archived = EngineRawMessage(attributes: [NagramiXArchivedMessageAttribute()], result: ready.result)
        let pending = nagramiXDisplayedTranscription(empty, forced: nil)
        precondition(pending == nil && transition(.inProgress, pending, isRequestActive: true) == nil)
        precondition(nagramiXDisplayedTranscription(.init(result: .success("", false)), forced: nil) == .error(.generic))
        precondition(nagramiXDisplayedTranscription(archived, forced: failed.result) == ready.result)
        precondition(nagramiXDisplayedTranscription(ready, forced: failed.result) == failed.result)
        precondition(transition(.inProgress, failed.result, isRequestActive: true) == nil)
        precondition(transition(.inProgress, failed.result, isRequestActive: false) == .expanded)
        precondition(transition(.inProgress, ready.result, isRequestActive: true) == .expanded)
        precondition(transition(.collapsed, ready.result, isRequestActive: false) == nil)
        print("Voice playback and transcription state: 8 checks")
    }
}
'''


def display_fixture(source):
    chat = source / 'submodules/TelegramUI/Components/Chat'
    common = (chat / 'ChatMessageItemCommon/Sources/ChatMessageItemCommon.swift').read_text()
    bubble = (chat / 'ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift').read_text()
    caption = (chat / 'ChatMessageTextBubbleContentNode/Sources/ChatMessageTextBubbleContentNode.swift').read_text()
    voice = (source / VOICE).read_text()
    menu = (source / MENU).read_text()
    fixture = (Path(__file__).with_name('tests') / 'NagramiXVoiceTranscriptDisplay.swift').read_text()
    assert 'if animation.isAnimated && !replacedCaption {' in bubble
    reuse = block(voice, 'if reusingMessage {')
    assert 'strongSelf.resetTranscript()' in reuse
    assert 'self.transcriptionDownloadMessageId == messageId' in voice
    assert 'arguments.message.id == message.id' in block(voice, '    private func transcribe()')
    assert 'nagramiXVoiceTranslationTargets(item.message, automatic: item.associatedData.translateToLanguage, inline: inlineTarget).caption' in caption
    assert 'nagramiXVoiceTranslationTargets(arguments.message, automatic: arguments.associatedData.translateToLanguage, inline: inlineTarget).transcript' in voice
    assert '|| nagramiXVoiceCaptionIsTranscript(arguments.message)' in voice
    helpers = [block(common, marker).replace('public ', '', 1) for marker in (
        'public enum TranscribedText:', 'private func nagramiXVoiceTranscriptForCaption(',
        'public func nagramiXVoiceCaptionIsTranscript(', 'public func nagramiXVoiceTranslationTargets(',
        'public func transcribedText(message:')]
    helpers.append(block(voice, 'private func nagramiXDisplayedTranscription('))
    for marker, code in {
        'TRANSCRIPT_HELPERS': '\n'.join(helpers),
        'CAPTION_SELECTION': bubble[bubble.index('var messageText = message.text'):bubble.index('var richText: RichTextMessageAttribute?')],
        'CAPTION_HANDOFF': block(bubble, 'let replacedCaption = node is ChatMessageTextBubbleContentNode'),
        'MENU_SELECTION': block(menu, 'for attribute in message.attributes {\n            if hasExpandedAudioTranscription,'),
        'CACHED_TAP': block(voice, 'if nagramiXVoiceCaptionIsTranscript(message) ||'),
        'VOICE_IDENTITY': voice[voice.index('let resetVoice ='):voice.index('var updatedAudioTranscriptionState:')],
        'APPLY_REUSE': block(reuse, 'if isVoice && !isInstantVideo {'),
        'STATE_TRANSITION': block(voice, 'switch (audioTranscriptionState, transcribedText)'),
        'EXPANSION_GATE': next(line.strip() for line in voice.splitlines() if 'if let transcribedText = transcribedText, case .expanded =' in line),
    }.items():
        assert code.strip() and fixture.count('// ' + marker) == 1, marker
        fixture = fixture.replace('// ' + marker, code)
    return fixture


def recognition_fixture(source):
    apple = (source / (ASR + 'Apple.swift')).read_text()
    prefs = (source / (ASR + 'Preferences.swift')).read_text()
    runtime = before_retained_audio(source, ASR + 'Runtime.swift', round_result_only=True).decode()
    analyzer = (source / (ASR + 'AppleAnalyzer.swift')).read_text()
    for token in ('appleLanguages', 'loadAppleLocales', 'selectApple', 'appleLanguage(String)'):
        assert token not in prefs, token
    assert 'supportedLocales' not in prefs
    assert 'AssetInventory.assetInstallationRequest' not in analyzer
    assert 'NagramiXTranscriptionApple.legacy(url: url, language: language,' in analyzer
    assert 'configuration.language = Self.appleLanguage(context: context)' in runtime
    assert 'strings.primaryComponent.languageCode' in block(runtime, '    private static func appleLanguage(')
    assert 'let language = config.provider == .apple ? config.language : Self.appleLanguage(context: context)' in runtime
    assert 'guard (file.duration ?? 0) <= 900' in runtime
    assert 'if error == .cancelled || error == .tooLarge' in runtime
    assert 'automatic: automatic || isFallback' in runtime
    assert 'config.revision != recovering.revision || config.cacheTag != recovering.cacheTag' in runtime
    menu = (source / MENU).read_text()
    assert 'case let .success(transcript):\n                            let text = transcript.isEmpty ?' in menu
    sections = block(prefs, 'private func makeSections()')
    local = sections[sections.index('            var local:'):sections.index('            var cloud:')]
    language = block(apple, '    static func recognitionLanguage(')
    locale_from_account = block(runtime, '    private static func appleLanguage(').replace('private static func', 'static func', 1)
    route = block(runtime, '    public static func transcribeTelegramMessage(')
    runtime_lines = runtime.splitlines()
    model_policy = next(line.strip() for line in runtime_lines if line.lstrip().startswith('let useOnDeviceModel = '))
    fallback_policy = next(line.strip() for line in runtime_lines if line.lstrip().startswith('let isFallback = '))
    candidates = runtime[runtime.index('                                    var candidates:'):runtime.index('                                    func attempt(')]
    return '''import Foundation
enum Provider: String { case apple, whisper, vosk, telegram, chatgpt; var title: String { rawValue } }
typealias NagramiXTranscriptionProvider = Provider
struct Configuration { var enabled = true; var provider = Provider.apple; var localFallback: Bool? }
enum NagramiXTranscriptionSettings {
    nonisolated(unsafe) static var value = Configuration()
    static func configuration(accountId: Int64) -> Configuration { value }
}
struct Strings { func nagramiXUILocalized(_ key: String) -> String { key } }
struct PresentationData { let strings = Strings() }
enum Page { case vosk, whisper }
enum Action { case provider(Provider), open(Page, String) }
struct Row { let title: String; let subtitle: String?; let action: Action }
struct Preferences {
    let presentationData = PresentationData()
    func rows(_ value: Configuration) -> [Row] {
''' + local + '''
        return local
    }
}
enum Failure: Error, Equatable { case network }
typealias NagramiXTranscriptionFailure = Failure
enum Outcome { case success, error }
enum NoError {}
struct Signal<Value, Failure> { let value: Value; static func single(_ value: Value) -> Self { .init(value: value) } }
infix operator |>: AdditionPrecedence
func |><A, B>(_ signal: Signal<A, NoError>, _ transform: (A) -> Signal<B, NoError>) -> Signal<B, NoError> { transform(signal.value) }
func mapToSignal<A, B>(_ transform: @escaping (A) -> Signal<B, NoError>) -> (A) -> Signal<B, NoError> { transform }
struct AccountRecordId { let int64: Int64 = 1 }
struct Account { let id = AccountRecordId() }
enum EngineMessage { typealias Id = Int }
struct Messages { let outcome: Outcome; func transcribeAudio(messageId: Int) -> Signal<Outcome, NoError> { .single(outcome) } }
struct Engine { let messages: Messages }
struct StringsComponent { let languageCode = "ru" }
struct AccountStrings { let primaryComponent = StringsComponent(); let baseLanguageCode = "en" }
struct CurrentPresentation {
    let strings = AccountStrings()
    func with<T>(_ read: (Self) -> T) -> T { read(self) }
}
struct SharedContext { let currentPresentationData = CurrentPresentation() }
struct AccountContext { let account = Account(); let engine: Engine; let sharedContext = SharedContext() }
enum Runtime {
''' + route + '\n' + locale_from_account + '''
    static func transcribe(context: AccountContext, messageId: Int, automatic: Bool, forceRefresh: Bool, recovering: Configuration) -> Signal<Result<String, Failure>, NoError> {
        precondition(!automatic && forceRefresh && recovering.provider == .telegram && recovering.localFallback == true)
        return .single(.success("привет"))
    }
}
enum NagramiXTranscriptionApple {
''' + language + '''
}
func providerOrder(_ config: Configuration, recoveringTelegram: Bool, fileOnly: Bool = false, onDeviceRound: Bool = false) -> [Provider] {
    ''' + model_policy + '\n' + candidates + '''
    return candidates
}
func appleUsesFallback(fileOnly: Bool = false, onDeviceRound: Bool = false, recoveringTelegram: Bool = false, index: Int = 0) -> Bool {
    ''' + model_policy + '\n    ' + fallback_policy + '''
    return isFallback
}
@main struct VoiceRecognitionChecks {
    static func main() {
        let settings = Preferences()
        let providers: [Provider] = [.apple, .whisper, .vosk, .telegram, .chatgpt]
        for provider in providers {
            let rows = settings.rows(.init(provider: provider))
            precondition(rows.filter { if case .provider(.apple) = $0.action { return true }; return false }.count == 1)
            precondition(rows.count == ([Provider.whisper, .vosk].contains(provider) ? 4 : 3))
        }
        precondition(NagramiXTranscriptionApple.recognitionLanguage(appLanguage: "ru", systemLanguage: "en_US") == "ru-RU")
        precondition(NagramiXTranscriptionApple.recognitionLanguage(appLanguage: "en", systemLanguage: "ru_UA") == "ru-RU")
        precondition(NagramiXTranscriptionApple.recognitionLanguage(appLanguage: "RU-RU", systemLanguage: "fr_FR") == "ru-RU")
        precondition(NagramiXTranscriptionApple.recognitionLanguage(appLanguage: nil, systemLanguage: "fr_FR") == "fr-FR")
        let accepted = AccountContext(engine: .init(messages: .init(outcome: .success)))
        let failed = AccountContext(engine: .init(messages: .init(outcome: .error)))
        precondition(Runtime.appleLanguage(context: accepted) == "ru-RU")
        NagramiXTranscriptionSettings.value = .init(provider: .telegram, localFallback: true)
        precondition(Runtime.transcribeTelegramMessage(context: accepted, messageId: 1).value == .success(""))
        precondition(Runtime.transcribeTelegramMessage(context: failed, messageId: 1).value == .success("привет"))
        precondition(providerOrder(.init(provider: .telegram, localFallback: true), recoveringTelegram: true) == [.apple, .whisper, .vosk])
        precondition(providerOrder(.init(provider: .chatgpt, localFallback: true), recoveringTelegram: false) == [.chatgpt, .apple, .whisper, .vosk])
        precondition(providerOrder(.init(provider: .chatgpt, localFallback: true), recoveringTelegram: false, fileOnly: true) == [.apple, .whisper, .vosk])
        precondition(providerOrder(.init(provider: .telegram, localFallback: false), recoveringTelegram: false, fileOnly: true).isEmpty)
        precondition(providerOrder(.init(provider: .telegram, localFallback: true), recoveringTelegram: false, onDeviceRound: true) == [.apple, .whisper, .vosk])
        precondition(providerOrder(.init(provider: .telegram, localFallback: false), recoveringTelegram: false, onDeviceRound: true).isEmpty)
        precondition(!appleUsesFallback())
        precondition(appleUsesFallback(fileOnly: true))
        precondition(appleUsesFallback(onDeviceRound: true))
        precondition(appleUsesFallback(recoveringTelegram: true))
        precondition(appleUsesFallback(index: 1))
        NagramiXTranscriptionSettings.value = .init(provider: .telegram, localFallback: false)
        precondition(Runtime.transcribeTelegramMessage(context: failed, messageId: 1).value == .failure(.network))
        NagramiXTranscriptionSettings.value = .init(enabled: false, provider: .telegram, localFallback: true)
        precondition(Runtime.transcribeTelegramMessage(context: failed, messageId: 1).value == .failure(.network))
        NagramiXTranscriptionSettings.value = .init(provider: .chatgpt, localFallback: true)
        precondition(Runtime.transcribeTelegramMessage(context: failed, messageId: 1).value == .failure(.network))
        print("Voice recognition routing and Apple settings: 31 checks")
    }
}
'''


def validate(source, swiftc):
    plan = checked_plan()
    display = verify_stage_outputs(source, 'voice-transcript-display')
    for path in display['outputs']:
        subprocess.run([str(swiftc), '-frontend', '-parse', str(source / path)], check=True)
    for path, digest in plan['outputs'].items():
        assert hashlib.sha256(before_attachment_replacement(source, path)).hexdigest() == digest, path
        subprocess.run([str(swiftc), '-frontend', '-parse', str(source / path)], check=True)
    with tempfile.TemporaryDirectory(prefix='voice-transcription-followup-') as name:
        work = Path(name)
        runs = execute(swiftc, work, 'VoicePlaybackState', voice_fixture(source))
        runs += execute(swiftc, work, 'VoiceTranscriptDisplay', display_fixture(source))
        runs += execute(swiftc, work, 'VoiceRecognitionRouting', recognition_fixture(source))
    report = {'native_tree': plan['native_tree'], 'display_tree': display['native_tree'], 'runs': runs, 'device': 'device_pending'}
    print(json.dumps(report, ensure_ascii=False), flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
