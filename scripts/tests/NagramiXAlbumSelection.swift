import Foundation

public typealias MessageId = Int
enum EngineMessage { typealias Id = MessageId }
enum Transition { case immediate }
enum NoError {}
enum Subject { case messageOptions }

struct Signal<Value, Failure> { let value: Value }
infix operator |>
func |> <Value, Output>(value: Value, transform: (Value) -> Output) -> Output { transform(value) }
func map<Input, Output, Failure>(_ transform: @escaping (Input) -> Output) -> (Signal<Input, Failure>) -> Signal<Output, Failure> {
    { Signal(value: transform($0.value)) }
}

enum UIAccessibility {
    enum Notification { case announcement }
    static func post(notification: Notification, argument: NSString) {}
}

let album = [11, 12, 13, 14, 15]
// ARCHIVE_PLAN
struct Messages {
    func nagramiXArchivePostDeletionPlan(messageIds: Set<MessageId>, localCandidates: Set<MessageId>) -> Signal<NagramiXArchivePostDeletionPlan, NoError> {
        Signal(value: NagramiXArchivePostDeletionPlan(nativeMessageIds: [11, 12, 13], localMessageIds: [14, 15], liveMessageIds: [11, 12, 13], permanentLocalIds: [15]))
    }
}

struct SelectionState { let selectedIds: Set<MessageId> }
struct InterfaceState {
    var selectionState: SelectionState?
    func withToggledSelectedMessages(_ ids: [MessageId], value: Bool) -> Self {
        let current = selectionState?.selectedIds ?? []
        return InterfaceState(selectionState: SelectionState(selectedIds: value ? current.union(ids) : current.subtracting(ids)))
    }
}
struct PresentationInterfaceState {
    var interfaceState = InterfaceState()
    func updatedInterfaceState(_ update: (InterfaceState) -> InterfaceState) -> Self {
        PresentationInterfaceState(interfaceState: update(interfaceState))
    }
}
struct Strings {
    func VoiceOver_Chat_MessagesSelected(_ count: Int32) -> String { "Selected \(count)" }
}

final class ChatController {
    struct Context { let engine = Engine() }
    struct Engine { let messages = Messages() }
    struct PresentationData { let strings = Strings() }
    let context = Context()
    let presentationData = PresentationData()
    var presentationInterfaceState = PresentationInterfaceState()
    var subject: Subject?
    var isNodeLoaded = true
    var nagramiXSelectedAuthorMessageIds: Set<MessageId>?
    var selectedIds: Set<MessageId> { presentationInterfaceState.interfaceState.selectionState?.selectedIds ?? [] }

    func presentVoiceMessageDiscardAlert(action: () -> Void, alertAction: () -> Void, delay: Bool) -> Bool {
        action()
        return false
    }
    func nagramiXCommitMessageSelection(_ ids: [MessageId], completion: (Transition) -> Void) {
        presentationInterfaceState.interfaceState.selectionState = SelectionState(selectedIds: selectedIds.union(ids))
        completion(.immediate)
    }
    func updateChatPresentationInterfaceState(animated: Bool, interactive: Bool, _ update: (PresentationInterfaceState) -> PresentationInterfaceState) {
        presentationInterfaceState = update(presentationInterfaceState)
    }
    // This adapter deliberately expands IDs if the old archive selection call reappears.
    func nagramiXPostSelectionIds(_ ids: [MessageId]) -> [MessageId] {
        ids.contains(where: Set(album).contains) ? Array(Set(ids).union(album)) : ids
    }
    func select(_ ids: [MessageId]) {
        let beginMessageSelection: ([MessageId], @escaping (Transition) -> Void) -> Void = /* BEGIN_SELECTION */
        beginMessageSelection(ids, { _ in })
    }
    func toggle(_ ids: [MessageId], _ value: Bool) {
        // TOGGLE_SELECTION
        nagramiXInteractionToggleMessagesSelection(ids, value)
    }
    // DELETION_PLAN
    func deletion(_ ids: Set<MessageId>, wholeAlbum: Bool) -> NagramiXArchivePostDeletionPlan {
        nagramiXDeletionPlan(messageIds: ids, localCandidates: ids, includeAlbum: wholeAlbum).value
    }
}

@main
struct AlbumSelectionTests {
    static func main() {
        let chat = ChatController()
        chat.select([13])
        precondition(chat.selectedIds == [13], "Select must keep only the touched tile")
        chat.toggle([15], true)
        precondition(chat.selectedIds == [13, 15], "A second tile must be added independently")
        chat.toggle([13], false)
        precondition(chat.selectedIds == [15], "Clearing one tile must preserve other checks")
        chat.presentationInterfaceState = PresentationInterfaceState()
        chat.select(album)
        precondition(chat.selectedIds == Set(album), "Select All must select the five visible items")
        chat.toggle([14], false)
        precondition(chat.selectedIds == [11, 12, 13, 15], "Select All still allows single-tile deselection")
        chat.presentationInterfaceState = PresentationInterfaceState()
        chat.select([13, 90])
        chat.subject = .messageOptions
        chat.toggle(album, false)
        precondition(chat.selectedIds == [90], "Only selected members count toward the minimum selection")
        chat.toggle([90], false)
        precondition(chat.selectedIds == [90], "Message Options keeps at least one selection")

        let selected = chat.deletion([13, 15, 99], wholeAlbum: false)
        precondition(selected.nativeMessageIds == [13] && selected.liveMessageIds == [13])
        precondition(selected.localMessageIds == [15] && selected.permanentLocalIds == [15])
        let whole = chat.deletion([13], wholeAlbum: true)
        precondition(whole.nativeMessageIds == [11, 12, 13] && whole.localMessageIds == [14, 15])
        print("Album selection: focused tile, all five, independent toggles, selected deletion and whole-post deletion passed")
    }
}
