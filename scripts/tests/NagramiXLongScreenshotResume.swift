// Exercise the app's notification / PDF ordering and ownership without a UIKit window.
private enum EngineMessage { typealias Index = Int }
private typealias EngineRawMessage = Int
private typealias ShotLiveRow = Int

private final class ChatControllerImpl {
    var viewIfLoaded: ChatControllerImpl? { self }
    var view: ChatControllerImpl { self }
    var window: ChatControllerImpl? { self }
    var rootViewController: ChatControllerImpl? { self }
    var presentedViewController: NagramiXShotEditor?
    var nagramiXAllowsLongShot = true
    var isKeyWindow = true
    var visible = true
    var first = 5
    func traceVisibility() -> Bool { visible }
    func endEditing(_ value: Bool) { precondition(value) }
    func present(_ editor: NagramiXShotEditor, animated: Bool) {
        precondition(presentedViewController == nil && animated)
        presentedViewController = editor
    }
}
private enum NagramiXLongShotBridge {
    static func allowed(_ index: Int) -> Bool { index > 0 }
}
private final class NagramiXShotJob {
    weak var owner: ChatControllerImpl?
    let first: Int
    let sample: Int?
    var cancelled = false
    var valid: Bool { owner?.nagramiXAllowsLongShot == true && !cancelled }

    init?(_ chat: ChatControllerImpl, start: Int, fromScreen: Bool, frame: [Int: Int]?) {
        precondition(fromScreen)
        owner = chat
        first = start
        sample = frame?[start]
    }

    func cancel() { cancelled = true }
}
private final class NagramiXShotEditor {
    enum Style { case overFullScreen }
    var modalPresentationStyle: Style?
    let job: NagramiXShotJob
    init(_ job: NagramiXShotJob) { self.job = job }
}
private final class Banner {
    func removeFromSuperview() {}
}
@main private final class Resume {
    private var chat: ChatControllerImpl?
    private weak var window: ChatControllerImpl?
    private var start: ((ChatControllerImpl) -> Int?)? = { $0.first }
    private var pending: NagramiXShotJob?
    private var timer: Foundation.Timer?
    private var expiry: DispatchWorkItem?
    private var notified = false
    private var shown = false
    private var seconds: Double = 0
    private let banner = Banner()
    private func expires(after seconds: Double) { self.seconds = seconds }
    private func isTopmostChatController(_ chat: ChatControllerImpl) -> Bool { chat.visible }
    private func update() {}

    // INSERT_RESUME_METHODS

    static func main() {
        let prompt = Resume()
        let scene = ChatControllerImpl()
        prompt.chat = scene
        prompt.anchor(scene, start: 5, frame: [5: 55])
        let first = prompt.pending!
        precondition(!prompt.notified && prompt.seconds == 3 && prompt.timer == nil)
        scene.isKeyWindow = false
        prompt.captured()
        precondition(prompt.pending === first && prompt.notified && prompt.seconds == 90)
        let timer = prompt.timer!
        precondition(timer.isValid)
        scene.isKeyWindow = true
        scene.first = 7
        prompt.resume()
        precondition(scene.presentedViewController?.job === first && first.valid)
        precondition(!timer.isValid && prompt.timer == nil)
        precondition(first.first == 5 && first.sample == 55 && prompt.pending == nil)
        prompt.captured()
        precondition(prompt.pending == nil)
        scene.presentedViewController = nil
        prompt.captured()
        let next = prompt.pending!
        // A late PDF callback must not supersede an already displayed offer.
        prompt.shown = true
        prompt.anchor(scene, start: 7, frame: [7: 77])
        precondition(prompt.pending === next && prompt.notified && prompt.shown && !next.cancelled)
        scene.first = 8
        prompt.captured()
        precondition(next.cancelled && prompt.pending?.first == 8 && prompt.notified)
        prompt.clear()
        precondition(prompt.pending == nil && !prompt.notified)
        scene.first = -1
        prompt.captured()
        precondition(prompt.pending == nil)
        scene.first = 9
        prompt.captured()
        let stale = prompt.pending!
        scene.nagramiXAllowsLongShot = false
        prompt.resume()
        precondition(stale.cancelled && scene.presentedViewController == nil)
        scene.nagramiXAllowsLongShot = true
        prompt.captured()
        let wrongWindow = prompt.pending!
        prompt.chat = ChatControllerImpl()
        prompt.resume()
        precondition(wrongWindow.cancelled && prompt.chat?.presentedViewController == nil)
        print("PASS: shutter and notification order, late PDF, consecutive shots, dismissal, cached frame, disabled feature and scene change")
    }
}
