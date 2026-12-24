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

    init(frame: CGRect = .zero) { self.frame = frame }
    func addSubview(_ child: View) {}
    func removeFromSuperview() {}
}
private typealias UIImageView = View
private typealias UIScrollView = View

private final class Job {
    let width: CGFloat = 390
    var failed = false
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
    private var selected = 0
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
        precondition(job.requested > duringScroll)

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
    }

    static func main() {
        for count in [100, 1000, 10000] { Editor().exercise(count: count) }
        print("PASS: scroll both ways, bounded previews, prefetch, zoom and rotation")
    }
}
