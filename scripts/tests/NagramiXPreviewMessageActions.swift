import Foundation

typealias EngineRawMessage = Int
struct ChatInterfaceForwardOptionsState {}
enum NagramiXMessageTransferMode: CaseIterable {
    case forwardWithSource, forwardWithoutSource, copyToSingleRecipient, copyAsNew
}

struct PinRequest: Equatable {
    let peerId: Int
    let messageId: Int
    let silent: Bool
    let personal: Bool
}

enum PinUpdate {
    case pin(id: Int, silent: Bool, forThisPeerOnlyIfPossible: Bool)
}

final class MetaDisposable {
    func set(_ disposable: Bool) {}
}

final class TestMessages {
    var requests: [PinRequest] = []

    func requestUpdatePinnedMessage(peerId: Int, update: PinUpdate) -> TestMessages {
        switch update {
        case let .pin(id, silent, personal):
            self.requests.append(PinRequest(peerId: peerId, messageId: id, silent: silent, personal: personal))
        }
        return self
    }

    func startStrict(completed: () -> Void) -> Bool {
        completed()
        return true
    }
}

final class TestContent {
    var scrolledToMessageIdValue: Int? = 10
}

struct TestEngine {
    let messages = TestMessages()
}

struct TestContext {
    let engine = TestEngine()
}

final class ChatControllerImpl {
    let nagramiXReadHistoryDisabled: Bool
    var replacement: ChatControllerImpl?
    let context = TestContext()
    var unpinMessageDisposable: MetaDisposable?
    var contentData: TestContent? = TestContent()
    var pickerModes: [NagramiXMessageTransferMode] = []
    var commits = 0

    init(preview: Bool) {
        self.nagramiXReadHistoryDisabled = preview
    }

    func nagramiXCommitReadOnlyPreview(contextAlreadyDismissed: Bool = false, completion: (ChatControllerImpl) -> Void) -> Bool {
        guard self.nagramiXReadHistoryDisabled else { return false }
        self.commits += 1
        if let replacement = self.replacement {
            completion(replacement)
        }
        return true
    }

    func canRead(inForeground: Bool, globallyEnabled: Bool, hasBrowserOrWebAppInFront: Bool, chatReadsHeld: Bool) -> Bool {
        // READ_PERMISSION
        // READ_GATE
    }

    // FORWARD_GATE
        self.pickerModes.append(transferMode)
    }

    func pin(notify: Bool, personal: Bool) {
        let currentPeerId = 7
        let messageId = 12
        // PIN_ACTION
        pinAction(notify, personal)
    }
}

@main struct PreviewMessageActionsTests {
    static func main() {
        let preview = ChatControllerImpl(preview: true)
        let active = ChatControllerImpl(preview: false)
        preview.replacement = active

        for mode in NagramiXMessageTransferMode.allCases {
            preview.forwardMessages(messages: [12], resetCurrent: false, transferMode: mode)
        }
        precondition(preview.pickerModes == [.forwardWithoutSource, .copyToSingleRecipient, .copyAsNew])
        precondition(active.pickerModes == [.forwardWithSource] && preview.commits == 1)

        for globallyEnabled in [false, true] {
            precondition(!preview.canRead(inForeground: true, globallyEnabled: globallyEnabled, hasBrowserOrWebAppInFront: false, chatReadsHeld: false))
            precondition(active.canRead(inForeground: true, globallyEnabled: globallyEnabled, hasBrowserOrWebAppInFront: false, chatReadsHeld: false) == globallyEnabled)
        }
        precondition(!active.canRead(inForeground: true, globallyEnabled: true, hasBrowserOrWebAppInFront: true, chatReadsHeld: false))
        precondition(!active.canRead(inForeground: true, globallyEnabled: true, hasBrowserOrWebAppInFront: false, chatReadsHeld: true))

        preview.pin(notify: false, personal: false)
        preview.pin(notify: true, personal: true)
        precondition(preview.commits == 1 && active.context.engine.messages.requests.isEmpty)
        precondition(preview.context.engine.messages.requests == [
            PinRequest(peerId: 7, messageId: 12, silent: true, personal: false),
            PinRequest(peerId: 7, messageId: 12, silent: false, personal: true),
        ])
        preview.pin(notify: true, personal: false)
        precondition(preview.context.engine.messages.requests.count == 2 && preview.commits == 2)
        precondition(active.context.engine.messages.requests == [
            PinRequest(peerId: 7, messageId: 12, silent: false, personal: false),
        ])
        precondition(active.contentData?.scrolledToMessageIdValue == nil)

        preview.replacement = nil
        preview.pin(notify: true, personal: false)
        precondition(preview.context.engine.messages.requests.count == 2 && active.context.engine.messages.requests.count == 1)

        active.pin(notify: true, personal: false)
        precondition(active.context.engine.messages.requests.count == 2 && active.commits == 0)
        print("Preview actions: picker routing, persistent read gate and pin routing passed")
    }
}
