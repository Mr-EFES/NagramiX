// Host adapters for scroll geometry. Count actual preview requests, not frames per second.
private typealias ShotRange = NagramiXShotRange<Int>

private final class View {
    var frame: CGRect
    var bounds: CGRect { CGRect(origin: contentOffset, size: frame.size) }
    var contentOffset = CGPoint.zero
    var contentSize = CGSize.zero
    var isTracking = true
    var isDragging = true
    var isDecelerating = false
    var selectedSegmentIndex = 0
    var window: Bool? = true
    func setNeedsLayout() {}

    init(frame: CGRect = .zero) { self.frame = frame }
    func addSubview(_ child: View) {}
    func removeFromSuperview() {}
    func setContentOffset(_ point: CGPoint, animated: Bool) { contentOffset = point }
}
private typealias UIImageView = View
private typealias UIScrollView = View

private final class Job {
    let width: CGFloat = 390
    var failed = false
    var complete = false
    struct Tile { let frame: CGRect }
    var tiles: [Tile] = []
    var edges: [CGFloat] = []
    var loaded = [Range<Int>]()
    var requested: CGFloat = 0

    func load(_ range: Range<Int>, for view: View) {
        precondition(view.frame.width >= 1 && view.frame.height > 0)
        loaded.append(range)
    }
    func request(_ distance: CGFloat) { requested = distance }
}

@main
private final class Editor {
    private let scroller = View(frame: CGRect(x: 0, y: 52, width: 390, height: 700))
    private let zoom = View()
    private let view = View()
    private let stagingHost = View()
    private func controls() {}
    private let job = Job()
    private var images: [Int: UIImageView] = [:]
    private var visibleRange: Range<Int>?
    private var renderedRatio: CGFloat = 0
    private var renderedWidth: CGFloat = 0
    private var ratio: CGFloat = 1
    private var overview = false
    private var reviewing = false
    private var restoring = false
    private var loadingEnd = false
    private var adjusting = false
    private var dragTouchY: CGFloat?
    private var dragTickTime: Double?
    private var now: Double = 0
    private var selected = 0
    private var firstSelected = 0
    private var pendingStep = false
    private var fine = false
    private var edgeTime: CGFloat = 0
    private var edgeDirection: CGFloat = 0
    private func CACurrentMediaTime() -> Double { now }
    private func boundary(animated: Bool) { precondition(!animated) }

    // INSERT_SCROLL_METHODS

    private func exercise(count: Int) {
        let heights: [CGFloat] = [58, 96, 142, 63, 180, 41, 58, 72]
        for i in 0 ..< count {
            let frame = CGRect(x: 0, y: job.edges.last ?? 0, width: job.width, height: heights[i % heights.count])
            job.tiles.append(Job.Tile(frame: frame))
            job.edges.append(frame.maxY)
        }
        resizeDocument()
        let bottom = scroller.contentSize.height - scroller.frame.height
        for step in 0 ... 2000 {
            scroller.contentOffset.y = bottom * CGFloat(1000 - abs(step - 1000)) / 1000
            scrollViewDidScroll(scroller)
            if step == 1000 { precondition(selected == count - 1) }
            precondition(!images.isEmpty && images.count <= 20)
            for (index, image) in images { precondition(image.frame == job.tiles[index].frame) }
        }
        let requests = job.loaded.count
        for _ in 0 ..< 100 { scrollViewDidScroll(scroller) }
        precondition(job.loaded.count == requests)
        let duringScroll = job.requested
        scroller.isTracking = false
        scroller.isDragging = false
        scrollViewDidEndDragging(scroller, willDecelerate: false)
        precondition(job.requested < duringScroll)

        reviewing = true
        zoom.selectedSegmentIndex = 0
        scroller.contentOffset = .zero
        resizeDocument()
        renderVisible()
        precondition(images[0]!.frame.width == 390)
        zoom.selectedSegmentIndex = 1
        selected = count - 2
        job.loaded.removeAll()
        resizeDocument()
        renderVisible()
        precondition(job.loaded.flatMap { $0 } == Array(0 ... selected))
        precondition(images.count < 50)
        scroller.frame.size.width = 420
        resizeDocument()
        renderVisible()
        precondition(abs(images[0]!.frame.midX - 210) < 0.001)
        zoom.selectedSegmentIndex = 0
        resizeDocument()
        renderVisible()
        precondition(images[0]!.frame.width == 420 && images.count <= 20)

        firstSelected = 7
        selected = 13
        zoom.selectedSegmentIndex = 1
        resizeDocument()
        job.loaded.removeAll()
        renderVisible()
        precondition(images[7]!.frame.minY == 0)
        precondition(job.loaded.flatMap { $0 } == Array(7...13))
        precondition(abs(scroller.contentSize.height - (job.edges[13] - job.edges[6]) * ratio) < 0.001)
        zoom.selectedSegmentIndex = 0
        resizeDocument()
        renderVisible()
        precondition(images[7]!.frame.minY == 0 && images[6] == nil && images[14] == nil)
    }

    private func exerciseInterruptedAppend() {
        let heights: [CGFloat] = [100, 1600, 100, 80, 120, 400, 300, 240, 560]
        for height in heights {
            let frame = CGRect(x: 0, y: job.edges.last ?? 0, width: 390, height: height)
            job.tiles.append(.init(frame: frame))
            job.edges.append(frame.maxY)
        }
        resizeDocument()
        stagingHost.window = nil
        prefetch()
        precondition(job.requested == 0)
        stagingHost.window = true
        loadingEnd = true
        selected = job.tiles.count - 1
        prefetch()
        precondition(job.requested == job.edges.last! + 1400)
        scrollViewDidScroll(scroller)
        precondition(!images.isEmpty && selected == job.tiles.count - 1)
        scrollViewWillBeginDragging(scroller)
        precondition(!loadingEnd && job.requested == 0 && adjusting)
        // The tall second post stays visible while crossing its middle.
        precondition(selected == 1)
        scroller.contentOffset.y = 970
        scrollViewDidScroll(scroller)
        precondition(selected == 1 && images[1] != nil)
        scroller.contentOffset.y = 1084
        scrollViewDidScroll(scroller)
        precondition(selected == 1)
        scroller.contentOffset.y += 1
        scrollViewDidScroll(scroller)
        precondition(selected == 2)
        scroller.contentOffset.y -= 2
        scrollViewDidScroll(scroller)
        precondition(selected == 1)
        firstSelected = 3
        scroller.contentOffset.y = 0
        scrollViewDidScroll(scroller)
        precondition(selected == 3)
        loadingEnd = true
        selected = job.tiles.count - 1
        prefetch()
        stopAppending()
        precondition(!loadingEnd && job.requested == 0 && selected == job.tiles.count - 1)
        job.complete = true
        prefetch()
        precondition(job.requested == 0)
    }

    private func exerciseEdgeDrag() {
        func appendRows(_ count: Int) {
            for _ in 0..<count {
                let top = job.edges.last ?? 0
                let frame = CGRect(x: 0, y: top, width: job.width, height: 80)
                job.tiles.append(Job.Tile(frame: frame))
                job.edges.append(frame.maxY)
            }
            resizeDocument()
            selected = job.tiles.count - 1
        }
        appendRows(10)
        dragTouchY = scroller.frame.maxY - 5
        var previousOffset = scroller.contentOffset.y
        var previousRow = firstSelected
        for frame in 0..<480 {
            if frame > 0, frame % 40 == 0 {
                let anchor = scroller.contentOffset
                appendRows(9)
                precondition(anchor == scroller.contentOffset)
            }
            now += 1.0 / 60.0
            dragTick()
            precondition(scroller.contentOffset.y >= previousOffset)
            let step = scroller.contentOffset.y - previousOffset
            precondition(step <= 14.001)
            if frame < 20 { precondition(step < 2) }
            precondition(firstSelected >= previousRow && firstSelected <= selected)
            previousOffset = scroller.contentOffset.y
            previousRow = firstSelected
        }
        precondition(firstSelected > 40)
        dragTouchY = scroller.frame.minY + 5
        dragTick()
        now += 1.0 / 60.0
        dragTick()
        precondition(scroller.contentOffset.y < previousOffset)
    }

    static func main() {
        for count in [100, 1000, 10000] { Editor().exercise(count: count) }
        Editor().exerciseInterruptedAppend()
        Editor().exerciseEdgeDrag()
        precondition(ShotRange.dragVelocity(at: 350, height: 700) == 0)
        precondition(ShotRange.dragVelocity(at: 680, height: 700) > 0)
        precondition(ShotRange.dragVelocity(at: 20, height: 700) < 0)
        precondition(ShotRange.dragVelocity(at: 720, height: 700) == 96)
        precondition(ShotRange.dragVelocity(at: 720, height: 700, held: 3) == 840)
        precondition(ShotRange.dragVelocity(at: 720, height: 700, held: 3, fine: true) == 24)
        precondition(ShotRange.dragPosition(50, delta: 50, fine: true, bounds: 0...100) == 60)
        precondition(ShotRange.dragPosition(50, delta: -90, fine: false, bounds: 0...100) == 0)
        precondition(ShotRange.selectedEdges([25, 50, 90, 120], from: 1, through: 2) == [25, 65])
        precondition(ShotRange.selectedEdges([25, 50, 90], from: 1, through: 1) == [25])
        precondition(ShotRange.selectedEdges([25, 50, 90], from: 2, through: 1).isEmpty)
        precondition(ShotRange.dragVelocity(at: 0, height: 0) == 0)
        print("PASS: one-finger range, tall posts, interrupted append, upper trim, bounded previews, prefetch, zoom and rotation")
    }
}
