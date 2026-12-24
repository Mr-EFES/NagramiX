@main
struct LongScreenshotTests {
    static func overview(count: Int) {
        typealias State = NagramiXShotRange<Int>
        var edges = [CGFloat]()
        let heights: [CGFloat] = [58, 96, 142, 63, 180, 41, 58, 72]
        for i in 0 ..< count { edges.append((edges.last ?? 0) + heights[i % heights.count]) }
        let scale = 700 / edges.last!
        edges.append(edges.last! + 180) // already loaded, outside of the selection
        let strips = State.strips(edges, count: count, scale: scale)
        var next = 0
        for range in strips {
            precondition(range.lowerBound == next && range.count <= 256 && !range.isEmpty)
            let top = next == 0 ? 0 : edges[next - 1]
            let span = edges[range.upperBound - 1] - top
            let height = State.stripHeight(count: range.count, span: span, width: max(32, ceil(780 * scale)), sourceWidth: 390)
            var pixel = 0
            for i in range {
                let proposed = (edges[i] - top) * CGFloat(height) / span
                let end = State.pixelEnd(proposed: proposed, previous: pixel, remaining: range.upperBound - i - 1, total: height)
                precondition(end > pixel && end <= height)
                pixel = end
                next += 1
            }
            precondition(pixel == height)
        }
        precondition(next == count)
    }

    static func main() {
        typealias RangeState = NagramiXShotRange<Int>
        BridgeFixture.test()
        for count in [1, 100, 1000, 10000] { overview(count: count) }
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
        precondition(RangeState.photoRanges([32, 54, 211], width: 390) == [0..<3])
        precondition(RangeState.photoRanges([480, 970, 1300, 1990, 2510], width: 390) == [0..<2, 2..<4, 4..<5])
        precondition(RangeState.photoRanges([80, 320, 2201], width: 390) == nil)
        precondition(RangeState.photoRanges([80, 320, 320], width: 390) == nil)
        precondition(RangeState.photoRanges([.infinity], width: 390) == nil)
        precondition(RangeState.photoRanges([80], width: 0) == nil)
        precondition(RangeState.photoRanges([], width: 390) == nil)
        print("Long screenshot: fixed end, overlap, holes, 10,000 rows, reverse selection and photo ranges passed")
    }
}

// Exercise the production delegate's ownership, cached reply and cancellation.
private final class Scene {
    weak var delegate: AnyObject?
    var viewIfLoaded: Scene? { self }
    var window: Scene? { self }
    var windowScene: Scene? { self }
    var screenshotService: Scene? { self }
    var range = 1
}

private typealias UIScreenshotService = Scene
private typealias NagramiXShotJob = PendingPDF

private final class ShotNotifications {
    static let `default` = ShotNotifications()
    var removed = false
    func removeObserver(_ observer: AnyObject) { self.removed = true }
}

private final class PendingPDF {
    var visibleRect = CGRect(x: 0, y: 0, width: 390, height: 800)
    var cancelled = false
    var valid: Bool { !self.cancelled }
    var onChange: (() -> Void)?
    var canDeferSnapshot: (() -> Bool)?
    var complete = false
    var failed = false
    var tiles = [1]
    var exported: ((URL?) -> Void)?
    init?(_ chat: Scene, start: Int, isSystemCapture: Bool) { precondition(isSystemCapture) }
    func request(_ distance: CGFloat) { precondition(distance == .greatestFiniteMagnitude) }
    func exportPDF(count: Int, completion: @escaping (URL?) -> Void) { self.exported = completion }
    func cancel() { self.cancelled = true }
}

private final class BridgeFixture {
    weak var chat: Scene?
    private weak var service: UIScreenshotService?
    private var revision: Int?
    private var job: PendingPDF?
    private var document: (Data, CGRect)?
    private var completion: ((Data?, Int, CGRect) -> Void)?
    private var deadline: DispatchWorkItem?
    private var timer: Timer?

    private func currentRange(in chat: Scene) -> (Int, Int)? { (chat.range, chat.range) }

    // INSERT_BRIDGE_METHODS

    static func test() {
        let scene = Scene()
        let bridge = BridgeFixture()
        bridge.chat = scene
        bridge.service = scene
        scene.delegate = bridge
        let photo = Data([37, 19, 20])
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try! photo.write(to: url)
        defer { try? FileManager.default.removeItem(at: url) }

        bridge.prepare(scene, start: 1, revision: 1)
        let warmJob = bridge.job!
        warmJob.complete = true
        warmJob.onChange?()
        warmJob.exported?(url)
        precondition(bridge.job == nil && bridge.document?.0 == photo)
        var replies = 0
        bridge.screenshotService(scene, generatePDFRepresentationWithCompletion: { data, page, rect in
            precondition(data == photo && page == 0 && rect == warmJob.visibleRect)
            replies += 1
        })
        precondition(replies == 1 && bridge.deadline == nil)

        scene.range = 2
        bridge.screenshotService(scene, generatePDFRepresentationWithCompletion: { data, _, rect in
            precondition(data == nil && rect == .zero)
            replies += 1
        })
        let pending = bridge.job!
        precondition(bridge.document == nil)
        pending.complete = true
        pending.onChange?()
        bridge.deadline!.perform()
        pending.exported?(url)
        precondition(replies == 2 && bridge.document?.0 == photo && bridge.job == nil)

        scene.range = 3
        bridge.screenshotService(scene, generatePDFRepresentationWithCompletion: { data, _, _ in
            precondition(data == nil)
            replies += 1
        })
        let cancelled = bridge.job!
        cancelled.complete = true
        cancelled.onChange?()
        let owner = NSObject()
        scene.delegate = owner
        bridge.invalidate()
        cancelled.exported?(url)
        precondition(replies == 3 && cancelled.cancelled && bridge.document == nil)
        precondition(scene.delegate === owner && ShotNotifications.default.removed)
        bridge.chat = scene
        bridge.service = scene
        scene.delegate = bridge
        bridge.disconnect()
        precondition(scene.delegate == nil)
        print("Long screenshot bridge: prepared PDF, timeout, late reply, range changes, disable and scene ownership passed")
    }
}
