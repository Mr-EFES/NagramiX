import Foundation

public class ViewController {}
// CHAT_PROTOCOL
struct AccountContext {}
struct ContainedViewLayoutTransition {}
enum ChatLoadingMessageSubject { case generic }
enum EngineMessage { typealias Id = Int }

final class ChatPanelInterfaceInteraction {
    // INTERACTION_MEMBERS

    init(controller: ViewController, onNavigate: @escaping (Int) -> Void, onClose: @escaping () -> Void) {
        self.chatController = { controller }
        self.navigateToMessage = { id, _, _, _ in onNavigate(id) }
        self.setupEditMessage = { id, _ in precondition(id == nil); onClose() }
    }
}

struct EditMessage { let messageId: EngineMessage.Id }
struct InterfaceState { var editMessage: EditMessage?; var postSuggestionState: Int? }
struct ChatLocation { let peerId: Int? = 1 }
enum EditContent { case plaintext; case media(Set<Int>) }
struct EditState { let content: EditContent; let mediaReference: Int? }
struct ChatPresentationInterfaceState {
    var interfaceState: InterfaceState
    var editMessageState: EditState?
    let chatLocation = ChatLocation()
}

final class ChatControllerImpl: ViewController, ChatController {
    var presentationInterfaceState: ChatPresentationInterfaceState
    private(set) var replacements: [EngineMessage.Id] = []

    init(_ state: ChatPresentationInterfaceState) {
        self.presentationInterfaceState = state
    }

    // PRESENT_HEADER
    { self.replacements.append(messageId) }

    // DISCARD_HEADER
    {
        guard let editState = self.presentationInterfaceState.editMessageState, editState.mediaReference != nil else { return false }
        self.presentationInterfaceState.editMessageState = EditState(content: editState.content, mediaReference: nil)
        return true
    }
}

struct ChatInputMessageAccessoryPanel {
    struct Edit { let id: Int; let message: Int?; let replacement: Int?; let canReplace: Bool; let isExpanded: Bool }
    enum Contents { case edit(Edit) }
    let context: AccountContext
    let contents: Contents
    let chatPeerId: Int?
    let action: (Int) -> Void
    let dismiss: (Int) -> Void
}

// ACCESSORY

func composer(context: AccountContext, chatPresentationInterfaceState: ChatPresentationInterfaceState, interfaceInteraction: ChatPanelInterfaceInteraction?) -> ChatInputMessageAccessoryPanel? {
    // COMPOSER_CALL
}

struct ExpandedEditor {
    let context: AccountContext
    let interfaceInteraction: ChatPanelInterfaceInteraction?

    func panel(state: ChatPresentationInterfaceState, controller: ChatControllerImpl) -> ChatInputMessageAccessoryPanel? {
        // EXPANDED_CALL
    }
}

@main struct ControllerBoundaryCheck {
    static func main() {
        let context = AccountContext()
        let original = ChatPresentationInterfaceState(interfaceState: InterfaceState(editMessage: EditMessage(messageId: 7)),
                                                      editMessageState: EditState(content: .media([1]), mediaReference: 8))
        let controller = ChatControllerImpl(original)
        var navigated: [Int] = []
        var closed = 0
        let interaction = ChatPanelInterfaceInteraction(controller: controller, onNavigate: { navigated.append($0) }, onClose: { closed += 1 })
        let ordinary = composer(context: context, chatPresentationInterfaceState: original, interfaceInteraction: interaction)!
        let editor = ExpandedEditor(context: context, interfaceInteraction: interaction)
        let expanded = editor.panel(state: original, controller: controller)!
        ordinary.action(0)
        expanded.action(0)
        precondition(controller.replacements == [7, 7] && navigated.isEmpty)
        ordinary.dismiss(0)
        precondition(controller.presentationInterfaceState.editMessageState?.mediaReference == nil && closed == 0)
        expanded.dismiss(0)
        precondition(closed == 0)
        ordinary.dismiss(0)
        precondition(closed == 1)
        controller.presentationInterfaceState.interfaceState.editMessage = EditMessage(messageId: 99)
        ordinary.dismiss(0)
        precondition(closed == 1)
        var textOnly = original
        textOnly.editMessageState = EditState(content: .plaintext, mediaReference: nil)
        composer(context: context, chatPresentationInterfaceState: textOnly, interfaceInteraction: interaction)?.action(0)
        precondition(navigated == [7])
        withExtendedLifetime(editor) {}
        print("Both edit accessory callers, replacement, cancel and stale message guards passed")
    }
}
