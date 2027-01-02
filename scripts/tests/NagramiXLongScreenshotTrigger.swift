// Host adapters for the actual screenshot notification, presentation and cleanup.
private struct EngineRawMessage {
    let peerId: Int
    let index: Int
    var id: Self { self }
}
private enum UIApplication {
    enum Phase { case active, inactive }
    static var applicationState = Phase.active
    static var shared: UIApplication.Type { self }
}
private final class Scene {
    enum Phase { case foregroundActive, foregroundInactive, background }
    var activationState = Phase.foregroundActive
    var windows: [UIWindow] = []
}
private final class UIWindow {
    var rootViewController: Root? = Root()
    var isKeyWindow = true
    let windowScene: Scene? = Scene()
}
private final class Root {
    var presentedViewController: NagramiXShotEditor?
    var presentations = 0
    func present(_ editor: NagramiXShotEditor, animated: Bool) {
        precondition(animated && presentedViewController == nil && editor.modalPresentationStyle == .overFullScreen)
        presentations += 1
        presentedViewController = editor
    }
}
private final class NagramiXShotEditor {
    enum Style { case overFullScreen }
    var modalPresentationStyle: Style?
    let job: NagramiXShotJob
    init(_ job: NagramiXShotJob) { self.job = job }
}
private final class NagramiXShotJob {
    weak var chat: ChatControllerImpl?
    let start: EngineRawMessage
    let fromScreen: Bool
    var cancelled = false
    var valid: Bool { !cancelled && chat?.nagramiXAllowsLongShot == true && chat?.peerId == start.peerId }
    init?(_ chat: ChatControllerImpl, start: EngineRawMessage, fromScreen: Bool = false) {
        self.chat = chat
        self.start = start
        self.fromScreen = fromScreen
        chat.jobs += 1
    }
    func cancel() { cancelled = true }
}
private func isTopmostChatController(_ chat: ChatControllerImpl) -> Bool { chat.topViewController === chat }

private final class ChatControllerImpl {
    var nagramiXAllowsLongShot = true
    var peerId = 42
    var jobs = 0
    var visible = true
    var onTop = true
    var chatLocation: ChatControllerImpl { self }
    var view: ChatControllerImpl { self }
    var window: UIWindow? = UIWindow()
    var viewIfLoaded: ChatControllerImpl? { self }
    var effectiveNavigationController: ChatControllerImpl? { self }
    var topViewController: ChatControllerImpl? { onTop ? self : nil }
    func traceVisibility() -> Bool { visible }
    func endEditing(_ value: Bool) { precondition(value) }

    // INSERT_CHAT_METHODS
}

#if CONTEXT_ONLY
@main
private enum NagramiXLongShotBridge {
    static func allowed(_ message: EngineRawMessage) -> Bool { message.index > 0 }

    static func main() {
        let chat = ChatControllerImpl()
        let root = chat.window!.rootViewController!
        let selected = EngineRawMessage(peerId: 42, index: 7)
        chat.nagramiXAllowsLongShot = false
        chat.nagramiXStartLongShot(from: selected)
        chat.nagramiXAllowsLongShot = true
        chat.onTop = false
        chat.nagramiXStartLongShot(from: selected)
        chat.onTop = true
        chat.nagramiXStartLongShot(from: EngineRawMessage(peerId: 40, index: 7))
        chat.nagramiXStartLongShot(from: EngineRawMessage(peerId: 42, index: -1))
        precondition(chat.jobs == 0)
        chat.nagramiXStartLongShot(from: selected)
        chat.nagramiXStartLongShot(from: selected)
        precondition(root.presentations == 1 && chat.jobs == 1)
        precondition(root.presentedViewController?.job.start.index == 7)
        print("Context menu only, selected message, stale chats, disabled setting, privacy and duplicate taps passed")
    }
}
#else
@main
private final class NagramiXLongShotBridge {
    private weak var chat: ChatControllerImpl?
    private weak var window: UIWindow?
    private var pending: NagramiXShotJob?
    private var expiry: DispatchWorkItem?
    private var start = 10
    private func firstVisible(in chat: ChatControllerImpl) -> EngineRawMessage? {
        return EngineRawMessage(peerId: chat.peerId, index: start)
    }
    static func allowed(_ message: EngineRawMessage) -> Bool { message.index > 0 }

    // INSERT_TRIGGER_METHODS

    static func main() {
        let chat = ChatControllerImpl()
        let window = chat.window!
        let scene = window.windowScene!
        let root = window.rootViewController!
        let bridge = NagramiXLongShotBridge()
        bridge.chat = chat
        bridge.refresh()
        precondition(chat.jobs == 0)
        chat.nagramiXAllowsLongShot = false
        bridge.captured()
        chat.nagramiXAllowsLongShot = true
        chat.visible = false
        bridge.captured()
        chat.visible = true
        scene.activationState = .background
        bridge.captured()
        scene.activationState = .foregroundActive
        window.isKeyWindow = false
        bridge.captured()
        window.isKeyWindow = true
        bridge.start = -1
        bridge.captured()
        precondition(chat.jobs == 0)
        bridge.start = 7
        scene.activationState = .foregroundInactive
        UIApplication.applicationState = .inactive
        bridge.captured()
        let frozen = bridge.pending!
        let expiry = bridge.expiry!
        bridge.start = 9
        bridge.captured()
        bridge.refresh()
        precondition(chat.jobs == 1 && root.presentations == 0)
        UIApplication.applicationState = .active
        scene.activationState = .foregroundActive
        bridge.refresh()
        bridge.refresh()
        bridge.captured()
        precondition(root.presentations == 1 && chat.jobs == 1 && expiry.isCancelled)
        precondition(root.presentedViewController?.job === frozen && frozen.valid)
        precondition(frozen.start.index == 7 && frozen.fromScreen && bridge.pending == nil)
        root.presentedViewController = nil

        for reason in 0..<7 {
            bridge.captured()
            let pending = bridge.pending!
            switch reason {
            case 0: chat.onTop = false
            case 1: chat.nagramiXAllowsLongShot = false
            case 2: chat.window = UIWindow()
            case 3: chat.peerId += 1
            case 4: bridge.expiry!.perform()
            case 5: bridge.clear()
            default: chat.visible = false
            }
            bridge.refresh()
            precondition(bridge.pending == nil && pending.cancelled && root.presentations == 1)
            chat.nagramiXAllowsLongShot = true
            chat.onTop = true
            chat.window = window
            chat.visible = true
        }
        let menu = EngineRawMessage(peerId: chat.peerId, index: 88)
        chat.nagramiXStartLongShot(from: menu)
        precondition(root.presentations == 2 && root.presentedViewController?.job.fromScreen == false)
        precondition(root.presentedViewController?.job.start.index == 88)
        root.presentedViewController = nil
        bridge.captured()
        let last = bridge.pending!
        bridge.invalidate()
        bridge.refresh()
        precondition(last.cancelled && root.presentations == 2 && bridge.chat == nil)
        print("PASS: common editor, screenshot, menu, active scene, duplicate prevention, stale jobs and privacy")
    }
}
#endif
