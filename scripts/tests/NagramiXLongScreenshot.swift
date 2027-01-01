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
        precondition(RangeState.pngSize(width: 390, height: 211, scale: 3) == .init(width: 1170, height: 633))
        precondition(RangeState.pngSize(width: 390, height: 6201, scale: 3) == .init(width: 1170, height: 18603))
        precondition(RangeState.pngSize(width: 389.5, height: 8192.5, scale: 2) == .init(width: 779, height: 16385))
        precondition(RangeState.pngSize(width: 390, height: .infinity, scale: 3) == nil)
        precondition(RangeState.pngSize(width: 390, height: CGFloat(Int32.max), scale: 3) == nil)
        precondition(RangeState.pngSize(width: 0, height: 80, scale: 3) == nil)
        precondition(RangeState.pngSize(width: 390, height: 80, scale: -1) == nil)
        let allEdges = (1...20000).map { CGFloat($0 * 800) }
        precondition(RangeState.pngSize(width: 430, height: allEdges.last!, scale: 3) == .init(width: 1290, height: 48000000))
        var start = 0
        var pages = 0
        while start < allEdges.count {
            let end = RangeState.pageEnd(allEdges, from: start, to: allEdges.count)
            precondition(end > start && end - start <= 7)
            pages += 1
            start = end
        }
        precondition(pages == 2858)
        precondition(RangeState.visiblePDFRect(width: 390, pageHeight: 2000, viewportHeight: 600, topOffset: 140)
                     == CGRect(x: 0, y: 1260, width: 390, height: 600))
        print("Long screenshot: fixed end, overlap, holes, PDF offset, and single PNG dimensions through 20,000 screens passed")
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
    var nagramiXAllowsLongShot = true
    var isKeyWindow = true
    var rootViewController: Scene? { self }
    var presentedViewController: Scene?
    var rangeReads = 0
    var requests = 0
    var visible = true
    func traceVisibility() -> Bool { self.visible }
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
    var complete = false
    var failed = false
    var tiles = [1]
    var exported: ((URL?) -> Void)?
    init?(_ chat: Scene, start: Int, isSystemCapture: Bool, renderedRows: ShotRenderedRows) { precondition(isSystemCapture); chat.requests += 1 }
    func request(_ distance: CGFloat) { precondition(distance == .greatestFiniteMagnitude) }
    func exportSystemDocument(completion: @escaping ((Data, CGRect)?) -> Void) {
        let rect = self.visibleRect
        self.exported = { url in
            guard let url, let pdf = try? Data(contentsOf: url), !pdf.isEmpty else { completion(nil); return }
            completion((pdf, rect))
        }
    }
    func cancel() { self.cancelled = true }
}

private final class ShotRenderedRows {
    var editorFrame = 0
    var shutterSamples = 0
    var deferred = false
    var pending: (() -> Void)?
    func sampleShutter(_ chat: Scene, start: Int) {
        precondition(start == chat.range)
        self.shutterSamples += 1
        self.editorFrame = self.shutterSamples
    }
    func deliver(_ data: Data, completion: @escaping (Data) -> Void) {
        if deferred { pending = { completion(data) } } else { completion(data) }
    }
    func resetPrefix() {}
    func removeAllObjects() {}
}

private final class ResumeProbe {
    var anchors: [Int] = []
    func anchor(_ chat: Scene, start: Int, frame: Int) { anchors.append(start); lastFrame = frame }
    var lastFrame = 0
    func clear() { anchors.removeAll() }
}

private final class BridgeFixture {
    private let resume = ResumeProbe()
    weak var chat: Scene?
    private weak var service: UIScreenshotService?
    private var revision: Int?
    private var job: PendingPDF?
    private var document: (Data, CGRect)?
    private var completions: [(Data?, Int, CGRect) -> Void] = []
    private var deadline: DispatchWorkItem?
    private var deliveries = 0
    private var cacheExpiry: DispatchWorkItem?
    private let renderedRows = ShotRenderedRows()

    private func currentRange(in chat: Scene) -> (Int, Int)? {
        chat.rangeReads += 1
        return chat.nagramiXAllowsLongShot ? (chat.range, chat.range) : nil
    }

    // INSERT_BRIDGE_METHODS

    static func test() {
        let scene = Scene()
        let bridge = BridgeFixture()
        bridge.chat = scene
        let other = NSObject()
        scene.delegate = other
        bridge.bindService()
        precondition(scene.delegate === other)
        scene.delegate = nil
        scene.isKeyWindow = false
        bridge.bindService()
        precondition(scene.delegate == nil)
        scene.isKeyWindow = true
        for revision in 1...1000 {
            scene.range = revision
            bridge.bindService()
        }
        precondition(scene.delegate === bridge && bridge.service === scene)
        precondition(scene.rangeReads == 0 && scene.requests == 0 && bridge.job == nil && bridge.document == nil)
        scene.range = 1
        scene.visible = false
        var denied = 0
        bridge.screenshotService(scene) { data, _, _ in precondition(data == nil); denied += 1 }
        scene.visible = true
        scene.presentedViewController = Scene()
        bridge.screenshotService(scene) { data, _, _ in precondition(data == nil); denied += 1 }
        scene.presentedViewController = nil
        precondition(denied == 2 && scene.rangeReads == 0 && scene.requests == 0)
        let photo = Data([37, 19, 20])
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try! photo.write(to: url)
        defer { try? FileManager.default.removeItem(at: url) }

        var firstReplies = 0
        bridge.screenshotService(scene) { data, _, _ in precondition(data == photo); firstReplies += 1 }
        precondition(scene.rangeReads == 1 && scene.requests == 1 && firstReplies == 0)
        let warmJob = bridge.job!
        warmJob.complete = true
        warmJob.onChange?()
        warmJob.exported?(url)
        precondition(bridge.job == nil && bridge.document?.0 == photo && firstReplies == 1)
        let firstExpiry = bridge.cacheExpiry!
        var replies = 0
        bridge.screenshotService(scene, generatePDFRepresentationWithCompletion: { data, page, rect in
            precondition(data == photo && page == 0 && rect == warmJob.visibleRect)
            replies += 1
        })
        precondition(replies == 1 && bridge.deadline == nil)
        precondition(bridge.renderedRows.shutterSamples == 1)
        precondition(bridge.resume.anchors == [1, 1] && bridge.resume.lastFrame == 1)
        precondition(firstExpiry.isCancelled && scene.requests == 1)
        bridge.cacheExpiry!.perform()
        precondition(bridge.document == nil && bridge.cacheExpiry == nil && bridge.job == nil)

        scene.range = 2
        bridge.screenshotService(scene, generatePDFRepresentationWithCompletion: { data, _, rect in
            precondition(data == photo && rect == warmJob.visibleRect)
            replies += 1
        })
        let pending = bridge.job!
        precondition(bridge.document == nil)
        bridge.screenshotService(scene, generatePDFRepresentationWithCompletion: { data, _, rect in
            precondition(data == photo && rect == warmJob.visibleRect)
            replies += 1
        })
        precondition(bridge.job === pending && replies == 1)
        pending.complete = true
        pending.onChange?()
        pending.exported?(url)
        precondition(replies == 3 && bridge.document?.0 == photo && bridge.job == nil)

        scene.range = 3
        bridge.screenshotService(scene, generatePDFRepresentationWithCompletion: { data, _, rect in
            precondition(data == nil && rect == .zero)
            replies += 1
        })
        let slow = bridge.job!
        let beforeProgress = bridge.deadline!
        slow.onChange?()
        precondition(beforeProgress.isCancelled)
        slow.complete = true
        slow.onChange?()
        bridge.deadline!.perform()
        slow.exported?(url)
        precondition(replies == 4 && slow.cancelled && bridge.job == nil && bridge.document == nil)
        // The next actual shutter retries. A stale completion cannot restore the timed-out document.
        var retries = 0
        bridge.screenshotService(scene) { data, _, _ in precondition(data == photo); retries += 1 }
        let retry = bridge.job!
        precondition(retry !== slow)
        retry.complete = true
        retry.onChange?()
        retry.exported?(url)
        precondition(retries == 1 && bridge.document?.0 == photo)

        bridge.renderedRows.deferred = true
        var lateReplies = 0
        bridge.screenshotService(scene, generatePDFRepresentationWithCompletion: { data, _, rect in
            precondition(data == nil && rect == .zero)
            lateReplies += 1
        })
        precondition(bridge.renderedRows.pending != nil && lateReplies == 0 && bridge.deliveries == 1)
        scene.nagramiXAllowsLongShot = false
        bridge.renderedRows.pending?()
        precondition(lateReplies == 1 && bridge.deliveries == 0)
        scene.nagramiXAllowsLongShot = true
        bridge.screenshotService(scene, generatePDFRepresentationWithCompletion: { data, _, rect in
            precondition(data == nil && rect == .zero)
            lateReplies += 1
        })
        precondition(bridge.deliveries == 1)
        bridge.renderedRows.deferred = false
        scene.range = 4
        bridge.screenshotService(scene, generatePDFRepresentationWithCompletion: { data, _, _ in
            precondition(data == nil)
            replies += 1
        })
        bridge.renderedRows.pending?()
        precondition(lateReplies == 2 && bridge.deliveries == 0)
        let cancelled = bridge.job!
        cancelled.complete = true
        cancelled.onChange?()
        let owner = NSObject()
        scene.delegate = owner
        bridge.invalidate()
        cancelled.exported?(url)
        precondition(replies == 5 && cancelled.cancelled && bridge.document == nil)
        precondition(scene.delegate === owner && ShotNotifications.default.removed)
        bridge.chat = scene
        bridge.service = scene
        scene.delegate = bridge
        bridge.disconnect()
        precondition(scene.delegate == nil)
        print("Long screenshot bridge: idle binding, explicit shutter, expiry, retry, shared concurrent reply, progress watchdog, late reply, range changes and scene ownership passed")
    }
}
