import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif
#if NAGRAMIX_APPLE_TYPECHECK
import AVFoundation
typealias Item = AVPlayerItem
typealias Player = AVPlayer
#else
// END_NOTIFICATIONS
// MEDIA_TIME
func CMTimeGetSeconds(_ time: CMTime) -> Double { time.seconds }
final class Item: NSObject {
    var duration = CMTime(seconds: 30, preferredTimescale: 1000), position = 0.0
    var isPlaybackBufferFull = false, isPlaybackBufferEmpty = false, isPlaybackLikelyToKeepUp = false
    func seek(to time: CMTime, completionHandler: ((Bool) -> Void)?) {
        position = time.seconds
        completionHandler?(true)
    }
}
final class Player {
    let item: Item
    var currentItem: Item? { item }
    var plays = 0, rate = 0.0
    var seeks: [(CMTime, (Bool) -> Void)] = []
    init(_ item: Item) { self.item = item }
    func currentTime() -> CMTime { CMTime(seconds: item.position, preferredTimescale: 1000) }
    func play() { plays += 1; rate = 1 }
    func pause() { rate = 0 }
    func seek(to time: CMTime, completionHandler: @escaping (Bool) -> Void) { seeks.append((time, completionHandler)) }
    func finishSeekIfPending(completed: Bool = true) {
        guard !seeks.isEmpty else { return }
        let (time, callback) = seeks.removeFirst()
        if completed { item.position = time.seconds }
        callback(completed)
        Queue.queue.drain()
    }
}
#endif

// SCHEDULED_CALLBACKS

// MEDIA_STATUS
final class Status {
    var value: MediaPlayerStatus?
    func set(_ value: MediaPlayerStatus) { self.value = value }
}

// The audio manager can deliver a grant, or revoke a superseded request, at any later turn.
final class Completion { func putCompletion() {} }
let EmptyDisposable = 0
struct Signal {
    let subscribe: (Completion) -> Int
    init(_ subscribe: @escaping (Completion) -> Int) { self.subscribe = subscribe }
    static func complete() -> Signal { Signal { _ in EmptyDisposable } }
}
infix operator |>: AdditionPrecedence
func |> (signal: Signal, transform: (Signal) -> Signal) -> Signal { transform(signal) }
func runOn(_ queue: Scheduler) -> (Signal) -> Signal {
    return { signal in Signal { subscriber in
        queue.async { _ = signal.subscribe(subscriber) }
        return EmptyDisposable
    } }
}
extension Scheduler { static func mainQueue() -> Scheduler { Queue.mainQueue() } }
final class Disposable { func set(_ value: Int?) {} }
final class Manager {
    enum Session { case play(mixWithOthers: Bool) }
    var grants: [() -> Void] = []
    var losses: [() -> Signal] = []
    func push(audioSessionType: Session, activate: @escaping (Int) -> Void, deactivate: @escaping (Bool) -> Signal) -> Int {
        grants.append { activate(0) }
        losses.append { deactivate(false) }
        return grants.count
    }
    func grant(_ index: Int = 0) { grants[index](); Queue.queue.drain() }
    func revoke(_ index: Int) { _ = losses[index]().subscribe(Completion()); Queue.queue.drain() }
}

final class SystemBoundary: NSObject {
    let playerItem: Item
    let player: Player
    let audioSessionManager = Manager(), audioSessionDisposable = Disposable(), nagramiXGalleryPreroll = Preroll()
    let playbackCompletedListeners = Listeners(), _status = Status()
    var didPlayToEndTimeObserver: NSObjectProtocol?, approximateDuration = 30.0, seekId = 0, isBuffering = true
    var statusValue = MediaPlayerStatus(generationTimestamp: 0, duration: 30, dimensions: .zero, timestamp: 0,
                                       baseRate: 1, seekId: 0, status: .paused, soundEnabled: true)
    // PRODUCTION_STATE
    override init() {
        #if NAGRAMIX_APPLE_TYPECHECK
        playerItem = AVPlayerItem(url: URL(fileURLWithPath: "/tmp/start-intent.mp4"))
        player = AVPlayer(playerItem: playerItem)
        #else
        playerItem = Item()
        player = Player(playerItem)
        #endif
        super.init()
        self.nagramiXObservePlaybackEnd()
    }
    deinit { if let token = didPlayToEndTimeObserver { NotificationCenter.default.removeObserver(token) } }
    func bufferChanged(_ key: String) { self.updateObservedStatus(key) }
    // PRODUCTION_METHODS
}

// RUNTIME_TESTS
@main struct SystemVideoStartTests {
    static func check(_ condition: Bool, _ label: String) {
        if !condition { FileHandle.standardError.write(Data((label + "\n").utf8)); exit(91) }
    }
    static func checkSeekDuringPlay() {
        for grantFirst in [false, true] {
            let video = SystemBoundary()
            video.play()
            video.seek(12)
            if grantFirst { video.audioSessionManager.grant() }
            video.player.finishSeekIfPending()
            if !grantFirst { video.audioSessionManager.grant() }
            check(video.playerItem.position == 12 && video.player.rate == 1, "pending Play lost during seek")
            check(video.audioSessionManager.grants.count == 1 && video.player.plays == 1, "duplicate start")
        }
    }
    static func checkPauseBeforeReady() {
        for pendingPlay in [false, true] {
            let video = SystemBoundary()
            if pendingPlay { video.play() }
            video.pause()
            video.playerItem.isPlaybackLikelyToKeepUp = true
            video.bufferChanged("playbackLikelyToKeepUp")
            video.bufferChanged("playbackBufferFull")
            for index in video.audioSessionManager.grants.indices { video.audioSessionManager.grant(index) }
            check(video.player.plays == 0, "buffer readiness overrode explicit pause")
            video.play()
            video.audioSessionManager.grant(video.audioSessionManager.grants.count - 1)
            check(video.player.rate == 1, "explicit Play after pause")
        }
    }
    static func checkReplayRewind(resumeBeforeCompletion: Bool) {
        let video = SystemBoundary()
        var ends = 0
        video.playbackCompletedListeners.callbacks = [{ ends += 1 }]
        func postEnd() {
            NotificationCenter.default.post(name: .AVPlayerItemDidPlayToEndTime, object: video.playerItem)
        }
        video.play()
        video.audioSessionManager.grant()
        video.playerItem.position = 30
        postEnd()
        video.play()
        check(video.player.seeks.map { $0.0.seconds } == [0], "completed video needs one rewind")
        video.pause()
        if !resumeBeforeCompletion {
            video.player.finishSeekIfPending()
            check(video.playerItem.position == 0 && video.player.rate == 0, "rewind completion overrode Pause")
        }
        video.play()
        if resumeBeforeCompletion {
            check(video.player.seeks.count == 1, "Play duplicated the pending rewind")
            postEnd()
            video.player.finishSeekIfPending()
        } else {
            check(video.player.seeks.isEmpty, "Play repeated a completed rewind")
        }
        check(video.playerItem.position == 0 && video.player.rate == 1 && video.player.plays == 2 && ends == 1,
              "replay must start once at zero")

        video.playerItem.position = 29
        video.pause()
        video.play()
        check(video.playerItem.position == 29 && video.player.rate == 1 && video.player.seeks.isEmpty, "partial pause changed position")
        video.playerItem.position = 30
        postEnd()
        check(ends == 2 && video.player.rate == 0, "replayed video must still finish")
        video.play()
        video.pause()
        video.player.finishSeekIfPending(completed: false)
        video.play()
        check(video.player.seeks.map { $0.0.seconds } == [0], "failed rewind must be retried on Play")
        video.player.finishSeekIfPending()
        check(video.playerItem.position == 0 && video.player.rate == 1, "retried rewind did not restart playback")
    }

    static func main() {
        let cases = CommandLine.arguments
        if cases.contains("--rewind-pending") { checkReplayRewind(resumeBeforeCompletion: true); return }
        if cases.contains("--rewind-finished") { checkReplayRewind(resumeBeforeCompletion: false); return }
        if cases.contains("--check-rewind") {
            checkReplayRewind(resumeBeforeCompletion: true)
            checkReplayRewind(resumeBeforeCompletion: false)
            let reopened = SystemBoundary()
            reopened.playerItem.position = 30
            reopened.play()
            reopened.pause()
            reopened.play()
            reopened.player.finishSeekIfPending()
            check(reopened.player.seeks.isEmpty && reopened.player.rate == 0, "reopened video must wait for audio at zero")
            check(reopened.audioSessionManager.grants.count == 1, "reopened video needs one audio request")
            reopened.audioSessionManager.grant()
            check(reopened.playerItem.position == 0 && reopened.player.plays == 1, "audio grant must start the replay once")
        }
        if cases.contains("--seek-only") { checkSeekDuringPlay(); return }
        if cases.contains("--pause-only") { checkPauseBeforeReady(); return }
        checkSeekDuringPlay()
        checkPauseBeforeReady()

        let fresh = SystemBoundary()
        fresh.bufferChanged("playbackLikelyToKeepUp")
        check(fresh.audioSessionManager.grants.isEmpty, "false readiness started audio")
        fresh.playerItem.isPlaybackBufferFull = true
        fresh.bufferChanged("playbackBufferFull")
        fresh.bufferChanged("playbackBufferFull")
        fresh.audioSessionManager.grant()
        check(fresh.player.plays == 1 && fresh.audioSessionManager.grants.count == 1, "one initial autoplay")

        let video = SystemBoundary()
        video.play()
        video.seek(12)
        video.seek(29)
        video.audioSessionManager.grant()
        video.player.finishSeekIfPending(completed: false)
        check(video.player.plays == 0, "obsolete seek started playback")
        video.player.finishSeekIfPending()
        check(video.playerItem.position == 29 && video.player.plays == 1, "latest seek wins")
        video.pause()
        video.seek(17)
        video.player.finishSeekIfPending()
        check(video.player.rate == 0 && video.playerItem.position == 17, "paused seek started playback")
        video.play()
        check(video.player.rate == 1 && video.playerItem.position == 17, "resume from selected position")

        let staleEnd = NotificationCenter.default.observations.last!.handler
        var ends = 0
        video.playbackCompletedListeners.callbacks = [{ ends += 1 }]
        func end() { NotificationCenter.default.post(name: .AVPlayerItemDidPlayToEndTime, object: video.playerItem) }
        video.playerItem.position = 30
        end()
        end()
        check(ends == 1 && video.player.rate == 0, "completion must pause exactly once")
        video.play()
        video.seek(11)
        video.player.finishSeekIfPending(completed: false)
        video.player.finishSeekIfPending()
        staleEnd(Notification(name: .AVPlayerItemDidPlayToEndTime, object: video.playerItem))
        check(video.playerItem.position == 11 && video.player.rate == 1 && ends == 1, "seek supersedes replay rewind")
        video.playerItem.position = 30
        end()
        video.play()
        video.player.finishSeekIfPending()
        check(video.playerItem.position == 0 && video.player.rate == 1 && ends == 2, "replay starts at zero")

        video.pause()
        video.playerItem.position = 30
        video.play()
        end()
        video.player.finishSeekIfPending()
        check(video.playerItem.position == 0 && video.player.rate == 1 && ends == 2, "late end interrupted replay")

        let pausedSeek = SystemBoundary()
        pausedSeek.play()
        pausedSeek.seek(8)
        pausedSeek.audioSessionManager.grant()
        check(pausedSeek._status.value?.status == .buffering(initial: true, whilePlaying: true, progress: 0, display: true),
              "pending Play must expose the pause control during buffering")
        pausedSeek.pause()
        pausedSeek.player.finishSeekIfPending()
        check(pausedSeek.playerItem.position == 8 && pausedSeek.player.rate == 0, "seek completion overrode Pause")
        check(pausedSeek._status.value?.status == .paused, "paused seek must expose the play control")

        let failedSeek = SystemBoundary()
        failedSeek.play()
        failedSeek.seek(7)
        failedSeek.player.finishSeekIfPending(completed: false)
        failedSeek.audioSessionManager.grant()
        check(failedSeek.player.rate == 0, "interrupted seek started playback")
        failedSeek.play()
        failedSeek.audioSessionManager.grant(1)
        check(failedSeek.player.rate == 1, "interrupted seek prevented next Play")

        let cancelled = SystemBoundary()
        cancelled.play()
        cancelled.seek(4)
        cancelled.togglePlayPause()
        cancelled.audioSessionManager.grant()
        cancelled.player.finishSeekIfPending()
        check(cancelled.player.rate == 0, "toggle must cancel a pending Play")
        cancelled.play()
        cancelled.audioSessionManager.grant(1)
        cancelled.audioSessionManager.revoke(0)
        check(cancelled.player.rate == 1, "obsolete revocation paused current playback")
        cancelled.audioSessionManager.revoke(1)
        cancelled.audioSessionManager.grant(1)
        check(cancelled.player.rate == 0, "stale activation resumed interrupted playback")
        print("MP4 seek/audio ordering, Pause during buffering, autoplay, superseded callbacks and replay passed")
    }
}
