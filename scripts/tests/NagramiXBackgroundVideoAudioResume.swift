struct Parts { var duration: Double? = 3600 }
struct Time { var seconds: Double }
enum MediaPlayerSeek { case automatic, none, start, timecode(Double) }
enum ActionAtEnd { case stop, action(() -> Void), loop((() -> Void)?), loopDisablingSound(() -> Void) }

final class AVSampleBufferAudioRenderer {
    var isMuted = false
    var isReadyForMoreMediaData = true
    var retainedSilentOutput = false
    var status = Status()
    var error: Error?
    struct Status { let rawValue = 0 }
}

final class Clock {
    var position = 0.0
    var rate = 0.0
    func currentTime() -> Time { Time(seconds: self.position) }
    func addRenderer(_ renderer: AVSampleBufferAudioRenderer) {}
}

final class LoadedData {
    var audioBufferTimingState: Double?
    func with(_ update: (LoadedData) -> Void) { update(self) }
}

struct Logger {
    static let shared = Logger()
    func log(_ category: String, _ message: String) {}
}

final class ChunkMediaPlayerV2 {
    static let endTolerance = 0.1
    let audioSessionManager: Session
    let loadedPartsMediaData = LoadedData()
    let renderSynchronizer = Clock()
    var partsState = Parts()
    var pendingSeekTimestamp: Double?
    var isPlaying = false, isSoundEnabled = true, hasSound = true, hasAudioSession = false
    var keepAudioSessionWhilePaused = false, continuePlayingWithoutSoundOnLostAudioSession = false
    var isAmbientMode = false, stoppedAtEnd = false, hasClockMovedSinceSeek = false
    var didSeekOnce = true
    var audioSessionDisposable: Disposable?
    var nagramiXAudioSessionGeneration: UInt64 = 0
    var audioSessionGeneration = 0
    var audioRenderer: AVSampleBufferAudioRenderer?
    var onAudioSessionDeactivated: (() -> Void)?
    var audioIsRequestingMediaData = false
    var isMuted = false
    var needsRateReapply = false
    var renderSynchronizerRate = 0.0
    var seekId = 0
    var actionAtEnd: ActionAtEnd = .stop
    var seeks: [(position: Double, notify: Bool, force: Bool)] = []
    var starvationReports = 0
    let baseRate = 1.0

    init(_ manager: Session) { self.audioSessionManager = manager }

    func updateInternalState() {
        // SESSION_AND_RENDERER
        let duration = self.partsState.duration!
        let isBuffering = self.pendingSeekTimestamp != nil
        // CLOCK_GATE
        self.renderSynchronizerRate = effectiveRate
        self.renderSynchronizer.rate = effectiveRate
    }

    func seek(timestamp: Double, play: Bool?, notify: Bool = true, force: Bool = false) {
        self.seekId += 1
        self.seeks.append((timestamp, notify, force))
        self.renderSynchronizer.position = timestamp
        if let play { self.isPlaying = play }
        self.updateInternalState()
    }

    func removeAudioRenderer() {
        self.audioRenderer = nil
        self.audioIsRequestingMediaData = false
    }

    func resetMediaDataStarvation() {}

    func noteAudioStarvation(didEnqueue: Bool) { self.starvationReports += 1 }

    func reportStarvation(audioTarget: AVSampleBufferAudioRenderer, seekId: Int, didEnqueue: Bool) {
        // AUDIO_RENDERER_CALLBACK
    }

    // PLAYBACK_COMMANDS
}

func check(_ value: @autoclosure () -> Bool, _ why: String) {
    if !value() {
        FileHandle.standardError.write(Data((why + "\n").utf8))
        exit(91)
    }
}

@main struct BackgroundVideoAudioResumeTests {
    static func main() {
        for usePlayOnceWithSound in [false, true] {
            let session = Session()
            let video = ChunkMediaPlayerV2(session)
            video.play()
            session.settle()
            check(video.seeks.isEmpty && video.renderSynchronizer.rate == 1, "initial Play starts without a recovery seek")

            video.renderSynchronizer.position = 1547.25
            let rendererBeforePause = video.audioRenderer!
            let seekBeforePause = video.seekId
            let oldHolder = session.holders.last!
            video.pause()
            session.settle()
            check(video.renderSynchronizer.rate == 0 && session.holders.isEmpty, "Pause releases the session at the current position")
            rendererBeforePause.retainedSilentOutput = true
            if usePlayOnceWithSound {
                video.playOnceWithSound(playAndRecord: false, seek: .none)
            } else {
                video.play()
            }
            oldHolder.acquire()
            Queue.main.drain()
            check(video.renderSynchronizer.rate == 0 && !video.hasAudioSession, "a stale audio lease cannot start the clock")
            session.settle()
            check(video.audioRenderer !== rendererBeforePause && video.audioRenderer?.retainedSilentOutput == false,
                  "Play must replace the renderer from the previous audio session")
            check(video.renderSynchronizer.rate == 1 && video.renderSynchronizer.position == 1547.25,
                  "sound and video share the same position after Play")
            check(video.seeks.count == 1 && video.seeks[0].position == 1547.25 &&
                  !video.seeks[0].notify && video.seeks[0].force, "recovery refills the old position without a user seek")
            video.play()
            check(video.seeks.count == 1 && session.holders.count == 1, "repeated Play leaves an active renderer alone")

            let activeRenderer = video.audioRenderer!
            video.audioIsRequestingMediaData = true
            video.reportStarvation(audioTarget: rendererBeforePause, seekId: seekBeforePause, didEnqueue: false)
            video.reportStarvation(audioTarget: activeRenderer, seekId: seekBeforePause, didEnqueue: false)
            Queue.main.drain()
            check(video.audioIsRequestingMediaData && video.starvationReports == 0,
                  "old renderers and old seeks cannot cancel the new buffer request")
            video.reportStarvation(audioTarget: activeRenderer, seekId: video.seekId, didEnqueue: false)
            Queue.main.drain()
            check(!video.audioIsRequestingMediaData && video.starvationReports == 1, "current reader starvation still rearms")

            video.pause()
            session.settle()
            video.play()
            video.pendingSeekTimestamp = 1500
            session.settle()
            check(video.audioRenderer !== activeRenderer && video.seeks.count == 1 &&
                  video.pendingSeekTimestamp == 1500 && video.renderSynchronizer.rate == 0,
                  "a user seek already in progress supplies the new buffers")

            video.pendingSeekTimestamp = nil
            video.setKeepAudioSessionWhilePaused(true)
            video.pause()
            let retainedRenderer = video.audioRenderer!
            session.holders.last!.acquire()
            Queue.main.drain()
            check(video.audioRenderer !== retainedRenderer && video.renderSynchronizer.rate == 0 && !video.isPlaying,
                  "a restarted retained session rebuilds audio without cancelling Pause")
        }

        let silentSession = Session()
        let silent = ChunkMediaPlayerV2(silentSession)
        silent.hasSound = false
        silent.play()
        silentSession.settle()
        check(silent.renderSynchronizer.rate == 1 && silentSession.holders.isEmpty && silent.seeks.isEmpty,
              "a video without an audio track starts without audio recovery")

        // BEGIN_END_RECOVERY_CASES
        let session = Session()
        let video = ChunkMediaPlayerV2(session)
        var completions = 0
        video.actionAtEnd = .action { completions += 1 }
        video.play()
        session.settle()
        video.renderSynchronizer.position = 3599.96
        video.pause()
        session.settle()
        check(!video.nagramiXCheckPlaybackEnd() && completions == 0, "a manual pause near the end is not completion")

        video.play()
        video.pendingSeekTimestamp = 1200
        check(!video.nagramiXCheckPlaybackEnd() && completions == 0, "the previous clock position is ignored during a seek")
        video.pendingSeekTimestamp = nil
        video.renderSynchronizer.position = Double.nan
        check(!video.nagramiXCheckPlaybackEnd() && completions == 0, "an invalid clock is not completion")
        video.renderSynchronizer.position = 3599.5
        check(!video.nagramiXCheckPlaybackEnd() && completions == 0, "a video with time left stays open")
        video.renderSynchronizer.position = 3600
        let previousSeeks = video.seeks.count
        session.settle()
        check(video.nagramiXCheckPlaybackEnd() && completions == 1 && video.seeks.count == previousSeeks && !video.isPlaying,
              "unlock at the end runs the end action before restarting the audio renderer")
        check(video.nagramiXCheckPlaybackEnd() && completions == 1, "another check does not repeat the end action")

        let looping = ChunkMediaPlayerV2(Session())
        looping.hasSound = false
        looping.actionAtEnd = .loop(nil)
        looping.play()
        looping.renderSynchronizer.position = 3600
        check(!looping.nagramiXCheckPlaybackEnd() && looping.seeks.last?.position == 0 && looping.isPlaying,
              "a looping video still goes back to the start")
        print("Background video audio resume passed for both native Play paths")
    }
}
