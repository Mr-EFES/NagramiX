// Host boundaries for Telegram types. All decisions about visibility, identity,
// caption selection and the cached-result tap are taken from the application.
import Foundation

enum Namespaces { enum Message { static let Cloud = 0 } }
struct MessageId: Equatable { var id = 1; var namespace = 0 }
struct TelegramMediaFile { var fileId = 1; var isVoice = true; var isInstantVideo = false }
struct RichTextMessageAttribute {}
struct TypingDraftMessageAttribute {}
struct InvertMediaMessageAttribute {}
struct RestrictedContentMessageAttribute {}
struct NagramiXArchivedMessageAttribute {}
struct TextEntitiesMessageAttribute { let entities: [Int] }
struct AudioTranscriptionMessageAttribute {
    enum TranscriptionError { case generic }
    var text: String
    var isPending = false
    var error: TranscriptionError?
}
struct EngineRawMessage {
    var id = MessageId()
    var stableId: UInt32 = 1
    var text: String
    var media: [Any] = [TelegramMediaFile()]
    var attributes: [Any] = []
    var temporary = false
}
struct EngineMessage {
    var attributes: [Any]
    init(_ raw: EngineRawMessage) { self.attributes = raw.attributes }
}
func nagramiXIsTemporaryMessage(_ message: EngineRawMessage) -> Bool { message.temporary }
// TRANSCRIPT_HELPERS

struct Edit { let text: String }
struct Attributes { var updatingMedia: Edit? }
struct Presentation { var isPreview: Bool }
struct Item { let presentationData: Presentation }
struct Arguments { let message: EngineRawMessage; let file: TelegramMediaFile }
enum State { case collapsed, expanded, inProgress }
enum NagramiXTranscriptionRuntime {
    static func hasArchivedTranscript(_ message: EngineRawMessage, context: Int, expanded: Bool) -> Bool { false }
}

func caption(_ message: EngineRawMessage, edit: Edit? = nil, preview: Bool = false) -> String {
    let item = Item(presentationData: Presentation(isPreview: preview))
    let itemAttributes = Attributes(updatingMedia: edit)
    let isFile = message.media.first is TelegramMediaFile
    // CAPTION_SELECTION
    return messageText
}

struct ContentItem { let message: EngineRawMessage }
class ChatMessageBubbleContentNode {
    var item: ContentItem?
}
final class ChatMessageTextBubbleContentNode: ChatMessageBubbleContentNode {}
final class ChatMessageFileBubbleContentNode: ChatMessageBubbleContentNode {}

func removeImmediately(_ previous: EngineRawMessage, for message: EngineRawMessage, removing node: ChatMessageBubbleContentNode) -> Bool {
    node.item = ContentItem(message: previous)
    let contentNodeMessagesAndClasses: [(EngineRawMessage, AnyClass)] = [(message, ChatMessageFileBubbleContentNode.self)]
    // CAPTION_HANDOFF
    return replacedCaption
}

func menu(_ message: EngineRawMessage) -> String {
    let messages = [message]
    let hasExpandedAudioTranscription = true
    var messageText = message.text
    // MENU_SELECTION
    return messageText
}

final class Voice {
    var audioTranscriptionState = State.collapsed
    var forcedAudioTranscriptionText: TranscribedText?
    var transcriptionDownloadMessageId: MessageId?
    var hasExpandedAudioTranscription: Bool { self.audioTranscriptionState == .expanded }
    var requests = 0
    var updateTranscriptionExpanded: ((State) -> Void)?
    func requestUpdateLayout(_ animated: Bool) {}
    func tap(_ message: EngineRawMessage) {
        let context = 1
        // CACHED_TAP
        requests += 1
    }
    func blocks(_ message: EngineRawMessage, previous: EngineRawMessage? = nil, forced: TranscribedText? = nil) -> [String] {
        let file = message.media[0] as! TelegramMediaFile
        let arguments = Arguments(message: message, file: file)
        let currentMessage: EngineRawMessage? = previous ?? message
        let currentFile = currentMessage?.media.first as? TelegramMediaFile
        let isVoice = file.isVoice
        let isInstantVideo = file.isInstantVideo
        let previousState = self.audioTranscriptionState
        if let forced { self.forcedAudioTranscriptionText = forced }
        let previousForcedText = self.forcedAudioTranscriptionText
        let previousDownloadProgress: Double? = 0.7
        let previousRequestActive = true
        // VOICE_IDENTITY
        if resetVoice {
            precondition(!isRequestActive && transcriptionDownloadProgress == nil && forcedAudioTranscriptionText == nil)
            let strongSelf = self
            strongSelf.transcriptionDownloadMessageId = currentMessage?.id
            // APPLY_REUSE
            precondition(self.audioTranscriptionState == .collapsed)
            precondition(self.forcedAudioTranscriptionText == nil && self.transcriptionDownloadMessageId == nil)
        }
        let transcribedText = nagramiXDisplayedTranscription(message, forced: forcedAudioTranscriptionText)
        var updatedAudioTranscriptionState: State?
        // STATE_TRANSITION
        let effectiveAudioTranscriptionState = updatedAudioTranscriptionState ?? audioTranscriptionState
        if let updatedAudioTranscriptionState { self.audioTranscriptionState = updatedAudioTranscriptionState }
        var texts: [String] = []
        // EXPANSION_GATE
            if case let .success(text, _) = transcribedText { texts.append(text) }
        }
        let body = caption(message)
        if !body.isEmpty { texts.append(body) }
        return texts
    }
}

@main struct VoiceDisplayChecks {
    static func main() {
        let words = "Сейчас, сейчас. Встреча в пять."
        let result = AudioTranscriptionMessageAttribute(text: words)
        let incoming = EngineRawMessage(text: words, attributes: [result])
        for _ in 0 ..< 2 {
            // A fresh instance is the second entry into the conversation.
            let row = Voice()
            for _ in 0 ..< 8 {
                precondition(row.blocks(incoming).isEmpty)
                row.tap(incoming)
                precondition(row.blocks(incoming) == [words])
                precondition(menu(incoming) == words)
                row.tap(incoming)
                precondition(row.blocks(incoming).isEmpty)
            }
            precondition(row.requests == 0 && incoming.text == words)
        }
        var original = incoming
        original.text = "Запись собрания"
        var before = incoming
        before.attributes = []
        precondition(removeImmediately(before, for: incoming, removing: ChatMessageTextBubbleContentNode()))
        precondition(!removeImmediately(before, for: incoming, removing: ChatMessageFileBubbleContentNode()))
        precondition(!removeImmediately(before, for: original, removing: ChatMessageTextBubbleContentNode()))
        before.stableId = 2
        precondition(!removeImmediately(before, for: incoming, removing: ChatMessageTextBubbleContentNode()))
        let row = Voice()
        precondition(row.blocks(original) == [original.text])
        row.audioTranscriptionState = .expanded
        precondition(row.blocks(original) == [words, original.text])
        precondition(menu(original) == original.text + "\n" + words)
        // A shared automatic translation must never replace two different strings.
        precondition(nagramiXVoiceTranslationTargets(original, automatic: "fr", inline: nil) == (nil, nil))
        precondition(nagramiXVoiceTranslationTargets(original, automatic: "fr", inline: "es") == ("es", nil))
        precondition(nagramiXVoiceTranslationTargets(incoming, automatic: "fr", inline: nil) == (nil, "fr"))
        precondition(nagramiXVoiceTranslationTargets(incoming, automatic: nil, inline: "es") == (nil, "es"))
        let withoutVoice = EngineRawMessage(text: words, media: [])
        precondition(nagramiXVoiceTranslationTargets(withoutVoice, automatic: "fr", inline: "es").caption == "es")
        precondition(caption(incoming, edit: Edit(text: "Правка")) == "Правка")
        precondition(caption(incoming, preview: true) == words)
        var other = incoming
        other.text = "  Сейчас, сейчас.\nВстреча в пять.\n"
        precondition(row.blocks(other) == [words])
        other.text = words + "!"
        precondition(caption(other) == other.text)
        for attribute in [RichTextMessageAttribute() as Any, InvertMediaMessageAttribute(), TypingDraftMessageAttribute(),
                          RestrictedContentMessageAttribute(), TextEntitiesMessageAttribute(entities: [1])] {
            other = incoming
            other.attributes.append(attribute)
            precondition(caption(other) == words)
        }
        for attributes: [Any] in [[], [AudioTranscriptionMessageAttribute(text: words, isPending: true)],
                                  [AudioTranscriptionMessageAttribute(text: words, error: .generic)],
                                  [AudioTranscriptionMessageAttribute(text: " ")]] {
            other = incoming
            other.attributes = attributes
            precondition(caption(other) == words)
        }
        other = incoming
        other.temporary = true
        precondition(caption(other) == words)
        other = incoming
        other.media = [TelegramMediaFile(isVoice: false)]
        precondition(caption(other) == words)
        other = incoming
        other.id.id = 2
        other.text = ""
        let fresh = Voice()
        var untranscribed = other
        untranscribed.attributes = []
        precondition(fresh.blocks(untranscribed).isEmpty)
        precondition(fresh.blocks(other).isEmpty)
        precondition(nagramiXVoiceTranslationTargets(other, automatic: "fr", inline: nil).transcript == "fr")
        let stale = TranscribedText.success(text: "Старый текст", isPending: false)
        for state in [State.expanded, .inProgress] {
            row.audioTranscriptionState = state
            precondition(row.blocks(other, previous: incoming, forced: stale).isEmpty)
            precondition(row.blocks(other).isEmpty)
            row.audioTranscriptionState = state
            var replaced = other
            replaced.media = [TelegramMediaFile(fileId: 2)]
            precondition(row.blocks(replaced, previous: other, forced: stale).isEmpty)
            precondition(row.blocks(replaced).isEmpty)
        }
        row.audioTranscriptionState = .inProgress
        precondition(row.blocks(other) == [words])
        precondition(row.blocks(other) == [words])
        other.media = [TelegramMediaFile(isInstantVideo: true)]
        row.audioTranscriptionState = .expanded
        precondition(row.blocks(other, previous: incoming, forced: stale) == ["Старый текст"])
        print("Voice transcript: collapsed/expanded, repeated taps, re-entry, captions, translation, menu and reused rows passed")
    }
}
