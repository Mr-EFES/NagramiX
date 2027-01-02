// Host the production editor methods, including the real row selection and prefetch logic.
@main
private final class Editor {
    private let scroller = View(), modes = View(), view = View()
    private let stagingHost = View(), spinner = View()
    private var viewIfLoaded: View? { view }
    private var presentedViewController: View? { nil }
    private let job = Job()
    private var images: [Int: UIImageView] = [:]
    private var visibleRange: Range<Int>?
    private var renderedRatio: CGFloat = 0, renderedWidth: CGFloat = 0, ratio: CGFloat = 1
    private var overview = false, restoring = false, exporting = false, positioned = false
    private var reviewing = false, screenOnly = false, fit = true
    private var pageEnd: CGFloat?
    private var selected = 0, reportedFailure = false, errors = 0
    private var exported: Int?
    private func controls() {}
    private func error() { errors += 1 }
    private func dismiss(animated: Bool) {}
    private func askAboutMissing(_ indices: [Int]) { preconditionFailure("unexpected missing rows") }
    private func showExport() { exported = screenOnly ? 0 : selected + 1 }

    private init() {
        modes.selectedSegmentIndex = 1
        view.layout = { [unowned self] in
            self.restoring = true
            self.resizeDocument()
            self.restorePosition()
            self.restoring = false
            self.renderVisible()
        }
    }

    // INSERT_EDITOR_METHODS

    private func swipe(to y: CGFloat, coasting: Bool = false) {
        precondition(y >= -scroller.contentInset.top && y <= scroller.contentSize.height - scroller.bounds.height)
        scroller.isDragging = !coasting
        scroller.isDecelerating = coasting
        scroller.contentOffset.y = y
        scrollViewDidScroll(scroller)
        scroller.isDragging = false
        scroller.isDecelerating = false
        if coasting { scrollViewDidEndDecelerating(scroller) }
        else { scrollViewDidEndDragging(scroller, willDecelerate: false) }
    }

    private func useScreen(_ enabled: Bool) {
        modes.selectedSegmentIndex = enabled ? 0 : 1
        modeChanged()
    }

    private func screenFlow() {
        changed()
        precondition(!screenOnly && job.requested == 1)
        useScreen(true)
        precondition(!screenOnly && modes.selectedSegmentIndex == 1 && errors == 1)
        job.screenPreview = true
        useScreen(true)
        prefetch()
        precondition(screenOnly && job.requested == 0 && !positioned && job.loads == 0)
        advance()
        advance()
        precondition(reviewing && screenOnly && exported == 0)
        goBack()
        useScreen(false)
        precondition(!screenOnly && job.requested == 1)
        job.screenSelection = 7
        for _ in 0..<7 { job.append() }
        changed()
        advance()
        precondition(!positioned && !reviewing && job.requested == 701)
        job.append()
        changed()
        precondition(positioned && selected == 7 && scroller.contentOffset.y == 100)
        for _ in 0..<24 { job.append() }
        changed()
        precondition(selected == 7 && scroller.contentOffset.y == 100)
        swipe(to: 200)
        precondition(selected == 8)
        swipe(to: 211, coasting: true)
        precondition(selected == 9)
        swipe(to: 170)
        precondition(selected == 8)
        useScreen(true)
        precondition(job.requested == 0 && screenOnly)
        advance()
        goBack()
        useScreen(false)
        precondition(selected == 8 && scroller.contentOffset.y == 170)
        advance()
        precondition(reviewing && job.requested == 0 && scroller.contentInset.top == 0)
        toggleReviewZoom()
        swipe(to: 20)
        job.append()
        changed()
        precondition(selected == 8 && scroller.contentSize.height == 900)
        goBack()
        precondition(!reviewing && selected == 8 && scroller.contentOffset.y == 170)
        advance()
        advance()
        precondition(exported == 9 && job.tiles.count == 33)
    }

    private func shortContext() {
        job.screenSelection = 0
        job.append(200)
        changed()
        precondition(!reviewing && !screenOnly && positioned && selected == 0)
        precondition(scroller.contentOffset.y == -500 && scroller.bounds.maxY == 200)
        job.append(80)
        job.complete = true
        changed()
        precondition(selected == 0 && scroller.bounds.maxY == 200)
        swipe(to: -420)
        precondition(selected == 1)
        advance()
        precondition(reviewing && scroller.contentInset.top == 210)
        goBack()
        precondition(selected == 1 && scroller.contentOffset.y == -420)
        swipe(to: -500)
        precondition(selected == 0)
        advance()
        advance()
        precondition(exported == 1)
    }

    private func trimShortChat() {
        job.screenSelection = 2
        job.append(61)
        job.append(73)
        job.append(89)
        job.complete = true
        changed()
        precondition(selected == 2 && scroller.bounds.maxY == 223)
        swipe(to: -566)
        precondition(selected == 1)
        swipe(to: -639)
        precondition(selected == 0)
        advance()
        advance()
        precondition(exported == 1)
    }

    private func fallbackAndLongHistory() {
        changed()
        precondition(!screenOnly && job.requested == 1)
        job.append(3000)
        job.screenSelection = 0
        changed()
        precondition(scroller.contentSize.height == 3000 && positioned)
        precondition(scroller.bounds.maxY == 800 && selected == 0)
        for _ in 0..<10000 { job.append() }
        changed()
        precondition(job.requested == 1850 && selected == 0)
        swipe(to: 2000)
        precondition(selected == 0)
        swipe(to: 2301)
        precondition(selected == 1)
        swipe(to: scroller.contentSize.height - scroller.bounds.height)
        precondition(selected == 10000 && images.count < 14)
        swipe(to: 0)
        precondition(selected == 0 && images.count < 14)
        job.failed = true
        changed()
        changed()
        precondition(errors == 1)
        advance()
        advance()
        precondition(exported == 1)
        goBack()
        goBack()
        precondition(!job.valid)
    }

    static func main() {
        Editor().screenFlow()
        Editor().shortContext()
        Editor().trimShortChat()
        Editor().fallbackAndLongHistory()
        print("Screenshot preview, short context, swipe, back, PNG selection and 10,001 rows passed")
    }
}
