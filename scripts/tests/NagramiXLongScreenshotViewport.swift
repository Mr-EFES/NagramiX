// Run the editor's actual state transitions and scroll callbacks with a small
// viewport adapter. No UIKit rendering or message contents on the host.
private typealias ShotRange = NagramiXShotRange<Int>
private enum UIAccessibility { static let isReduceMotionEnabled = false }
private final class View {
    var frame = CGRect(x: 0, y: 0, width: 390, height: 700)
    struct Insets { var top: CGFloat = 0 }
    var contentInset = Insets()
    var contentOffset = CGPoint.zero
    var bounds: CGRect { CGRect(origin: contentOffset, size: frame.size) }
    var contentSize = CGSize.zero
    var window: Bool? = true
    var isTracking = false
    var isDragging = false
    var isDecelerating = false
    var isAnimating = false
    var selectedSegmentIndex = 0
    var text: String?
    var accessibilityValue: String?
    var layout: (() -> Void)?
    init(frame: CGRect? = nil) { if let frame { self.frame = frame } }
    func addSubview(_ child: View) {}
    func removeFromSuperview() {}
    func setContentOffset(_ point: CGPoint, animated: Bool) { contentOffset = point }
    func setNeedsLayout() {}
    func layoutIfNeeded() { layout?() }
}
private typealias UIImageView = View
private typealias UIScrollView = View
private typealias UIButton = View
private struct UITapGestureRecognizer {
    let y: CGFloat
    func location(in: View) -> CGPoint { CGPoint(x: 0, y: y) }
}

private final class Job {
    let width: CGFloat = 390
    let screenHeight: CGFloat = 800
    var failed = false
    var complete = false
    var valid = true
    var screenSelection: Int?
    var screenPreview: Bool?
    var requested: CGFloat = 0
    var progressText = ""
    var loads = 0
    struct Tile { let frame: CGRect }
    var tiles: [Tile] = []
    var edges: [CGFloat] = []
    // INSERT_INITIAL_END
    func append(_ height: CGFloat = 100) {
        let frame = CGRect(x: 0, y: edges.last ?? 0, width: width, height: height)
        tiles.append(Tile(frame: frame))
        edges.append(frame.maxY)
    }
    func prepareScreen() -> Bool { valid && screenPreview != nil }
    func request(_ height: CGFloat) { requested = height }
    func load(_ range: Range<Int>, for view: View) {
        precondition(range.lowerBound >= 0 && range.upperBound <= tiles.count && view.frame.height > 0)
        loads += 1
    }
    func cancel() { valid = false }
    func missing(in range: ClosedRange<Int>) -> [Int] { [] }
}
