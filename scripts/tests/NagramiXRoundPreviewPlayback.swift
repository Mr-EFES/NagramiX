// Host only the AVFoundation/CA edges; the actual view's playback callbacks run below.
import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif

// PREVIEW_PROFILE

struct CMTime {
    var seconds: Double
    init(seconds: Double, preferredTimescale: Int) { self.seconds = seconds }
    static let zero = CMTime(seconds: 0, preferredTimescale: 600)
}
final class AVPlayerItem: NSObject {
    enum Status { case ready, failed }
    var status = Status.ready
}
final class Player {
    var currentItem: AVPlayerItem? = AVPlayerItem()
    var time = CMTime.zero
    var playing = false
    var pending: ((Bool) -> Void)?
    func currentTime() -> CMTime { time }
    func play() { playing = true }
    func pause() { playing = false }
    func seek(to: CMTime) { time = to }
    func seek(to: CMTime, toleranceBefore: CMTime, toleranceAfter: CMTime, completionHandler: @escaping (Bool) -> Void) {
        time = to
        pending = completionHandler
    }
}
enum CATransaction {
    static func begin() {}
    static func setDisableActions(_ value: Bool) {}
    static func commit() {}
}
final class Layer {
    var isReadyForDisplay = false
    var frame = CGRect.zero, bounds = CGRect.zero
    var strokeEnd: CGFloat = 0
    func addSublayer(_ layer: Layer) {}
    func insertSublayer(_ layer: Layer, at: Int) {}
}
final class RoundPreviewMovie {}
final class RoundPreviewPlayback {
    let player = Player(), layer = Layer()
    let profile: NagramiXRoundPreviewProfile?
    var seeking = false
    init(source: URL, profile: NagramiXRoundPreviewProfile? = nil, movie: RoundPreviewMovie? = nil) {
        self.profile = profile
    }
}
final class RoundPreviewEncoder {
    var complete: ((RoundPreviewMovie?) -> Void)?
    var cancelled = false
    func start(url: URL, profile: NagramiXRoundPreviewProfile, completion: @escaping (RoundPreviewMovie?) -> Void) {
        complete = completion
    }
    func cancel() { cancelled = true }
}
@MainActor final class View {
    let source = URL(fileURLWithPath: "/sample.mp4")
    let video = Layer(), progress = Layer()
    var profile = NagramiXRoundPreviewProfile(.init(enabled: true))
    var current = RoundPreviewPlayback(source: URL(fileURLWithPath: "/sample.mp4"))
    var upcoming: RoundPreviewPlayback?
    var encoder: RoundPreviewEncoder?
    var failed = false
    var timer: Foundation.Timer?
    var playing: Bool { timer != nil }
    func refreshControls() {}

    // CALLBACKS
}
@main enum PreviewTests {
    @MainActor static func main() {
        let view = View()
        let high = NagramiXRoundVideoSettings(enabled: true, quality: .maximum, frameRate: .smooth, codec: .hevc)
        let low = NagramiXRoundVideoSettings(enabled: true)
        view.update(high)
        precondition(view.encoder == nil && !view.playing)
        view.toggle()
        let original = view.current
        original.player.time.seconds = 2.75
        let first = view.encoder!
        view.update(low)
        let second = view.encoder!
        view.update(high)
        precondition(first.cancelled && second.cancelled)
        first.complete?(RoundPreviewMovie())
        second.complete?(nil)
        precondition(view.upcoming == nil && view.playing && !view.failed)
        view.encoder!.complete?(RoundPreviewMovie())
        let candidate = view.upcoming!
        precondition(candidate.player.time.seconds == 2.75 && original.player.playing)
        candidate.player.pending?(true)
        RunLoop.main.run(until: Date().addingTimeInterval(0.02))
        precondition(candidate.player.playing)
        view.tick()
        precondition(view.current === original)
        candidate.layer.isReadyForDisplay = true
        view.tick()
        precondition(view.current === candidate && view.progress.strokeEnd == 0.55)
        view.ended(Notification(name: .init("end"), object: candidate.player.currentItem))
        precondition(candidate.player.time.seconds == 0 && candidate.player.playing)
        view.update(low)
        view.encoder!.complete?(RoundPreviewMovie())
        let stale = view.upcoming!
        view.pause()
        stale.player.pending?(true)
        RunLoop.main.run(until: Date().addingTimeInterval(0.02))
        precondition(!stale.player.playing && !view.playing && view.upcoming == nil && !candidate.player.playing)
        view.toggle()
        view.encoder!.complete?(nil)
        precondition(!view.playing && view.failed)
        view.toggle()
        let retry = view.encoder!
        view.pause()
        retry.complete?(RoundPreviewMovie())
        precondition(retry.cancelled && view.upcoming == nil && !view.playing)
        print("Round preview: pause, repeat, seek, ready handoff, rapid A-B-A, failed encode, retry and late callbacks")
    }
}
