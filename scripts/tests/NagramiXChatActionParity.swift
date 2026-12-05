import Foundation

struct NagramiXTranslationConfiguration {
    var enabled: Bool
    var showsTranslateButton: Bool
}

struct NagramiXTabSettings {
    static var current = Self()
    static var doubleTapEditEnabled = true
    var showForwardWithoutAuthor = true
    var showBroadcastMessages = true
    var showDeletedMessages = true
}

struct PeerId: Equatable { var namespace: Int }
struct MessageId: Equatable { let peerId: PeerId; let namespace: Int; let id: Int }
struct EngineRawMessage {
    let id: MessageId
    var groupingKey: Int64? = 10
    var threadId: Int64? = 11
    var containsSecretMedia = false
    var nagramiXRequiresFreeContentCopy = false
    var ordinary = true
    var editable = true
    var attributes: [Any] = []
    var media: [Any] = []
}
typealias Message = EngineRawMessage
func nagramiXCanProcessOrdinaryMessage(_ m: Message) -> Bool { m.ordinary }
class TelegramChannel {}
class TelegramMediaAction {}
class TelegramMediaTodo {}
class NagramiXArchivedMessageAttribute {}
enum Namespaces {
    enum Peer { static let CloudGroup = 5 }
    enum Message { static let Cloud = 0 }
}
struct EngineConfiguration { struct Limits { init(_ value: Int) {} } }
struct LimitsBox { func with<T>(_ f: (Int) -> T) -> T { f(0) } }
struct Context { var currentLimitsConfiguration = LimitsBox() }
func canEditMessage(context: Context, limitsConfiguration: EngineConfiguration.Limits, message: Message) -> Bool { message.editable }
enum Mode { enum Standard { case previewing, normal }; case standard(Standard) }
enum Subject { case pinnedMessages, regular }
struct ChatState {
    struct InterfaceState { var selectionState: Int? }
    struct RenderedPeer { var peer: Any? }
    var mode: Mode = .standard(.normal)
    var subject: Subject = .regular
    var interfaceState = InterfaceState()
    var renderedPeer: RenderedPeer?
}
class Interaction {
    var edited: [MessageId] = []
    var todos: [MessageId] = []
    func setupEditMessage(_ id: MessageId, _ completion: (Bool) -> Void) { edited.append(id) }
    func editTodoMessage(_ id: MessageId, _ item: Int?, _ completed: Bool) { todos.append(id) }
}
class ControllerInteraction { var nagramiXEditMessageOnDoubleTap: (Message) -> Bool = { _ in false } }
class Controller {
    var context = Context()
    var nagramiXReadHistoryDisabled = false
    var isNodeLoaded = true
    var presentationInterfaceState = ChatState()
    var interfaceInteraction: Interaction? = Interaction()
    func connect(_ controllerInteraction: ControllerInteraction) {
        // DOUBLE_TAP
    }
}
// TRANSLATION_PANEL
// WHOLE_POST

struct InputPanelLayout {
    typealias ChatInputPanelNode = Int
    let controller: Controller?

    func check(expectedPrimary: Int?, expectedSecondary: Int?, expectedCalls: Int) {
        var calls = 0
        func nativePanels() -> NativeInputPanelResult {
            calls += 1
            return (1, 2)
        }
        // INPUT_PANELS
        precondition(inputPanelNodes.primary == expectedPrimary)
        precondition(inputPanelNodes.secondary == expectedSecondary)
        precondition(calls == expectedCalls)
    }
}

@main enum Tests {
    static func main() {
        for enabled in [false, true] {
            for button in [false, true] {
                precondition(nagramiXTranslationPanelAllowed(.init(enabled: enabled, showsTranslateButton: button)) == (!enabled || button))
            }
        }
        let controller = Controller(), interaction = ControllerInteraction()
        let panels = InputPanelLayout(controller: controller)
        panels.check(expectedPrimary: 1, expectedSecondary: 2, expectedCalls: 1)
        controller.nagramiXReadHistoryDisabled = true
        panels.check(expectedPrimary: nil, expectedSecondary: nil, expectedCalls: 0)
        controller.nagramiXReadHistoryDisabled = false
        InputPanelLayout(controller: nil).check(expectedPrimary: 1, expectedSecondary: 2, expectedCalls: 1)
        controller.connect(interaction)
        let message = Message(id: .init(peerId: .init(namespace: 1), namespace: 0, id: 1))
        precondition(interaction.nagramiXEditMessageOnDoubleTap(message))
        var todo = message
        todo.media = [TelegramMediaTodo()]
        precondition(interaction.nagramiXEditMessageOnDoubleTap(todo))
        var blocked = message
        blocked.editable = false
        precondition(!interaction.nagramiXEditMessageOnDoubleTap(blocked))
        blocked = message
        blocked.attributes = [NagramiXArchivedMessageAttribute()]
        precondition(!interaction.nagramiXEditMessageOnDoubleTap(blocked))
        controller.presentationInterfaceState.interfaceState.selectionState = 1
        precondition(!interaction.nagramiXEditMessageOnDoubleTap(message))
        controller.presentationInterfaceState.interfaceState.selectionState = nil
        controller.presentationInterfaceState.mode = .standard(.previewing)
        precondition(!interaction.nagramiXEditMessageOnDoubleTap(message))
        controller.presentationInterfaceState.mode = .standard(.normal)
        NagramiXTabSettings.doubleTapEditEnabled = false
        precondition(!interaction.nagramiXEditMessageOnDoubleTap(message))
        precondition(controller.interfaceInteraction?.edited == [message.id] && controller.interfaceInteraction?.todos == [todo.id])

        let sibling = Message(id: .init(peerId: message.id.peerId, namespace: message.id.namespace, id: 2))
        var protected = Message(id: .init(peerId: message.id.peerId, namespace: message.id.namespace, id: 3))
        protected.ordinary = false
        var otherThread = sibling
        otherThread.threadId = 12
        checkMessageContextActions(message, sibling: sibling, otherThread: otherThread)
        let album = [otherThread, message, protected, sibling]
        precondition(nagramiXWholePostMessages(message, messages: album).map(\.id) == [message.id, protected.id, sibling.id])
        NagramiXTabSettings.current.showDeletedMessages = false
        precondition(nagramiXWholePostMessages(message, messages: album).map(\.id) == [message.id])
        print("Verified input panels, translation settings, double-tap dispatch and scoped album selection")
    }
}
