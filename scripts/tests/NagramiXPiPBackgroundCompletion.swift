import Foundation

enum UIApplication {
    static let didBecomeActiveNotification = Notification.Name("FixtureDidBecomeActive")
}

final class ForegroundQueue {
    private var jobs: [() -> Void] = []
    func async(_ job: @escaping () -> Void) { self.jobs.append(job) }
    func flush() {
        let jobs = self.jobs
        self.jobs.removeAll()
        jobs.forEach { $0() }
    }
}

enum DispatchQueue {
    static let main = ForegroundQueue()
}

final class UniversalVideoNode {
    var ownsContentNode = true
    var ended = false
    var finishCheck: ((Bool) -> Void)?
    var queries = 0
    var deferFinishCheck = false
    var pauses = 0
    var exitRequests = 0
    func pause() { self.pauses += 1 }
    func exitNativePictureInPicture() { self.exitRequests += 1 }
    func nagramiXCheckPlaybackEnd(_ completion: @escaping (Bool) -> Void) {
        self.queries += 1
        if self.deferFinishCheck {
            self.finishCheck = completion
        } else {
            completion(self.ended)
        }
    }
}

final class NativePictureInPictureContentImpl {
    var stopRequests = 0
    var retiring = false
    func setRetiringForReplacement(_ value: Bool) { self.retiring = value }
    func stop() { self.stopRequests += 1 }
}

final class MediaManager {
    weak var currentPictureInPictureNode: Gallery?
}

final class SharedContext {
    let mediaManager = MediaManager()
}

final class Context {
    let sharedContext = SharedContext()
}

final class Playing {
    func set(_ value: Bool) {}
}

final class View {
    var window: NSObject?
}

final class Pager {
    weak var item: Gallery?
    func centralItemNode() -> Gallery? { self.item }
}

final class GalleryControllerNode {
    let pager = Pager()
    var dismiss: (() -> Void)?
}

final class Controller {
    let view = View()
    var nagramiXPiPGalleryNode: GalleryControllerNode? = GalleryControllerNode()
}

enum Phase { case waiting, starting, active }
struct VisualState { var phase = Phase.active }

final class Command {
    var value: UInt64 = 0
    func with(_ f: (UInt64) -> UInt64) -> UInt64 { f(self.value) }
}

final class Item {
    var completions = 0
    func playbackCompleted() { self.completions += 1 }
}

final class Gallery {
    let context = Context()
    let controller = Controller()
    let isPlayingPromise = Playing()
    var videoNode: UniversalVideoNode? = UniversalVideoNode()
    var nagramiXDidBecomeActiveObserver: NSObjectProtocol?
    var nagramiXPlaybackFinished = false
    var nagramiXDidDismissCompletedPlayback = false
    var nagramiXPendingPlaybackFinish: UInt64?
    let nagramiXPlaybackCommandId = Command()
    var nagramiXIsAnimatedVideo = false
    var isAnimatingOut = false
    var item: Item? = Item()
    var nagramiXWebPiPTransitionStarted = false
    var nagramiXRetiringPiP = false
    var nagramiXAwaitingPause = false
    var nagramiXObservedPlaying = false
    var nagramiXSilentStart: UniversalVideoNode?
    var playOnContentOwnership = true
    var playbackBeforePaging: Double?
    var isPlaying = true
    var playerStatusValue: Double?
    var nativePictureInPictureContent: AnyObject?
    var isCentral: Bool? = false
    var isLivePhoto = false
    var nagramiXPiPVisualState = VisualState()
    var aborted = 0

    init() {
        // FOREGROUND_OBSERVER
    }
    deinit {
        if let observer = self.nagramiXDidBecomeActiveObserver {
            NotificationCenter.default.removeObserver(observer)
        }
    }
    func galleryController() -> Controller? { self.controller }
    func maybeStorePlaybackStatus(status: Double) {}
    func nagramiXAbortPiPEntry() { self.aborted += 1 }
    func nagramiXUpdateBackgroundVideoPlayback() {}

    // nagramiXReconcilePlaybackEnd
    // nagramiXConfirmPlaybackEnd
    // nagramiXFinishPendingPlayback
    // nagramiXVisiblePlaybackGallery
    // nagramiXDismissCompletedPlayback
    // nagramiXStopCompletedPiP
}

@main struct TestPiPBackgroundCompletion {
    static func main() {
        func activate() {
            NotificationCenter.default.post(name: UIApplication.didBecomeActiveNotification, object: nil)
            DispatchQueue.main.flush()
        }

        for embedded in [false, true] {
            let gallery = Gallery()
            let video = gallery.videoNode!
            let content = NativePictureInPictureContentImpl()
            gallery.nativePictureInPictureContent = content
            gallery.nagramiXWebPiPTransitionStarted = embedded
            let manager = gallery.context.sharedContext.mediaManager
            manager.currentPictureInPictureNode = gallery
            gallery.isAnimatingOut = true
            func stops() -> Int { embedded ? video.exitRequests : content.stopRequests }

            video.pause()
            activate()
            precondition(stops() == 0, "a paused PiP survives unlocking")
            gallery.nagramiXConfirmPlaybackEnd(UniversalVideoNode(), command: 0)
            precondition(stops() == 0, "completion of another source is ignored")
            if embedded {
                gallery.nagramiXConfirmPlaybackEnd(video, command: 0)
            } else {
                video.ended = true
                activate()
            }
            gallery.nagramiXConfirmPlaybackEnd(video, command: 0)
            precondition(gallery.item?.completions == 1, "an engine query and a delayed callback report one completion")
            precondition(stops() == 1 && gallery.nagramiXRetiringPiP, "completion initiates one stop without restoring")
            precondition(embedded || content.retiring, "the native controller also rejects restore")
            activate()
            precondition(stops() == 2, "unlock retries if the same PiP is still open")
            manager.currentPictureInPictureNode = nil
            activate()
            precondition(stops() == 2, "PiP confirmation clears the pending retry")
            let replacement = Gallery()
            manager.currentPictureInPictureNode = replacement
            activate()
            precondition(stops() == 2, "a stale completion cannot stop the replacement")
        }

        let gallery = Gallery()
        gallery.isCentral = true
        gallery.controller.view.window = NSObject()
        gallery.controller.nagramiXPiPGalleryNode?.pager.item = gallery
        gallery.nagramiXPiPVisualState.phase = .starting
        var dismissals = 0
        gallery.controller.nagramiXPiPGalleryNode?.dismiss = { dismissals += 1 }
        gallery.nagramiXConfirmPlaybackEnd(gallery.videoNode!, command: 0)
        precondition(dismissals == 1 && gallery.aborted == 1, "foreground completion also closes the gallery and cancels PiP entry")

        let preview = Gallery()
        var previewDismissals = 0
        preview.isCentral = true
        preview.controller.nagramiXPiPGalleryNode?.pager.item = preview
        preview.controller.nagramiXPiPGalleryNode?.dismiss = { previewDismissals += 1 }
        preview.nagramiXConfirmPlaybackEnd(preview.videoNode!, command: 0)
        activate()
        precondition(previewDismissals == 0, "the preview has no window yet")
        preview.controller.view.window = NSObject()
        preview.nagramiXReconcilePlaybackEnd()
        activate()
        precondition(previewDismissals == 1 && preview.item?.completions == 1,
                     "a preview closes once when its window is restored")

        for embedded in [false, true] {
            let restoring = Gallery()
            restoring.isCentral = true
            restoring.nagramiXWebPiPTransitionStarted = embedded
            let galleryNode = restoring.controller.nagramiXPiPGalleryNode!
            galleryNode.pager.item = restoring
            let content = NativePictureInPictureContentImpl()
            restoring.nativePictureInPictureContent = content
            let manager = restoring.context.sharedContext.mediaManager
            manager.currentPictureInPictureNode = restoring
            var restoredDismissals = 0
            galleryNode.dismiss = { restoredDismissals += 1 }
            let video = restoring.videoNode!
            restoring.nagramiXConfirmPlaybackEnd(video, command: 0)
            precondition(content.stopRequests + video.exitRequests == 1 && restoredDismissals == 0,
                         "the end closes PiP before its returning window attaches")
            manager.currentPictureInPictureNode = nil
            restoring.controller.view.window = NSObject()
            let anotherPage = Gallery()
            galleryNode.pager.item = anotherPage
            restoring.nagramiXReconcilePlaybackEnd()
            precondition(restoredDismissals == 0, "a different central page stays on screen")
            galleryNode.pager.item = restoring
            restoring.nagramiXReconcilePlaybackEnd()
            restoring.nagramiXFinishPendingPlayback()
            precondition(restoredDismissals == 1 && restoring.item?.completions == 1,
                         "the returning window closes once after PiP has already stopped")
        }

        let next = Gallery()
        next.isCentral = true
        next.controller.view.window = NSObject()
        next.controller.nagramiXPiPGalleryNode?.pager.item = next
        let oldVideo = next.videoNode!
        oldVideo.deferFinishCheck = true
        next.nagramiXReconcilePlaybackEnd()
        next.nagramiXPlaybackCommandId.value += 1
        oldVideo.finishCheck?(true)
        precondition(!next.nagramiXPlaybackFinished, "a seek or replay invalidates the old query")
        next.nagramiXReconcilePlaybackEnd()
        next.videoNode = UniversalVideoNode()
        oldVideo.finishCheck?(true)
        precondition(!next.nagramiXPlaybackFinished, "a former player cannot close the current one")
        next.nagramiXIsAnimatedVideo = true
        next.nagramiXReconcilePlaybackEnd()
        next.nagramiXIsAnimatedVideo = false
        next.isLivePhoto = true
        next.nagramiXReconcilePlaybackEnd()
        precondition(next.videoNode?.queries == 0, "animations and Live Photos keep their own end handling")
        print("Native PiP completion checks passed")
    }
}
