@main
struct LongScreenshotTests {
    static func main() {
        typealias RangeState = NagramiXShotRange<Int>
        BridgeFixture.test()
        var session = RangeState(first: 13, last: 70)
        precondition(session.advance(Array(0...30)) == 13..<31)
        precondition(session.advance(Array(31...60)) == nil) // missing overlap
        precondition(session.advance([30,31,31]) == nil)
        precondition(session.advance([30,32,31]) == nil)
        precondition(session.advance(Array(12...30)) == nil) // stalled page
        precondition(session.cursor == 30)
        precondition(session.advance(Array(20...54)) == 11..<35)
        precondition(session.advance(Array(45...90)) == 10..<26) // new messages excluded
        precondition(session.cursor == 70 && session.advance([70,71]) == nil)
        var one = RangeState(first: 7, last: 7)
        precondition(one.advance([4,7,9]) == 1..<2)
        var deleted = RangeState(first: 33, last: 36)
        precondition(deleted.advance([32,34,35,36]) == nil)
        var long = RangeState(first: 1, last: 10000)
        var result: [Int] = []
        while long.cursor != long.last {
            let from = (long.cursor ?? 1) - 5
            let page = Array(from...(from + 48))
            guard let slice = long.advance(page) else { fatalError("page did not advance") }
            result += page[slice]
        }
        precondition(result == Array(1...10000))
        let edges: [CGFloat] = [80, 129, 440, 523, 980]
        for (i, bottom) in edges.enumerated() {
            precondition(RangeState.boundary(edges, at: bottom) == i)
            precondition(RangeState.boundary(edges, at: bottom - 1) == max(0, i - 1))
            precondition(RangeState.boundary(edges, at: bottom - 1, nearest: true) == i)
        }
        precondition(RangeState.boundary(edges, at: 10000) == 4)
        precondition(RangeState.boundary(edges, at: -100) == 0)
        precondition(RangeState.pngScale(width: 390, height: 2077) == 2)
        precondition(RangeState.pngScale(width: 390, height: 13000) == 1)
        precondition(RangeState.pngScale(width: 390, height: 18000) == nil)
        precondition(RangeState.pngScale(width: 1024, height: 16384) == nil)
        precondition(RangeState.pngScale(width: 0, height: 100) == nil)
        print("Long screenshot: fixed end, overlap, holes, 10,000 rows, reverse selection and PDF fallback passed")
    }
}

// Run the actual bridge lifecycle with a single scene and a fake notification
// registry. UIKit decides when to request a PDF on the device.
private final class Scene {
    var screenshotService: Scene? { self }
    var windowScene: Scene? { self }
    var window: Scene? { self }
    var view: Scene { self }
    var viewIfLoaded: Scene? { self }
    var nagramiXAllowsLongShot = true
    weak var delegate: AnyObject?
}

private enum UIApplication {
    static let userDidTakeScreenshotNotification = "capture"
    static let didBecomeActiveNotification = "active"
}

private final class ShotNotifications {
    static let `default` = ShotNotifications()
    var names: [String] = []
    func addObserver(_ observer: AnyObject, selector: String, name: String, object: Any?) {
        names.append(name)
    }
    func removeObserver(_ observer: AnyObject, name: String, object: Any?) {
        names.removeAll { $0 == name }
    }
    func removeObserver(_ observer: AnyObject) { names.removeAll() }
}

private enum NagramiXTabSettings {
    static var longScreenshotEnabled = false
}

private final class PendingPDF {
    var visibleRect = CGRect(x: 0, y: 0, width: 390, height: 800)
    var cancelled = false
    func cancel() { cancelled = true }
}

private final class BridgeFixture {
    weak var chat: Scene?
    private var listening = false
    private var hint = false
    private var job: PendingPDF?
    private var completion: ((Data?, Int, CGRect) -> Void)?
    private var deadline: DispatchWorkItem?
    private func removeHint() { hint = false }

    // INSERT_BRIDGE_METHODS

    static func test() {
        let scene = Scene()
        let otherOwner = NSObject()
        let bridge = BridgeFixture()
        bridge.chat = scene
        let notifications = ShotNotifications.default
        bridge.refresh()
        precondition(!bridge.listening && notifications.names.isEmpty && scene.delegate == nil)
        NagramiXTabSettings.longScreenshotEnabled = true
        scene.delegate = otherOwner
        bridge.refresh()
        precondition(scene.delegate === otherOwner)
        scene.delegate = nil
        bridge.refresh()
        bridge.refresh()
        precondition(scene.delegate === bridge && notifications.names == ["capture", "active"])
        bridge.hint = true
        let pending = PendingPDF()
        bridge.job = pending
        var replies = 0
        bridge.completion = { data, page, rect in
            precondition(data == nil && page == 0 && rect == .zero)
            replies += 1
        }
        NagramiXTabSettings.longScreenshotEnabled = false
        bridge.refresh()
        bridge.finish(Data([1])) // late encode
        precondition(!bridge.listening && notifications.names.isEmpty && scene.delegate == nil)
        precondition(!bridge.hint && pending.cancelled && replies == 1)
        NagramiXTabSettings.longScreenshotEnabled = true
        scene.nagramiXAllowsLongShot = false
        bridge.refresh()
        precondition(scene.delegate == nil)
        scene.nagramiXAllowsLongShot = true
        bridge.refresh()
        precondition(scene.delegate === bridge)
        scene.delegate = otherOwner
        bridge.invalidate()
        precondition(bridge.chat == nil && notifications.names.isEmpty && scene.delegate === otherOwner)
        print("Long screenshot bridge: OFF, re-enable, cancellation, single completion and delegate ownership passed")
    }
}
