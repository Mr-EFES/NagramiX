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
    var pauses = 0
    var exitRequests = 0
    func pause() { self.pauses += 1 }
    func exitNativePictureInPicture() { self.exitRequests += 1 }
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

final class GalleryNode {
    let pager = Pager()
    var dismiss: (() -> Void)?
}

final class Controller {
    let view = View()
    var nagramiXPiPGalleryNode: GalleryNode? = GalleryNode()
}

enum Phase { case waiting, starting, active }
struct VisualState { var phase = Phase.active }

final class Gallery {
    let context = Context()
    let controller = Controller()
    let isPlayingPromise = Playing()
    var videoNode: UniversalVideoNode? = UniversalVideoNode()
    var nagramiXDidBecomeActiveObserver: NSObjectProtocol?
    var nagramiXPlaybackFinished = false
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

    // nagramiXFinishPlayback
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
            func stops() -> Int { embedded ? video.exitRequests : content.stopRequests }

            video.pause()
            activate()
            precondition(stops() == 0, "a paused PiP survives unlocking")
            gallery.nagramiXFinishPlayback(UniversalVideoNode())
            precondition(stops() == 0, "completion of another source is ignored")
            gallery.nagramiXFinishPlayback(video)
            gallery.nagramiXFinishPlayback(video)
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
        gallery.nagramiXFinishPlayback(gallery.videoNode!)
        precondition(dismissals == 1 && gallery.aborted == 1, "foreground completion also closes the gallery and cancels PiP entry")
        print("Native PiP completion checks passed")
    }
}
