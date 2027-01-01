import Foundation
import Dispatch
#if canImport(CoreGraphics)
import CoreGraphics
#endif

// RULES
// MATCH
// LAYOUT

private struct CoreListTransition {
    let duration: Double
    var isImmediate: Bool { duration == 0 }
    static let immediate = Self(duration: 0)
}

// Deliver completions deterministically, including ones superseded on the same turn.
private final class DispatchQueue {
    static let main = DispatchQueue()
    var pending: [() -> Void] = []
    func asyncAfter(deadline: DispatchTime, execute: @escaping () -> Void) {
        pending.append(execute)
    }
    func flush() {
        while !pending.isEmpty { pending.removeFirst()() }
    }
}

private final class ListProbe {
    struct Core {
        struct Host { var bounds = CGRect.zero }
        var scrollGestureHostView = Host()
        var currentScrollOffset: CGFloat = -216
        var viewportAnimationOffset: CGFloat = 0
        var loadedIndexRange: (first: Int, last: Int)? = (0, 20)
        var onScrollFlightChanged: ((Int?) -> Void)?
    }
    struct Insets { let top: CGFloat = 216 }
    var coreList = Core()
    var items = [1]
    let insets = Insets()
    var isMoving = false
    var settledReportGeneration = 0
    var onOffsetChanged: ((ChatListV2ScrollOffset, CoreListTransition) -> Void)?
    var onFlightChanged: ((Int?) -> Void)?
    func updateTopFill(copiesSlide: Bool) {}
    func scheduleLoadedRangeReport() {}

    init() {
        coreList.scrollGestureHostView.bounds.origin.y = -insets.top
        // FLIGHT
    }
    // LIST

    func layout(_ duration: Double = 0) {
        reportPass(transition: CoreListTransition(duration: duration))
    }
}

@main
private enum FolderBarTest {
    static func y(_ offset: ChatListV2ScrollOffset, height: CGFloat = 43) -> CGFloat {
        let currentLayout = CurrentLayout(size: CGSize(width: 440, height: 173 + height), panelsHeight: height)
        let clippedScrollOffset = chatListV2HeaderInput(offset)
        // POSITION
        return panelsY
    }

    static func main() {
        let page = ListProbe()
        // Pull and release repeatedly. The model is already at rest during the flight.
        for _ in 0 ..< 5 {
            for pull: CGFloat in [0, 10, 40, 80, 65, 24, 1, 0] {
                page.coreList.currentScrollOffset = -page.insets.top - pull
                precondition(y(page.offset) == 173 + pull)
                precondition(y(page.settledOffset) == 173)
            }
            precondition(page.offset == page.settledOffset)
            precondition(y(page.offset, height: 3) == y(page.offset))
            precondition(chatListV2MatchedOffset(current: page.offset, other: .known(54)) == 0)
        }
        page.coreList.viewportAnimationOffset = 24
        precondition(page.offset == .known(24) && page.settledOffset == .known(0))
        precondition(chatListV2SnapTarget(offset: page.offset, storiesInset: 0, storiesUnlocked: false) == 0)
        page.coreList.viewportAnimationOffset = 0
        page.coreList.currentScrollOffset = -page.insets.top - 96
        precondition(y(page.offset) == 269)
        page.coreList.currentScrollOffset = -page.insets.top + 180
        precondition(y(page.offset) == 119)
        precondition(chatListV2MatchedOffset(current: page.offset, other: .known(0)) == 54)
        page.coreList.loadedIndexRange = (10, 30)
        precondition(page.offset == .unknown)
        page.items = []
        precondition(page.offset == .none)

        let current = ListProbe()
        var reports: [ChatListV2ScrollOffset] = []
        current.onOffsetChanged = { [weak current] offset, _ in
            reports.append(offset)
            if reports.count == 1 { current?.layout() }
        }
        current.layout(0.3)
        current.coreList.currentScrollOffset -= 40
        DispatchQueue.main.flush()
        precondition(reports == [.known(0), .known(0)])
        current.layout(0.3)
        current.coreList.onScrollFlightChanged?(1)
        current.coreList.onScrollFlightChanged?(nil)
        DispatchQueue.main.flush()
        precondition(reports == [.known(0), .known(0), .known(0)])
        current.layout(0.3)
        current.isMoving = true
        DispatchQueue.main.flush()
        precondition(reports.count == 4)
        current.isMoving = false
        current.coreList.currentScrollOffset = -current.insets.top
        current.layout(0.3)
        DispatchQueue.main.flush()
        precondition(reports.count == 6 && reports.last == .known(0))
        print("Chat folders: pull, landing, tab changes, search, stories and superseded completions passed")
    }
}
