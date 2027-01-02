// Historical editor before the dedicated screenshot preview.
@main
private final class Editor {
    private let scroller = View(), tabs = View(), zoom = View(), view = View()
    private let stagingHost = View(), spinner = View(), progress = View(), plus = View()
    private var viewIfLoaded: View? { view }
    private var presentedViewController: View? { nil }
    private let job = Job()
    private var images: [Int: UIImageView] = [:]
    private var visibleRange: Range<Int>?
    private var renderedRatio: CGFloat = 0, renderedWidth: CGFloat = 0, ratio: CGFloat = 1
    private var overview = false, reviewing = false, restoring = false, loadingEnd = false
    private var selected = 0, pendingStep = false, positioned = false, exporting = false
    private var pageOffset: CGFloat?
    private var exports = 0, closed = false, reportedFailure = false, errors = 0
    private func controls() {}
    private func error() { errors += 1 }
    private func boundary(animated: Bool) {}
    private func dismiss(animated: Bool) { closed = true }
    private func askAboutMissing(_ indices: [Int]) { preconditionFailure("unexpected missing rows") }
    private func showExport() { exports += 1 }
    init() {
        view.layout = { [unowned self] in
            self.restoring = true
            self.resizeDocument()
            self.restorePosition()
            self.restoring = false
            self.renderVisible()
        }
    }

    // INSERT_EDITOR_METHODS

    private func switchTab(_ index: Int) {
        tabs.selectedSegmentIndex = index
        tabChanged()
    }

    private func exerciseTabs() {
        job.screenPreview = true
        changed()
        prefetch()
        advance()
        precondition(screenOnly && job.requested == 0 && !reviewing && !positioned && job.loads == 0)
        switchTab(1)
        precondition(!screenOnly && job.requested == 1)
        for _ in 0..<7 { job.append() }
        job.screenSelection = 7 // the last visible row is still being written
        changed()
        advance()
        precondition(!positioned && !reviewing && job.requested == 701)
        job.append()
        changed()
        precondition(positioned && selected == 7 && scroller.contentOffset.y == 184)
        for _ in 0..<30 { job.append() }
        changed()
        precondition(selected == 7)
        scroller.isDragging = true
        scrollViewWillBeginDragging(scroller)
        precondition(selected == 7)
        scroller.contentOffset.y = 1050
        scrollViewDidScroll(scroller)
        precondition(selected == 16)
        scroller.contentOffset.y = 900
        scrollViewDidScroll(scroller)
        scroller.isDragging = false
        precondition(selected == 15)
        step(plus)
        precondition(selected == 16)
        step(View())
        precondition(selected == 15)
        let saved = scroller.contentOffset.y
        switchTab(0)
        tapped(UITapGestureRecognizer(y: 0))
        scrollViewWillBeginDragging(scroller)
        step(plus)
        toEnd()
        advance()
        precondition(selected == 15 && !loadingEnd && !reviewing && job.requested == 0 && scroller.contentOffset.y == 0)
        switchTab(1)
        precondition(selected == 15 && scroller.contentOffset.y == saved)
        advance()
        precondition(reviewing && zoom.selectedSegmentIndex == 1 && job.requested == 0)
        precondition(abs(scroller.contentSize.height - 700) < 0.001)
        zoom.selectedSegmentIndex = 0
        zoomChanged()
        precondition(scroller.contentSize.height == 1600 && images[16] == nil)
        advance()
        precondition(exports == 1)
        goBack()
        precondition(!reviewing && selected == 15 && scroller.contentOffset.y == saved)
        toEnd()
        precondition(loadingEnd && selected == 37)
        switchTab(0)
        job.append()
        changed()
        precondition(!loadingEnd && selected == 37 && job.requested == 0)
        switchTab(1)
        precondition(scroller.contentOffset.y == 3184 && selected == 37)
        toEnd()
        job.complete = true
        changed()
        precondition(!loadingEnd && selected == 38)
        goBack()
        precondition(closed && !job.valid && errors == 0)
    }

    private func exerciseFallback() {
        job.append(3000)
        changed()
        precondition(job.requested == 3001 && scroller.contentSize.height == job.screenHeight)
        job.screenSelection = 0
        job.requested = 0
        changed()
        precondition(job.requested == 0 && screenOnly)
        switchTab(1)
        precondition(positioned && selected == 0 && scroller.contentOffset.y == 184)
        step(plus)
        precondition(pendingStep)
        advance()
        precondition(!reviewing)
        switchTab(0)
        job.append()
        changed()
        precondition(!pendingStep && selected == 0 && job.requested == 0 && images[1] == nil)
        switchTab(1)
        for _ in 0..<10000 { job.append(80) }
        changed()
        scroller.isDragging = true
        let distance = scroller.contentSize.height - scroller.bounds.height
        for i in 0...2000 {
            scroller.contentOffset.y = distance * CGFloat(1000 - abs(i - 1000)) / 1000
            scrollViewDidScroll(scroller)
            if i == 1000 { precondition(selected == job.tiles.count - 1) }
            precondition(!images.isEmpty && images.count < 20)
        }
        precondition(selected == 0)
        let loaded = job.loads
        for _ in 0..<100 { scrollViewDidScroll(scroller) }
        precondition(job.loads == loaded && errors == 0)
        job.failed = true
        changed()
        changed()
        precondition(errors == 1 && selected == 0 && !pendingStep && !loadingEnd)
        advance()
        precondition(reviewing)
    }

    static func main() {
        Editor().exerciseTabs()
        Editor().exerciseFallback()
        print("PASS: shutter, tabs, pending writes, 10000 rows, reverse, zoom, Back, append, PNG and cancel")
    }
}
